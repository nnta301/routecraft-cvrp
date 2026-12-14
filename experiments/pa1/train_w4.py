#!/usr/bin/env python3
"""Huấn luyện, chọn mô hình và sinh tệp điểm cạnh Clarke-Wright W4 bằng gradient boosting."""

import os

# Giới hạn số luồng OpenMP cho scikit-learn phù hợp giới hạn tối đa 3 CPU logic của lane 1.
os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")
os.environ.setdefault("MKL_NUM_THREADS", "3")

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
import datetime
import json
import math
import pickle
import subprocess
import sys
import threading
import time

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.inspection import permutation_importance

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import features as feat  # noqa: E402

DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_LABELS_DIR = "runtime-output/pa1/labels"
DEFAULT_OUT_DIR = "runtime-output/pa1/w4"
DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_AFFINITY = 0x015
DEFAULT_JOBS = 3
MAX_JOBS = 3
DEFAULT_TIMEOUT = 60.0
DEFAULT_SANITY_COUNT = 3
DEFAULT_IMPORTANCE_REPEATS = 5
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000

MODEL_TYPES = ("classifier", "regressor")
MAX_DEPTHS = (3, 5)
MAX_ITERS = (200, 400)
LEARNING_RATE = 0.1
RANDOM_STATE = 0
SCORE_FORMS = ("p", "p_s0")

SCORE_FORM_MODELS = (
    ("classifier", 3, 200),
    ("regressor", 5, 200),
)
HYBRID_A_VALUES = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
ADDITIVE_B_VALUES = (0.05, 0.1, 0.2, 0.5, 1.0)
SUBLISTS_L_VALUES = (2, 3, 5, 10, 20, 50)
PRUNE_T_VALUES = (0.01, 0.02, 0.05, 0.1, 0.2)
PRUNE_PENALTY = 1e6

# Thứ tự phá hòa: dạng đơn giản hơn trước (prune < sublists < hybrid < additive),
# các dạng T05 cũ xếp sau khi so sánh cùng bảng.
FORM_TIE_ORDER = {
    "prune": 0,
    "sublists": 1,
    "hybrid": 2,
    "additive": 3,
    "p": 4,
    "p_s0": 5,
}
NEW_SCORE_FORMS = ("prune", "sublists", "hybrid", "additive")

W0_ID = "W0"
T05_REFERENCE_MODEL = ("regressor", 5, 200, "p_s0")

VAL_RUNS_COLUMNS = [
    "candidate_id",
    "instance",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

SELECTION_COLUMNS = [
    "rank",
    "candidate_id",
    "model_type",
    "max_depth",
    "max_iter",
    "learning_rate",
    "score_form",
    "form",
    "param",
    "val_objective",
    "mean_improvement_pct",
    "median_improvement_pct",
    "wins_vs_w0",
    "ties_vs_w0",
    "losses_vs_w0",
    "fit_seconds",
]


def format_param(param):
    """Định dạng tham số dạng điểm thành chuỗi gọn (rỗng nếu không có tham số)."""
    if param is None or param == "":
        return ""
    if isinstance(param, bool):
        return str(int(param))
    if isinstance(param, int):
        return str(param)
    val = float(param)
    if val.is_integer():
        return str(int(val))
    return f"{val:g}"


@dataclass(frozen=True)
class CandidateSpec:
    """Đặc tả một ứng viên W4 (mô hình + dạng điểm + tham số)."""

    candidate_id: str
    model_key: str
    model_type: str
    max_depth: int
    max_iter: int
    learning_rate: float
    random_state: int
    score_form: str
    form: str = ""
    param: object = None

    @property
    def effective_form(self):
        """Tên dạng điểm chuẩn hóa (prune/sublists/hybrid/additive/p/p_s0)."""
        return self.form if self.form else self.score_form

    def tie_break_key(self):
        """Khóa phá hòa: dạng đơn giản hơn (prune < sublists < hybrid < additive),
        tham số nhỏ hơn, classifier trước regressor, rồi mô hình đơn giản hơn."""
        form_name = self.effective_form
        form_rank = FORM_TIE_ORDER.get(form_name, 99)
        param_val = float(self.param) if self.param is not None and self.param != "" else float("inf")
        model_rank = 0 if self.model_type == "classifier" else 1
        return (form_rank, param_val, model_rank, self.max_depth, self.max_iter)

    def to_dict(self):
        return {
            "candidate_id": self.candidate_id,
            "model_key": self.model_key,
            "model_type": self.model_type,
            "max_depth": self.max_depth,
            "max_iter": self.max_iter,
            "learning_rate": self.learning_rate,
            "random_state": self.random_state,
            "score_form": self.score_form,
            "form": self.effective_form,
            "param": self.param,
        }


def build_t05_candidate_grid():
    """Tạo lưới 16 ứng viên T05 ban đầu: 2 loại mô hình x 2 max_depth x 2 max_iter x 2 dạng (p, p_s0)."""
    candidates = []
    for model_type in MODEL_TYPES:
        prefix = "clf" if model_type == "classifier" else "reg"
        for max_depth in MAX_DEPTHS:
            for max_iter in MAX_ITERS:
                model_key = f"{prefix}_d{max_depth}_i{max_iter}"
                for score_form in SCORE_FORMS:
                    cand_id = f"{model_key}_{score_form}"
                    candidates.append(
                        CandidateSpec(
                            candidate_id=cand_id,
                            model_key=model_key,
                            model_type=model_type,
                            max_depth=max_depth,
                            max_iter=max_iter,
                            learning_rate=LEARNING_RATE,
                            random_state=RANDOM_STATE,
                            score_form=score_form,
                            form=score_form,
                            param=None,
                        )
                    )
    return candidates


def build_t05_winner_spec():
    """Tạo đặc tả ứng viên thắng T05 (reg_d5_i200_p_s0) để giữ làm mốc đối chiếu."""
    model_type, max_depth, max_iter, score_form = T05_REFERENCE_MODEL
    prefix = "clf" if model_type == "classifier" else "reg"
    model_key = f"{prefix}_d{max_depth}_i{max_iter}"
    return CandidateSpec(
        candidate_id=f"{model_key}_{score_form}",
        model_key=model_key,
        model_type=model_type,
        max_depth=max_depth,
        max_iter=max_iter,
        learning_rate=LEARNING_RATE,
        random_state=RANDOM_STATE,
        score_form=score_form,
        form=score_form,
        param=None,
    )


def build_score_form_candidate_grid(include_t05_reference=False):
    """Tạo 46 ứng viên T05b (2 mô hình tốt nhất T05 x (7 hybrid + 5 additive + 6 sublists + 5 prune))."""
    form_param_specs = (
        ("hybrid", HYBRID_A_VALUES),
        ("additive", ADDITIVE_B_VALUES),
        ("sublists", SUBLISTS_L_VALUES),
        ("prune", PRUNE_T_VALUES),
    )
    candidates = []
    for model_type, max_depth, max_iter in SCORE_FORM_MODELS:
        prefix = "clf" if model_type == "classifier" else "reg"
        model_key = f"{prefix}_d{max_depth}_i{max_iter}"
        for form, param_values in form_param_specs:
            for param in param_values:
                param_str = format_param(param)
                score_form = f"{form}_{param_str}"
                cand_id = f"{model_key}_{score_form}"
                candidates.append(
                    CandidateSpec(
                        candidate_id=cand_id,
                        model_key=model_key,
                        model_type=model_type,
                        max_depth=max_depth,
                        max_iter=max_iter,
                        learning_rate=LEARNING_RATE,
                        random_state=RANDOM_STATE,
                        score_form=score_form,
                        form=form,
                        param=param,
                    )
                )
    if include_t05_reference:
        candidates.append(build_t05_winner_spec())
    return candidates


def build_candidate_grid():
    """Giữ tên hàm tương thích: trả về lưới 46 ứng viên dạng điểm kết hợp savings (T05b)."""
    return build_score_form_candidate_grid(include_t05_reference=False)


def create_estimator(spec):
    """Khởi tạo mô hình scikit-learn tương ứng với đặc tả ứng viên."""
    common = {
        "max_depth": spec.max_depth,
        "max_iter": spec.max_iter,
        "learning_rate": spec.learning_rate,
        "random_state": spec.random_state,
    }
    if spec.model_type == "classifier":
        return HistGradientBoostingClassifier(**common)
    if spec.model_type == "regressor":
        return HistGradientBoostingRegressor(**common)
    raise ValueError(f"Loại mô hình không hợp lệ: {spec.model_type}")


def fit_model(spec, X_train, y_bin_train, y_freq_train):
    """Huấn luyện mô hình trên tập train và trả về (model, fit_seconds)."""
    model = create_estimator(spec)
    y_target = y_bin_train if spec.model_type == "classifier" else y_freq_train
    t0 = time.perf_counter()
    model.fit(X_train, y_target)
    elapsed = time.perf_counter() - t0
    return model, elapsed


def predict_raw_score(model, model_type, X):
    """Dự đoán xác suất/tần suất thô p cho từng cặp ứng viên."""
    if X.shape[0] == 0:
        return np.empty((0,), dtype=np.float64)
    if model_type == "classifier":
        proba = model.predict_proba(X)
        classes = list(model.classes_)
        if 1 in classes:
            pos_idx = classes.index(1)
            return np.asarray(proba[:, pos_idx], dtype=np.float64)
        return np.zeros(X.shape[0], dtype=np.float64)
    if model_type == "regressor":
        return np.asarray(model.predict(X), dtype=np.float64)
    raise ValueError(f"Loại mô hình không hợp lệ: {model_type}")


def clip_edge_probability(raw_p):
    """Chặn xác suất hoặc tần suất dự đoán p về đoạn [0, 1]."""
    return np.clip(np.asarray(raw_p, dtype=np.float64), 0.0, 1.0)


def compute_instance_pair_scores(raw_p, s0_over_dbar, form, param=None, pairs=None, savings=None):
    """Tính điểm cặp ứng viên cho một instance theo dạng điểm đã chọn.

    Các dạng hỗ trợ:
    - 'p': dùng trực tiếp raw_p (T05).
    - 'p_s0': raw_p * (s0 / dbar) (T05).
    - 'hybrid': (s0 / dbar) * (1 + a * p), với p = clip(raw_p, 0, 1).
    - 'additive': (s0 / dbar) + b * p, với p = clip(raw_p, 0, 1).
    - 'sublists': sắp cặp theo s0 giảm dần (hòa theo (i, j) tăng dần), chia block kích thước l,
      score = (num_blocks - block) * 2 + p, với p = clip(raw_p, 0, 1).
    - 'prune': (s0 / dbar) nếu p >= t, ngược lại (s0 / dbar) - 1e6, với p = clip(raw_p, 0, 1).
    """
    raw_arr = np.asarray(raw_p, dtype=np.float64)
    s0_norm = np.asarray(s0_over_dbar, dtype=np.float64)
    if raw_arr.shape[0] != s0_norm.shape[0]:
        raise ValueError("Kích thước raw_p và s0_over_dbar không khớp")

    if form == "p":
        return raw_arr.copy()
    if form == "p_s0":
        return raw_arr * s0_norm

    p = clip_edge_probability(raw_arr)
    if form == "hybrid":
        if param is None:
            raise ValueError("Dạng điểm 'hybrid' yêu cầu tham số a")
        a = float(param)
        return s0_norm * (1.0 + a * p)
    if form == "additive":
        if param is None:
            raise ValueError("Dạng điểm 'additive' yêu cầu tham số b")
        b = float(param)
        return s0_norm + b * p
    if form == "sublists":
        if param is None:
            raise ValueError("Dạng điểm 'sublists' yêu cầu tham số l")
        block_len = int(param)
        if block_len <= 0:
            raise ValueError(f"Kích thước khối sublists phải dương, nhận {block_len}")
        if pairs is None or savings is None:
            raise ValueError("Dạng điểm 'sublists' yêu cầu pairs và savings của instance")
        m = int(p.shape[0])
        if m == 0:
            return np.empty((0,), dtype=np.float64)
        pairs_arr = np.asarray(pairs, dtype=np.int64)
        savings_arr = np.asarray(savings, dtype=np.int64)
        if pairs_arr.shape != (m, 2) or savings_arr.shape != (m,):
            raise ValueError("Kích thước pairs hoặc savings không khớp số cặp ứng viên")
        # Sắp giảm dần theo s0 (nguyên), hòa tăng dần theo i rồi j.
        order = np.lexsort((pairs_arr[:, 1], pairs_arr[:, 0], -savings_arr))
        ranks = np.empty(m, dtype=np.int64)
        ranks[order] = np.arange(m, dtype=np.int64)
        blocks = ranks // block_len
        num_blocks = (m + block_len - 1) // block_len
        return (num_blocks - blocks).astype(np.float64) * 2.0 + p
    if form == "prune":
        if param is None:
            raise ValueError("Dạng điểm 'prune' yêu cầu ngưỡng t")
        threshold = float(param)
        return np.where(p >= threshold, s0_norm, s0_norm - PRUNE_PENALTY)

    raise ValueError(f"Dạng điểm không hợp lệ: {form}")


def compute_pair_scores(raw_p, X, form, param=None, pairs=None, savings=None):
    """Tính điểm cặp từ ma trận đặc trưng X cho một instance hoặc mảng ghép (trừ sublists cần theo từng instance)."""
    s0_norm = np.asarray(X[:, feat.S0_OVER_DBAR_INDEX], dtype=np.float64)
    return compute_instance_pair_scores(
        raw_p=raw_p,
        s0_over_dbar=s0_norm,
        form=form,
        param=param,
        pairs=pairs,
        savings=savings,
    )


def compute_split_pair_scores(raw_p, split_ds, form, param=None):
    """Tính điểm cặp cho toàn bộ split (xử lý đúng theo từng instance với 'sublists')."""
    X = split_ds["X"]
    s0_norm = np.asarray(X[:, feat.S0_OVER_DBAR_INDEX], dtype=np.float64)
    if form != "sublists":
        return compute_instance_pair_scores(raw_p=raw_p, s0_over_dbar=s0_norm, form=form, param=param)

    raw_arr = np.asarray(raw_p, dtype=np.float64)
    offsets = split_ds["offsets"]
    pairs_all = split_ds["pairs"]
    savings_all = split_ds["savings"]
    out = np.empty(raw_arr.shape[0], dtype=np.float64)
    for idx in range(len(offsets) - 1):
        start = int(offsets[idx])
        end = int(offsets[idx + 1])
        out[start:end] = compute_instance_pair_scores(
            raw_p=raw_arr[start:end],
            s0_over_dbar=s0_norm[start:end],
            form="sublists",
            param=param,
            pairs=pairs_all[start:end],
            savings=savings_all[start:end],
        )
    return out


def parse_affinity(text):
    """Phân tích chuỗi mask CPU (thập phân hoặc thập lục phân 0x...) thành số nguyên dương."""
    value = int(str(text).strip(), 0)
    if value <= 0:
        raise ValueError(f"Mask CPU phải dương: {text}")
    return value


def resolve_exe_path(exe):
    """Chuẩn hóa đường dẫn thực thi routecraft (dạng tuyệt đối, tự thêm .exe trên Windows nếu cần)."""
    if os.path.isfile(exe):
        return os.path.abspath(exe)
    if os.name == "nt" and not exe.lower().endswith(".exe") and os.path.isfile(exe + ".exe"):
        return os.path.abspath(exe + ".exe")
    return exe


def _windows_get_affinity_and_priority(handle):
    """Đọc (affinity_mask, priority_class) từ HANDLE tiến trình Windows."""
    import ctypes

    k32 = ctypes.windll.kernel32
    k32.GetProcessAffinityMask.argtypes = [
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_size_t),
        ctypes.POINTER(ctypes.c_size_t),
    ]
    k32.GetProcessAffinityMask.restype = ctypes.c_int
    k32.GetPriorityClass.argtypes = [ctypes.c_void_p]
    k32.GetPriorityClass.restype = ctypes.c_uint32

    proc_mask = ctypes.c_size_t(0)
    sys_mask = ctypes.c_size_t(0)
    if not k32.GetProcessAffinityMask(ctypes.c_void_p(handle), ctypes.byref(proc_mask), ctypes.byref(sys_mask)):
        raise RuntimeError(f"GetProcessAffinityMask thất bại (error={ctypes.get_last_error()}).")
    prio = int(k32.GetPriorityClass(ctypes.c_void_p(handle)))
    if prio == 0:
        raise RuntimeError(f"GetPriorityClass thất bại (error={ctypes.get_last_error()}).")
    return int(proc_mask.value), prio


def pin_and_verify_current_process(mask=DEFAULT_AFFINITY):
    """Ghim tiến trình hiện tại vào CPU mask và mức ưu tiên BelowNormal rồi kiểm chứng lại."""
    if os.name == "nt":
        import ctypes

        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        k32.SetProcessAffinityMask.restype = ctypes.c_int
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.SetPriorityClass.restype = ctypes.c_int

        handle = k32.GetCurrentProcess()
        if not k32.SetProcessAffinityMask(handle, ctypes.c_size_t(mask)):
            raise RuntimeError(f"SetProcessAffinityMask({hex(mask)}) thất bại.")
        if not k32.SetPriorityClass(handle, BELOW_NORMAL_PRIORITY_CLASS):
            raise RuntimeError("SetPriorityClass(BelowNormal) thất bại.")

        actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
        if actual_mask != mask:
            raise RuntimeError(f"Kiểm chứng affinity thất bại: mong đợi {hex(mask)}, nhận {hex(actual_mask)}.")
        if actual_prio != BELOW_NORMAL_PRIORITY_CLASS:
            raise RuntimeError(
                f"Kiểm chứng độ ưu tiên thất bại: mong đợi {hex(BELOW_NORMAL_PRIORITY_CLASS)}, "
                f"nhận {hex(actual_prio)}."
            )
        return {
            "pid": os.getpid(),
            "affinity_mask": hex(actual_mask),
            "priority_class": "BelowNormal",
            "verified": True,
        }

    if hasattr(os, "sched_setaffinity"):
        cpus = {i for i in range(64) if (mask >> i) & 1}
        os.sched_setaffinity(0, cpus)
        actual = os.sched_getaffinity(0)
        if actual != cpus:
            raise RuntimeError(f"Kiểm chứng sched_getaffinity thất bại: {actual} != {cpus}")
        if hasattr(os, "nice"):
            try:
                os.nice(5)
            except OSError:
                pass
        return {
            "pid": os.getpid(),
            "affinity_mask": hex(mask),
            "priority_class": "BelowNormal",
            "verified": True,
        }

    return {
        "pid": os.getpid(),
        "affinity_mask": hex(mask),
        "priority_class": "unsupported",
        "verified": False,
    }


def _verify_worker_process(proc, expected_mask):
    """Kiểm chứng tiến trình worker con mang đúng affinity mask và mức ưu tiên BelowNormal."""
    if os.name != "nt" or expected_mask is None:
        return None
    import ctypes

    handle = int(proc._handle)
    k32 = ctypes.windll.kernel32
    k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k32.SetProcessAffinityMask.restype = ctypes.c_int

    actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
    if actual_mask != expected_mask:
        if not k32.SetProcessAffinityMask(ctypes.c_void_p(handle), ctypes.c_size_t(expected_mask)):
            raise RuntimeError(
                f"Worker PID {proc.pid} sai affinity {hex(actual_mask)} != {hex(expected_mask)} và không đặt lại được."
            )
        actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
    if actual_mask != expected_mask:
        raise RuntimeError(f"Worker PID {proc.pid} sai affinity: {hex(actual_mask)} != {hex(expected_mask)}.")
    if actual_prio != BELOW_NORMAL_PRIORITY_CLASS:
        raise RuntimeError(f"Worker PID {proc.pid} sai độ ưu tiên: {hex(actual_prio)} != BelowNormal.")
    return (proc.pid, actual_mask, actual_prio)


def run_solver(exe, vrp_path, method_args, timeout=DEFAULT_TIMEOUT, expected_mask=None, verify_state=None):
    """Chạy routecraft.exe một lần với method_args, kiểm chứng worker PID và kiểm tra tính khả thi."""
    cmd = [exe, "solve", "--input", vrp_path] + list(method_args) + ["--format", "json"]
    popen_kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt" and expected_mask is not None:
        popen_kwargs["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except OSError as exc:
        return {"status": "error", "message": str(exc)}

    try:
        if expected_mask is not None and os.name == "nt":
            info = _verify_worker_process(proc, expected_mask)
            if verify_state is not None and info is not None:
                with verify_state["lock"]:
                    verify_state["verified_workers"] += 1
                    if verify_state["sample_pid"] is None:
                        verify_state["sample_pid"] = info[0]
                        verify_state["sample_mask"] = hex(info[1])
                        verify_state["sample_priority"] = "BelowNormal"
        stdout, stderr = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.communicate()
        return {"status": "timeout", "message": f"Quá thời gian {timeout}s"}
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        proc.communicate()
        return {"status": "error", "message": str(exc)}

    if proc.returncode != 0:
        return {"status": "error", "message": f"Mã thoát {proc.returncode}: {stderr.strip()[:200]}"}

    try:
        data = json.loads(stdout)
        feasible = bool(data.get("feasible"))
        total_distance = float(data["total_distance"])
        num_routes = int(data["num_routes"])
        construct_ms = float(data.get("timings_ms", {}).get("construct", 0.0))
        routes = data.get("routes")
    except (ValueError, KeyError, TypeError) as exc:
        return {"status": "error", "message": f"JSON không hợp lệ: {exc}"}

    if not feasible:
        return {
            "status": "infeasible",
            "total_distance": total_distance,
            "num_routes": num_routes,
            "construct_ms": construct_ms,
            "routes": routes,
            "message": "Nghiệm không khả thi theo validator",
        }
    return {
        "status": "ok",
        "total_distance": total_distance,
        "num_routes": num_routes,
        "construct_ms": construct_ms,
        "routes": routes,
    }


def read_val_runs(csv_path):
    """Đọc toàn bộ dòng đã lưu trong val_runs.csv; trả về rỗng nếu chưa có tệp."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_val_runs(rows):
    """Dòng sau cùng của mỗi khóa (candidate_id, instance) là kết quả có hiệu lực."""
    eff = {}
    for row in rows:
        eff[(row["candidate_id"], row["instance"])] = row
    return eff


def is_run_ok(row):
    """Kiểm tra một dòng val_runs.csv có trạng thái ok và số liệu hợp lệ hay không."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        return math.isfinite(dist) and dist > 0.0 and routes > 0
    except (KeyError, TypeError, ValueError):
        return False


def append_val_run_row(csv_path, row, lock):
    """Ghi nối và flush ngay một dòng vào val_runs.csv (an toàn đa luồng)."""
    with lock:
        need_header = (not os.path.isfile(csv_path)) or (os.path.getsize(csv_path) == 0)
        parent = os.path.dirname(os.path.abspath(csv_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(csv_path, "a", encoding="utf-8", newline="\n") as f:
            writer = csv.DictWriter(f, fieldnames=VAL_RUNS_COLUMNS, lineterminator="\n")
            if need_header:
                writer.writeheader()
            writer.writerow(row)
            f.flush()


def load_or_build_features(out_dir, instances_dir, split, labels_dir=None, include_labels=True, rebuild=False):
    """Đọc bộ đặc trưng từ cache features_<split>.npz nếu khớp, ngược lại trích xuất và lưu cache."""
    cache_path = os.path.join(out_dir, f"features_{split}.npz")
    expected_names = [name for name, _ in feat.list_split_vrp_files(instances_dir, split)]

    if not rebuild and os.path.isfile(cache_path):
        try:
            ds = feat.load_dataset_npz(cache_path)
            cached_names = [str(x) for x in ds["instance_names"].tolist()]
            if cached_names == expected_names and bool(ds["has_labels"]) == bool(include_labels):
                return ds, cache_path, True
        except Exception:  # noqa: BLE001
            pass

    ds = feat.build_split_dataset(
        instances_dir=instances_dir,
        split=split,
        labels_dir=labels_dir if include_labels else None,
        include_labels=include_labels,
    )
    feat.save_dataset_npz(cache_path, ds)
    return ds, cache_path, False


def compute_candidate_metrics(cand_distances, w0_distances, instance_names):
    """Tính mục tiêu mean(D / D_W0) và thống kê so sánh với W0 trên tập val."""
    if not instance_names:
        raise ValueError("Danh sách instance val rỗng.")
    ratios = []
    improvements = []
    wins = ties = losses = 0
    for name in instance_names:
        d_w0 = float(w0_distances[name])
        d_c = float(cand_distances[name])
        if not math.isfinite(d_w0) or d_w0 <= 0.0:
            raise ValueError(f"Khoảng cách W0 không hợp lệ ở {name}: {d_w0}")
        if not math.isfinite(d_c) or d_c <= 0.0:
            raise ValueError(f"Khoảng cách ứng viên không hợp lệ ở {name}: {d_c}")
        ratios.append(d_c / d_w0)
        improvements.append((d_w0 - d_c) / d_w0)
        if d_c < d_w0:
            wins += 1
        elif d_c == d_w0:
            ties += 1
        else:
            losses += 1

    val_objective = float(sum(ratios) / len(ratios))
    mean_imp_pct = (1.0 - val_objective) * 100.0
    median_imp_pct = float(np.median(improvements)) * 100.0
    return {
        "val_objective": val_objective,
        "mean_improvement_pct": mean_imp_pct,
        "median_improvement_pct": median_imp_pct,
        "wins_vs_w0": wins,
        "ties_vs_w0": ties,
        "losses_vs_w0": losses,
    }


def rank_candidates(candidate_results):
    """Xếp hạng ứng viên: mục tiêu nhỏ hơn tốt hơn; hòa chọn cấu hình đơn giản hơn."""
    return sorted(
        candidate_results,
        key=lambda item: (item["val_objective"],) + item["spec"].tie_break_key(),
    )


def run_classic_savings_sanity(exe, instances_dir, val_ds, out_dir, count=DEFAULT_SANITY_COUNT,
                               timeout=DEFAULT_TIMEOUT, expected_mask=None, verify_state=None,
                               solver_fn=run_solver):
    """Kiểm tra sanity: ghi điểm bằng savings cổ điển cho `count` instance val và so khớp exact với --method cw."""
    if count <= 0:
        return []
    val_items = dict(feat.list_split_vrp_files(instances_dir, "val"))
    names = [str(x) for x in val_ds["instance_names"].tolist()]
    n_check = min(count, len(names))
    offsets = val_ds["offsets"]
    pairs_all = val_ds["pairs"]
    savings_all = val_ds["savings"]
    num_custs = val_ds["num_customers"]

    tmp_dir = os.path.join(out_dir, "sanity_tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    results = []
    created_files = []

    try:
        for idx in range(n_check):
            inst_name = names[idx]
            vrp_path = val_items[inst_name]
            start = int(offsets[idx])
            end = int(offsets[idx + 1])
            csv_path = os.path.join(tmp_dir, f"{inst_name}.csv")
            feat.write_score_csv(
                csv_path,
                num_customers=int(num_custs[idx]),
                candidate_pairs=pairs_all[start:end],
                candidate_scores=savings_all[start:end].astype(np.float64),
            )
            created_files.append(csv_path)

            res_cw = solver_fn(
                exe,
                vrp_path,
                ["--method", "cw"],
                timeout=timeout,
                expected_mask=expected_mask,
                verify_state=verify_state,
            )
            res_scores = solver_fn(
                exe,
                vrp_path,
                ["--method", "cw-scores", "--scores", csv_path],
                timeout=timeout,
                expected_mask=expected_mask,
                verify_state=verify_state,
            )
            if res_cw.get("status") != "ok":
                raise RuntimeError(f"Sanity --method cw lỗi ở {inst_name}: {res_cw}")
            if res_scores.get("status") != "ok":
                raise RuntimeError(f"Sanity --method cw-scores lỗi ở {inst_name}: {res_scores}")

            dist_cw = float(res_cw["total_distance"])
            dist_scores = float(res_scores["total_distance"])
            routes_match = res_cw.get("routes") == res_scores.get("routes")
            exact_match = (dist_cw == dist_scores) and routes_match
            results.append(
                {
                    "instance": inst_name,
                    "cw_distance": dist_cw,
                    "cw_scores_distance": dist_scores,
                    "routes_match": routes_match,
                    "exact_match": exact_match,
                }
            )
            if not exact_match:
                raise RuntimeError(
                    f"Sanity không khớp trên {inst_name}: cw={dist_cw}, cw-scores={dist_scores}, "
                    f"routes_match={routes_match}"
                )
    finally:
        for path in created_files:
            if os.path.isfile(path):
                os.remove(path)
        try:
            os.rmdir(tmp_dir)
        except OSError:
            pass

    return results


def _evaluate_tasks_parallel(tasks, exe, val_runs_csv, eff_rows, jobs, timeout,
                             expected_mask, verify_state, solver_fn=run_solver):
    """Chạy song song tối đa `jobs` tiến trình solver và flush từng dòng vào val_runs.csv."""
    if not tasks:
        return
    csv_lock = threading.Lock()
    failures = []

    def _run_one(task):
        cand_id, inst_name, vrp_path, method_args = task
        res = solver_fn(
            exe,
            vrp_path,
            method_args,
            timeout=timeout,
            expected_mask=expected_mask,
            verify_state=verify_state,
        )
        row = {
            "candidate_id": cand_id,
            "instance": inst_name,
            "total_distance": "" if "total_distance" not in res else f"{res['total_distance']:.0f}",
            "num_routes": "" if "num_routes" not in res else str(res["num_routes"]),
            "construct_ms": "" if "construct_ms" not in res else f"{res['construct_ms']:.4f}",
            "status": res["status"],
        }
        append_val_run_row(val_runs_csv, row, csv_lock)
        return cand_id, inst_name, row, res

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_run_one, task) for task in tasks]
        for fut in as_completed(futures):
            cand_id, inst_name, row, res = fut.result()
            eff_rows[(cand_id, inst_name)] = row
            if not is_run_ok(row):
                failures.append((cand_id, inst_name, res.get("status"), res.get("message", "")))

    if failures:
        first = failures[0]
        raise RuntimeError(
            f"Có {len(failures)} lượt giải thất bại trên val, lỗi đầu tiên: "
            f"{first[0]} / {first[1]} [{first[2]}] {first[3]}"
        )


def write_split_score_files(scores_root, split, split_ds, scores_all):
    """Ghi toàn bộ tệp điểm CSV cho một split vào <scores_root>/<split>/<instance>.csv."""
    split_dir = os.path.join(scores_root, split)
    os.makedirs(split_dir, exist_ok=True)
    names = [str(x) for x in split_ds["instance_names"].tolist()]
    offsets = split_ds["offsets"]
    pairs_all = split_ds["pairs"]
    num_custs = split_ds["num_customers"]

    for idx, inst_name in enumerate(names):
        start = int(offsets[idx])
        end = int(offsets[idx + 1])
        out_path = os.path.join(split_dir, f"{inst_name}.csv")
        feat.write_score_csv(
            out_path,
            num_customers=int(num_custs[idx]),
            candidate_pairs=pairs_all[start:end],
            candidate_scores=scores_all[start:end],
        )
    return len(names)


def compute_val_permutation_importance(model, model_type, X_val, y_bin_val, y_freq_val,
                                       n_repeats=DEFAULT_IMPORTANCE_REPEATS, random_state=RANDOM_STATE):
    """Tính độ quan trọng đặc trưng bằng hoán vị (permutation importance) trên tập val."""
    if model_type == "classifier":
        y_target = y_bin_val
        metric = "roc_auc" if len(np.unique(y_target)) >= 2 else "accuracy"
    elif model_type == "regressor":
        y_target = y_freq_val
        metric = "r2"
    else:
        raise ValueError(f"Loại mô hình không hợp lệ: {model_type}")

    # n_jobs=1 để không tự tạo thêm tiến trình vượt giới hạn CPU của lane.
    result = permutation_importance(
        model,
        X_val,
        y_target,
        scoring=metric,
        n_repeats=n_repeats,
        random_state=random_state,
        n_jobs=1,
    )
    items = []
    for idx, name in enumerate(feat.FEATURE_NAMES):
        items.append(
            {
                "feature": name,
                "importance_mean": float(result.importances_mean[idx]),
                "importance_std": float(result.importances_std[idx]),
            }
        )
    items.sort(key=lambda item: (-item["importance_mean"], feat.FEATURE_NAMES.index(item["feature"])))
    return {
        "metric": metric,
        "n_repeats": int(n_repeats),
        "random_state": int(random_state),
        "top_10": items[:10],
        "all_features": items,
    }


def _parse_selection_param(form, raw_param):
    """Chuyển chuỗi tham số từ selection.csv về kiểu số phù hợp hoặc None."""
    if raw_param is None:
        return None
    text = str(raw_param).strip()
    if not text:
        return None
    if form == "sublists":
        return int(float(text))
    val = float(text)
    return int(val) if val.is_integer() and form == "sublists" else val


def read_selection_csv(csv_path):
    """Đọc các dòng đã có trong selection.csv (hỗ trợ cả định dạng T05 cũ chưa có cột form/param)."""
    if not os.path.isfile(csv_path):
        return []
    entries = []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            model_type = row["model_type"]
            max_depth = int(row["max_depth"])
            max_iter = int(row["max_iter"])
            learning_rate = float(row["learning_rate"])
            score_form = row["score_form"]
            form = (row.get("form") or "").strip() or score_form
            param = _parse_selection_param(form, row.get("param", ""))
            prefix = "clf" if model_type == "classifier" else "reg"
            model_key = f"{prefix}_d{max_depth}_i{max_iter}"
            spec = CandidateSpec(
                candidate_id=row["candidate_id"],
                model_key=model_key,
                model_type=model_type,
                max_depth=max_depth,
                max_iter=max_iter,
                learning_rate=learning_rate,
                random_state=RANDOM_STATE,
                score_form=score_form,
                form=form,
                param=param,
            )
            entries.append(
                {
                    "spec": spec,
                    "val_objective": float(row["val_objective"]),
                    "mean_improvement_pct": float(row["mean_improvement_pct"]),
                    "median_improvement_pct": float(row["median_improvement_pct"]),
                    "wins_vs_w0": int(row["wins_vs_w0"]),
                    "ties_vs_w0": int(row["ties_vs_w0"]),
                    "losses_vs_w0": int(row["losses_vs_w0"]),
                    "fit_seconds": float(row.get("fit_seconds") or 0.0),
                }
            )
    return entries


def merge_selection_results(existing_entries, new_entries):
    """Gộp kết quả selection cũ và mới theo candidate_id, xếp hạng lại từ tốt nhất đến kém nhất."""
    by_id = {}
    for item in existing_entries:
        by_id[item["spec"].candidate_id] = item
    for item in new_entries:
        cid = item["spec"].candidate_id
        merged = dict(item)
        if merged.get("fit_seconds", 0.0) == 0.0 and cid in by_id and by_id[cid].get("fit_seconds", 0.0) > 0.0:
            merged["fit_seconds"] = by_id[cid]["fit_seconds"]
        by_id[cid] = merged
    return rank_candidates(list(by_id.values()))


def _summarize_candidate_entry(item, rank_idx=None):
    """Chuyển một mục kết quả ứng viên thành dict gọn cho JSON tóm tắt."""
    spec = item["spec"]
    out = {
        "candidate_id": spec.candidate_id,
        "model_type": spec.model_type,
        "max_depth": spec.max_depth,
        "max_iter": spec.max_iter,
        "score_form": spec.score_form,
        "form": spec.effective_form,
        "param": spec.param,
        "val_objective": item["val_objective"],
        "mean_improvement_pct": item["mean_improvement_pct"],
        "median_improvement_pct": item["median_improvement_pct"],
        "wins_vs_w0": item["wins_vs_w0"],
        "ties_vs_w0": item["ties_vs_w0"],
        "losses_vs_w0": item["losses_vs_w0"],
    }
    if rank_idx is not None:
        out["rank"] = int(rank_idx)
    return out


def summarize_best_per_form(ranked_results):
    """Tìm ứng viên tốt nhất cho từng dạng điểm trong danh sách đã xếp hạng."""
    best = {}
    for rank_idx, item in enumerate(ranked_results, start=1):
        form = item["spec"].effective_form
        if form not in best:
            best[form] = _summarize_candidate_entry(item, rank_idx=rank_idx)
    return best


def write_selection_csv(csv_path, ranked_results):
    """Ghi bảng chọn ứng viên ra selection.csv theo thứ hạng từ tốt nhất đến kém nhất."""
    parent = os.path.dirname(os.path.abspath(csv_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=SELECTION_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for rank_idx, item in enumerate(ranked_results, start=1):
            spec = item["spec"]
            writer.writerow(
                {
                    "rank": rank_idx,
                    "candidate_id": spec.candidate_id,
                    "model_type": spec.model_type,
                    "max_depth": spec.max_depth,
                    "max_iter": spec.max_iter,
                    "learning_rate": f"{spec.learning_rate:.4g}",
                    "score_form": spec.score_form,
                    "form": spec.effective_form,
                    "param": format_param(spec.param),
                    "val_objective": f"{item['val_objective']:.6f}",
                    "mean_improvement_pct": f"{item['mean_improvement_pct']:.4f}",
                    "median_improvement_pct": f"{item['median_improvement_pct']:.4f}",
                    "wins_vs_w0": item["wins_vs_w0"],
                    "ties_vs_w0": item["ties_vs_w0"],
                    "losses_vs_w0": item["losses_vs_w0"],
                    "fit_seconds": f"{item['fit_seconds']:.3f}",
                }
            )


def run_pipeline(
    instances_dir=DEFAULT_INSTANCES_DIR,
    labels_dir=DEFAULT_LABELS_DIR,
    out_dir=DEFAULT_OUT_DIR,
    exe=DEFAULT_EXE,
    jobs=DEFAULT_JOBS,
    affinity=DEFAULT_AFFINITY,
    no_pin=False,
    timeout=DEFAULT_TIMEOUT,
    rebuild_features=False,
    sanity_count=DEFAULT_SANITY_COUNT,
    importance_repeats=DEFAULT_IMPORTANCE_REPEATS,
    skip_test_scores=False,
    grid="score-forms",
    solver_fn=run_solver,
):
    """Chạy toàn bộ quy trình W4: đặc trưng, sanity, chọn ứng viên trên val, lưu mô hình và điểm val/test."""
    if jobs < 1 or jobs > MAX_JOBS:
        raise ValueError(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {jobs}")
    if grid not in ("score-forms", "t05"):
        raise ValueError(f"--grid không hợp lệ: {grid}")

    os.makedirs(out_dir, exist_ok=True)
    exe_path = resolve_exe_path(exe)

    main_pin_info = {"verified": False, "skipped": True}
    expected_mask = None
    if not no_pin:
        main_pin_info = pin_and_verify_current_process(mask=affinity)
        expected_mask = affinity

    verify_state = {
        "lock": threading.Lock(),
        "verified_workers": 0,
        "sample_pid": None,
        "sample_mask": None,
        "sample_priority": None,
    }

    # 1. Nạp hoặc tạo cache đặc trưng cho train và val (có nhãn); test sẽ nạp không nhãn ở bước cuối.
    t_feat = time.perf_counter()
    train_ds, train_cache, train_hit = load_or_build_features(
        out_dir, instances_dir, "train", labels_dir=labels_dir, include_labels=True, rebuild=rebuild_features
    )
    val_ds, val_cache, val_hit = load_or_build_features(
        out_dir, instances_dir, "val", labels_dir=labels_dir, include_labels=True, rebuild=rebuild_features
    )
    print(
        f"Đặc trưng: train={train_ds['X'].shape} ({'cache' if train_hit else 'mới'}), "
        f"val={val_ds['X'].shape} ({'cache' if val_hit else 'mới'}) "
        f"trong {time.perf_counter() - t_feat:.2f}s.",
        flush=True,
    )

    # 2. Kiểm tra sanity trên 3 instance val: điểm = savings cổ điển phải tái lập chính xác --method cw.
    sanity_results = run_classic_savings_sanity(
        exe=exe_path,
        instances_dir=instances_dir,
        val_ds=val_ds,
        out_dir=out_dir,
        count=sanity_count,
        timeout=timeout,
        expected_mask=expected_mask,
        verify_state=verify_state,
        solver_fn=solver_fn,
    )
    if sanity_results:
        print(f"Sanity cw-scores == cw đạt 100% trên {len(sanity_results)} instance val.", flush=True)

    # 3. Chạy chuẩn W0 trên tập val (bỏ qua dòng đã ok nếu chạy lại).
    val_runs_csv = os.path.join(out_dir, "val_runs.csv")
    eff_rows = effective_val_runs(read_val_runs(val_runs_csv))
    val_vrp_map = dict(feat.list_split_vrp_files(instances_dir, "val"))
    val_names = [str(x) for x in val_ds["instance_names"].tolist()]

    w0_tasks = []
    for inst_name in val_names:
        if not is_run_ok(eff_rows.get((W0_ID, inst_name))):
            w0_tasks.append((W0_ID, inst_name, val_vrp_map[inst_name], ["--method", "cw"]))
    if w0_tasks:
        print(f"Đang giải W0 trên {len(w0_tasks)}/{len(val_names)} instance val...", flush=True)
        _evaluate_tasks_parallel(
            w0_tasks, exe_path, val_runs_csv, eff_rows, jobs, timeout,
            expected_mask, verify_state, solver_fn=solver_fn,
        )
    w0_distances = {name: float(eff_rows[(W0_ID, name)]["total_distance"]) for name in val_names}

    # 4. Huấn luyện các mô hình cơ sở và đánh giá toàn bộ ứng viên trên tập val bằng cw-scores.
    if grid == "score-forms":
        candidates = build_score_form_candidate_grid(include_t05_reference=True)
    else:
        candidates = build_t05_candidate_grid()

    by_model_key = {}
    model_order = []
    for spec in candidates:
        if spec.model_key not in by_model_key:
            by_model_key[spec.model_key] = []
            model_order.append(spec.model_key)
        by_model_key[spec.model_key].append(spec)

    fitted_models = {}
    fit_times = {}
    tmp_scores_dir = os.path.join(out_dir, "val_scores_tmp")

    X_train = train_ds["X"]
    y_bin_train = train_ds["y_bin"]
    y_freq_train = train_ds["y_freq"]
    X_val = val_ds["X"]
    val_offsets = val_ds["offsets"]
    val_pairs = val_ds["pairs"]
    val_num_custs = val_ds["num_customers"]
    val_name_to_idx = {name: i for i, name in enumerate(val_names)}

    for model_key in model_order:
        group = by_model_key[model_key]
        pending_by_cand = {}
        for spec in group:
            pending = [name for name in val_names if not is_run_ok(eff_rows.get((spec.candidate_id, name)))]
            pending_by_cand[spec.candidate_id] = pending

        if any(pending_by_cand.values()):
            base_spec = group[0]
            model, fit_sec = fit_model(base_spec, X_train, y_bin_train, y_freq_train)
            fitted_models[model_key] = model
            fit_times[model_key] = fit_sec
            raw_p_val = predict_raw_score(model, base_spec.model_type, X_val)
            print(f"Đã huấn luyện {model_key} trong {fit_sec:.2f}s.", flush=True)

            for spec in group:
                pending = pending_by_cand[spec.candidate_id]
                if not pending:
                    continue
                scores_val = compute_split_pair_scores(
                    raw_p_val, val_ds, spec.effective_form, param=spec.param
                )
                os.makedirs(tmp_scores_dir, exist_ok=True)
                created_tmp = []
                tasks = []
                try:
                    for inst_name in pending:
                        idx = val_name_to_idx[inst_name]
                        start = int(val_offsets[idx])
                        end = int(val_offsets[idx + 1])
                        csv_path = os.path.join(tmp_scores_dir, f"{inst_name}.csv")
                        feat.write_score_csv(
                            csv_path,
                            num_customers=int(val_num_custs[idx]),
                            candidate_pairs=val_pairs[start:end],
                            candidate_scores=scores_val[start:end],
                        )
                        created_tmp.append(csv_path)
                        tasks.append(
                            (
                                spec.candidate_id,
                                inst_name,
                                val_vrp_map[inst_name],
                                ["--method", "cw-scores", "--scores", csv_path],
                            )
                        )
                    _evaluate_tasks_parallel(
                        tasks, exe_path, val_runs_csv, eff_rows, jobs, timeout,
                        expected_mask, verify_state, solver_fn=solver_fn,
                    )
                finally:
                    for path in created_tmp:
                        if os.path.isfile(path):
                            os.remove(path)
                    try:
                        os.rmdir(tmp_scores_dir)
                    except OSError:
                        pass
        else:
            fit_times[model_key] = 0.0

    # 5. Tổng hợp kết quả chọn mô hình trên val, gộp vào selection.csv và ghi lại theo thứ hạng.
    candidate_results = []
    for spec in candidates:
        cand_dist = {name: float(eff_rows[(spec.candidate_id, name)]["total_distance"]) for name in val_names}
        metrics = compute_candidate_metrics(cand_dist, w0_distances, val_names)
        candidate_results.append(
            {
                "spec": spec,
                "fit_seconds": fit_times.get(spec.model_key, 0.0),
                **metrics,
            }
        )

    ranked_active = rank_candidates(candidate_results)
    selection_csv_path = os.path.join(out_dir, "selection.csv")
    existing_selection = read_selection_csv(selection_csv_path)
    merged_ranked = merge_selection_results(existing_selection, ranked_active)
    write_selection_csv(selection_csv_path, merged_ranked)

    best_entry = ranked_active[0]
    best_spec = best_entry["spec"]
    print(
        f"Ứng viên được chọn: {best_spec.candidate_id} "
        f"(form={best_spec.effective_form}, param={format_param(best_spec.param) or '-'}) | "
        f"val_objective={best_entry['val_objective']:.6f} "
        f"(cải thiện TB {best_entry['mean_improvement_pct']:+.2f}%, "
        f"trung vị {best_entry['median_improvement_pct']:+.2f}%, "
        f"W/T/L={best_entry['wins_vs_w0']}/{best_entry['ties_vs_w0']}/{best_entry['losses_vs_w0']}).",
        flush=True,
    )

    # Nếu resume bỏ qua bước huấn luyện mô hình thắng, huấn luyện lại tất định với random_state=0.
    if best_spec.model_key not in fitted_models:
        best_model, best_fit_sec = fit_model(best_spec, X_train, y_bin_train, y_freq_train)
        fitted_models[best_spec.model_key] = best_model
        best_entry["fit_seconds"] = best_fit_sec
    else:
        best_model = fitted_models[best_spec.model_key]

    # 6. Lưu model.pkl của ứng viên tốt nhất.
    model_pkl_path = os.path.join(out_dir, "model.pkl")
    with open(model_pkl_path, "wb") as f:
        pickle.dump(best_model, f)

    # 7. Tính permutation importance trên tập val.
    importance_info = compute_val_permutation_importance(
        best_model,
        best_spec.model_type,
        X_val,
        val_ds["y_bin"],
        val_ds["y_freq"],
        n_repeats=importance_repeats,
        random_state=RANDOM_STATE,
    )

    # 8. Ghi tệp điểm CSV cho mô hình đã chọn trên val và test (test không bao giờ đọc nhãn).
    scores_root = os.path.join(out_dir, "scores")
    best_raw_val = predict_raw_score(best_model, best_spec.model_type, X_val)
    best_scores_val = compute_split_pair_scores(
        best_raw_val, val_ds, best_spec.effective_form, param=best_spec.param
    )
    val_written = write_split_score_files(scores_root, "val", val_ds, best_scores_val)

    test_written = 0
    test_stats = None
    if not skip_test_scores:
        test_ds, _, test_hit = load_or_build_features(
            out_dir, instances_dir, "test", labels_dir=None, include_labels=False, rebuild=rebuild_features
        )
        print(f"Đặc trưng test={test_ds['X'].shape} ({'cache' if test_hit else 'mới'}, không đọc nhãn).", flush=True)
        best_raw_test = predict_raw_score(best_model, best_spec.model_type, test_ds["X"])
        best_scores_test = compute_split_pair_scores(
            best_raw_test, test_ds, best_spec.effective_form, param=best_spec.param
        )
        test_written = write_split_score_files(scores_root, "test", test_ds, best_scores_test)
        test_stats = {
            "num_instances": int(len(test_ds["instance_names"])),
            "num_candidate_pairs": int(test_ds["X"].shape[0]),
        }

    # 9. Ghi tệp tóm tắt w4.json.
    train_pos = int(np.sum(y_bin_train == 1))
    train_total = int(y_bin_train.shape[0])
    val_pos = int(np.sum(val_ds["y_bin"] == 1))
    val_total = int(val_ds["y_bin"].shape[0])

    top_10 = [
        _summarize_candidate_entry(item, rank_idx=idx)
        for idx, item in enumerate(ranked_active[:10], start=1)
    ]
    best_per_form = summarize_best_per_form(ranked_active)

    summary = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "grid": grid,
        "chosen": best_spec.to_dict(),
        "val_objective": best_entry["val_objective"],
        "w0_val_objective": 1.0,
        "val_metrics": {
            "num_instances": len(val_names),
            "mean_improvement_pct": best_entry["mean_improvement_pct"],
            "median_improvement_pct": best_entry["median_improvement_pct"],
            "wins_vs_w0": best_entry["wins_vs_w0"],
            "ties_vs_w0": best_entry["ties_vs_w0"],
            "losses_vs_w0": best_entry["losses_vs_w0"],
        },
        "top_10": top_10,
        "best_per_form": best_per_form,
        "train_stats": {
            "num_instances": int(len(train_ds["instance_names"])),
            "num_candidate_pairs": train_total,
            "positive_count": train_pos,
            "positive_rate": float(train_pos / train_total) if train_total > 0 else 0.0,
            "mean_freq": float(np.mean(y_freq_train)) if train_total > 0 else 0.0,
        },
        "val_stats": {
            "num_instances": int(len(val_ds["instance_names"])),
            "num_candidate_pairs": val_total,
            "positive_count": val_pos,
            "positive_rate": float(val_pos / val_total) if val_total > 0 else 0.0,
        },
        "test_stats": test_stats,
        "feature_names": list(feat.FEATURE_NAMES),
        "feature_importances_val": importance_info,
        "sanity_check": sanity_results,
        "scores_written": {"val": val_written, "test": test_written},
        "artifacts": {
            "model_pkl": model_pkl_path,
            "selection_csv": selection_csv_path,
            "val_runs_csv": val_runs_csv,
            "train_features_npz": train_cache,
            "val_features_npz": val_cache,
            "scores_dir": scores_root,
        },
        "cpu_verification": {
            "main_process": main_pin_info,
            "verified_workers": verify_state["verified_workers"],
            "sample_worker_pid": verify_state["sample_pid"],
            "sample_worker_mask": verify_state["sample_mask"],
            "sample_worker_priority": verify_state["sample_priority"],
        },
    }

    w4_json_path = os.path.join(out_dir, "w4.json")
    with open(w4_json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return summary


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh cho train_w4.py."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instances", default=DEFAULT_INSTANCES_DIR, help="Thư mục chứa train/val/test .vrp")
    parser.add_argument("--labels", default=DEFAULT_LABELS_DIR, help="Thư mục chứa nhãn PyVRP")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Thư mục đầu ra cho W4")
    parser.add_argument("--exe", default=DEFAULT_EXE, help="Đường dẫn tệp thực thi routecraft")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help=f"Số worker song song tối đa (1..{MAX_JOBS})")
    parser.add_argument("--affinity", default=hex(DEFAULT_AFFINITY), help="Mask CPU (mặc định 0x015 cho lane 1)")
    parser.add_argument("--no-pin", action="store_true", help="Tắt ghim CPU/độ ưu tiên (chỉ dùng cho kiểm thử)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Giới hạn thời gian mỗi lần giải (giây)")
    parser.add_argument("--rebuild-features", action="store_true", help="Tính lại cache đặc trưng .npz")
    parser.add_argument(
        "--grid",
        choices=("score-forms", "t05"),
        default="score-forms",
        help="Lưới ứng viên: 'score-forms' (46 dạng điểm kết hợp savings + mốc T05) hoặc 't05' (16 ứng viên cũ)",
    )
    parser.add_argument(
        "--sanity-count",
        type=int,
        default=DEFAULT_SANITY_COUNT,
        help="Số instance val kiểm tra sanity cw-scores == cw (mặc định 3)",
    )
    parser.add_argument(
        "--importance-repeats",
        type=int,
        default=DEFAULT_IMPORTANCE_REPEATS,
        help="Số lượt hoán vị tính permutation importance trên val (mặc định 5)",
    )
    parser.add_argument(
        "--skip-test-scores",
        action="store_true",
        help="Bỏ qua bước sinh tệp điểm cho tập test (mặc định: sinh đầy đủ val và test)",
    )
    return parser


def main(argv=None):
    """Điểm vào CLI cho quy trình huấn luyện và chọn mô hình W4."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    affinity = parse_affinity(args.affinity)
    run_pipeline(
        instances_dir=args.instances,
        labels_dir=args.labels,
        out_dir=args.out,
        exe=args.exe,
        jobs=args.jobs,
        affinity=affinity,
        no_pin=args.no_pin,
        timeout=args.timeout,
        rebuild_features=args.rebuild_features,
        sanity_count=args.sanity_count,
        importance_repeats=args.importance_repeats,
        skip_test_scores=args.skip_test_scores,
        grid=args.grid,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
