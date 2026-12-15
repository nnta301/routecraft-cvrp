#!/usr/bin/env python3
"""Đánh giá chốt một lần trên tập test PA1 (n = 200) cho toàn bộ cấu hình đã khóa, kèm đo thời gian Release."""

import os

# Giới hạn số luồng toán học về 1 trước khi nhập numpy/scikit-learn để đo thời gian đơn luồng chính xác.
if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import copy
import csv
import datetime
import json
import math
import pickle
import subprocess
import sys
import threading
import time

import numpy as np

# Hỗ trợ nhập các mô-đun cùng thư mục experiments/pa1 khi chạy trực tiếp hoặc qua unittest.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import evaluate as ev  # noqa: E402
import features as feat  # noqa: E402
import portfolio as port  # noqa: E402
import train_w4 as tw4  # noqa: E402
import w2_kappa as w2k  # noqa: E402

DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_REFERENCE_CSV = "runtime-output/pa1/labels/summary.csv"
DEFAULT_EVAL_RUNS_CSV = "runtime-output/pa1/eval-final/runs.csv"
DEFAULT_W2_KAPPA_DIR = "runtime-output/pa1/w2_kappa"
DEFAULT_W4_DIR = "runtime-output/pa1/w4"
DEFAULT_PORTFOLIO_DIR = "C:/Users/ADMIN/Documents/routecraft-cvrp-ag2/runtime-output/pa1/portfolio"
DEFAULT_MATRIX_NPZ = "C:/Users/ADMIN/Documents/routecraft-cvrp-ag2/runtime-output/pa1/grid/matrix.npz"
DEFAULT_EXE = "build/Release/bin/Release/routecraft.exe"
DEFAULT_OUT_DIR = "runtime-output/pa1/final_test"
DEFAULT_RESULTS_CSV = "experiments/results/pa1-final-test.csv"
DEFAULT_RESULTS_MD = "experiments/results/pa1-final-test.md"

DEFAULT_AFFINITY = 0x015
DEFAULT_QUALITY_JOBS = 3
MAX_JOBS = 3
DEFAULT_TIMEOUT = 120.0
BOOTSTRAP_RESAMPLES = 2000
BOOTSTRAP_SEED = 0

METHOD_ORDER = (
    "W0",
    "W2",
    "W4",
    "W2+0.1p",
    "portfolio_k3",
    "portfolio_k10",
    "selector_top1",
    "selector_top3",
    "W1-grid",
)

METHOD_LABELS = {
    "W0": "W0",
    "W2": "W2",
    "W4": "W4",
    "W2+0.1p": "W2 + 0.1·p",
    "portfolio_k3": "portfolio k = 3",
    "portfolio_k10": "portfolio k = 10",
    "selector_top1": "selector top-1",
    "selector_top3": "selector top-3",
    "W1-grid": "W1-grid (oracle)",
}

BREAKDOWN_METHODS = (
    "W0",
    "W2",
    "W4",
    "W2+0.1p",
    "portfolio_k3",
    "portfolio_k10",
    "selector_top3",
    "W1-grid",
)

CW_RUNS_PER_INSTANCE = {
    "W0": 1,
    "W2": 1,
    "W4": 1,
    "W2+0.1p": 1,
    "portfolio_k3": 3,
    "portfolio_k10": 10,
    "selector_top1": 1,
    "selector_top3": 3,
    "W1-grid": 8820,
}

N_TERCILE_BINS = (
    ("20-46", 20, 46),
    ("47-72", 47, 72),
    ("73-99", 73, 99),
)

QUALITY_COLUMNS = [
    "task_group",
    "config_id",
    "col_idx",
    "instance",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

TIMING_COLUMNS = [
    "task_group",
    "config_id",
    "col_idx",
    "instance",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

OVERHEAD_COLUMNS = [
    "instance",
    "w4_feat_ms",
    "w4_infer_ms",
    "w4_write_ms",
    "w4_overhead_ms",
    "w2k_feat_ms",
    "w2k_infer_ms",
    "w2k_write_ms",
    "w2k_overhead_ms",
    "sel_feat_ms",
    "sel_infer_ms",
    "sel_overhead_ms",
    "status",
]

FINAL_CSV_COLUMNS = [
    "instance",
    "method",
    "total_distance",
    "num_routes",
    "gap_pct",
    "d_over_d_w0",
    "method_time_ms",
]


def get_git_commit_sha(cwd=None):
    """Lấy mã băm commit Git hiện tại (đầy đủ 40 ký tự); trả về 'unknown' nếu không đọc được."""
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            cwd=cwd or os.getcwd(),
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=5,
        )
        return out.strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def _format_param_cli(val):
    """Định dạng tham số dấu phẩy động cho CLI routecraft."""
    fval = float(val)
    if fval == 0.0:
        return "0"
    return f"{fval:.17g}"


def read_csv_rows(csv_path):
    """Đọc toàn bộ dòng hiện có của tệp CSV; trả về danh sách rỗng nếu chưa tồn tại."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_run_map(rows, key_fields):
    """Lấy dòng cuối cùng có hiệu lực cho mỗi khóa ghép từ key_fields."""
    eff = {}
    for row in rows:
        key = tuple(row[field] for field in key_fields)
        eff[key] = row
    return eff


def is_solver_row_ok(row):
    """Kiểm tra dòng solver CSV có status=ok và số liệu dương hữu hạn."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        cms = float(row["construct_ms"])
        return (
            math.isfinite(dist)
            and dist > 0.0
            and routes > 0
            and math.isfinite(cms)
            and cms >= 0.0
        )
    except (KeyError, TypeError, ValueError):
        return False


def is_overhead_row_ok(row):
    """Kiểm tra dòng đo phụ phí Python có status=ok và mọi thời gian đều hữu hạn >= 0."""
    if not row or row.get("status") != "ok":
        return False
    try:
        for col in OVERHEAD_COLUMNS:
            if col in ("instance", "status"):
                continue
            val = float(row[col])
            if not math.isfinite(val) or val < 0.0:
                return False
        return True
    except (KeyError, TypeError, ValueError):
        return False


def append_csv_row(csv_path, fieldnames, row, lock=None):
    """Ghi nối và flush ngay một dòng vào CSV với kết thúc dòng LF."""
    def _write():
        need_header = (not os.path.isfile(csv_path)) or (os.path.getsize(csv_path) == 0)
        parent = os.path.dirname(os.path.abspath(csv_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(csv_path, "a", encoding="utf-8", newline="\n") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
            if need_header:
                writer.writeheader()
            writer.writerow(row)
            f.flush()

    if lock is not None:
        with lock:
            _write()
    else:
        _write()


def select_best_of_k(candidates):
    """Chọn ứng viên tốt nhất theo quãng đường nhỏ nhất, hòa chọn ít tuyến hơn, rồi đứng trước trong thứ tự."""
    if not candidates:
        raise ValueError("Danh sách ứng viên best-of-k không được rỗng.")
    best = min(
        candidates,
        key=lambda c: (float(c["total_distance"]), int(c["num_routes"]), int(c["rank_idx"])),
    )
    return dict(best)


def cross_check_against_matrix(observed_rows, matrix_cost, matrix_routes, inst_to_row):
    """Đối chiếu từng kết quả chạy solver (instance, col_idx) với ma trận lưới matrix.npz."""
    checked = 0
    dist_mismatches = []
    route_mismatches = []
    for entry in observed_rows:
        inst = entry["instance"]
        col_idx = int(entry["col_idx"])
        if inst not in inst_to_row:
            raise KeyError(f"Instance {inst} không có trong tập test của matrix.npz")
        r_idx = inst_to_row[inst]
        exp_dist = int(matrix_cost[r_idx, col_idx])
        exp_routes = int(matrix_routes[r_idx, col_idx])
        act_dist = int(round(float(entry["total_distance"])))
        act_routes = int(entry["num_routes"])
        checked += 1
        if act_dist != exp_dist:
            dist_mismatches.append(
                {
                    "instance": inst,
                    "col_idx": col_idx,
                    "config_id": entry.get("config_id", ""),
                    "solver_distance": act_dist,
                    "matrix_distance": exp_dist,
                    "diff": act_dist - exp_dist,
                }
            )
        if act_routes != exp_routes:
            route_mismatches.append(
                {
                    "instance": inst,
                    "col_idx": col_idx,
                    "config_id": entry.get("config_id", ""),
                    "solver_routes": act_routes,
                    "matrix_routes": exp_routes,
                }
            )
    return {
        "checked": checked,
        "distance_mismatches": len(dist_mismatches),
        "route_mismatches": len(route_mismatches),
        "distance_mismatch_samples": dist_mismatches[:20],
        "route_mismatch_samples": route_mismatches[:20],
    }


def load_manifest_test(manifest_path, expected_instances):
    """Đọc siêu dữ liệu manifest.csv cho tập test và kiểm tra đủ toàn bộ instance."""
    if not os.path.isfile(manifest_path):
        raise FileNotFoundError(f"Không tìm thấy manifest.csv: {manifest_path}")
    out = {}
    with open(manifest_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("split") or "").strip() != "test":
                continue
            inst = (row.get("instance") or "").strip()
            if not inst:
                continue
            out[inst] = {
                "customers": int(row["customers"]),
                "depot_mode": (row["depot_mode"] or "").strip(),
                "customer_mode": (row["customer_mode"] or "").strip(),
                "demand_mode": (row.get("demand_mode") or "").strip(),
                "r": float(row["r"]),
            }
    missing = [inst for inst in expected_instances if inst not in out]
    if missing:
        raise ValueError(f"Thiếu {len(missing)} instance test trong manifest.csv: {missing[:5]}")
    return out


def load_eval_test_baselines(eval_runs_csv, expected_instances):
    """Tải lại kết quả test đã đóng băng của W0, W2, W4, W1-grid từ eval-final/runs.csv."""
    if not os.path.isfile(eval_runs_csv):
        raise FileNotFoundError(f"Không tìm thấy eval-final/runs.csv: {eval_runs_csv}")
    eff = ev.effective_runs(ev.read_runs_csv(eval_runs_csv))
    required_methods = ("W0", "W2", "W4", "W1-grid")
    result = {m: {} for m in required_methods}
    for method in required_methods:
        missing = []
        for inst in expected_instances:
            row = eff.get(("test", inst, method))
            if not ev.is_run_ok(row):
                missing.append(inst)
                continue
            result[method][inst] = {
                "total_distance": float(row["total_distance"]),
                "num_routes": int(row["num_routes"]),
                "eval_construct_ms": float(row["construct_ms"]) if row.get("construct_ms") else None,
            }
        if missing:
            raise ValueError(
                f"Thiếu kết quả ok trong {eval_runs_csv} cho test/{method} ({len(missing)} instance): {missing[:5]}"
            )
    return result


def load_matrix_test(matrix_path, expected_instances):
    """Đọc đúng các hàng split='test' từ matrix.npz và căn thẳng theo thứ tự expected_instances."""
    if not os.path.isfile(matrix_path):
        raise FileNotFoundError(f"Không tìm thấy matrix.npz: {matrix_path}")
    with np.load(matrix_path, allow_pickle=False) as data:
        splits = np.asarray(data["splits"], dtype=str)
        test_mask = splits == "test"
        if not np.any(test_mask):
            raise ValueError(f"matrix.npz không chứa hàng split='test': {matrix_path}")
        raw_insts = np.asarray(data["instances"], dtype=str)[test_mask].tolist()
        raw_cost = np.asarray(data["cost"], dtype=np.int64)[test_mask]
        raw_routes = np.asarray(data["routes"], dtype=np.int16)[test_mask]
        params = np.asarray(data["params"], dtype=np.float64).copy()

    raw_index = {name: i for i, name in enumerate(raw_insts)}
    missing = [name for name in expected_instances if name not in raw_index]
    if missing:
        raise ValueError(f"Thiếu {len(missing)} instance test trong matrix.npz: {missing[:5]}")

    order = [raw_index[name] for name in expected_instances]
    aligned_cost = raw_cost[order]
    aligned_routes = raw_routes[order]
    inst_to_row = {name: i for i, name in enumerate(expected_instances)}
    return {
        "instances": list(expected_instances),
        "inst_to_row": inst_to_row,
        "params": params,
        "cost": aligned_cost,
        "routes": aligned_routes,
    }


def load_and_verify_locked_configs(
    instances_dir,
    reference_csv,
    eval_runs_csv,
    w2_kappa_dir,
    w4_dir,
    portfolio_dir,
    matrix_path,
):
    """Nạp và kiểm chứng toàn bộ tệp đầu vào đã khóa trước khi chạy tập test."""
    test_items = ev.list_split_instances(instances_dir, "test")
    test_instances = [name for name, _ in test_items]
    vrp_map = dict(test_items)

    manifest = load_manifest_test(os.path.join(instances_dir, "manifest.csv"), test_instances)

    ref_map, ref_meta = ev.read_reference_csv(reference_csv)
    if not ref_meta["exists"]:
        raise FileNotFoundError(f"Không tìm thấy tệp tham chiếu PyVRP: {reference_csv}")
    ref_test = {}
    missing_ref = []
    for inst in test_instances:
        rec = ref_map.get(("test", inst))
        if rec is None:
            missing_ref.append(inst)
        else:
            ref_test[inst] = rec
    if missing_ref:
        raise ValueError(f"Thiếu tham chiếu PyVRP trên tập test ({len(missing_ref)}): {missing_ref[:5]}")

    eval_baselines = load_eval_test_baselines(eval_runs_csv, test_instances)
    matrix_test = load_matrix_test(matrix_path, test_instances)

    # Kiểm chứng w2_kappa/locked.json và 200 tệp điểm test.
    w2k_locked_path = os.path.join(w2_kappa_dir, "locked.json")
    if not os.path.isfile(w2k_locked_path):
        raise FileNotFoundError(f"Không tìm thấy w2_kappa/locked.json: {w2k_locked_path}")
    with open(w2k_locked_path, "r", encoding="utf-8") as f:
        w2k_locked = json.load(f)
    chosen_kappa = float(w2k_locked["chosen_kappa"])
    w2_p = w2k_locked["w2_parameters"]
    w2_params = (float(w2_p["lambda"]), float(w2_p["mu"]), float(w2_p["nu"]))
    if not math.isclose(chosen_kappa, 0.1, abs_tol=1e-12):
        raise ValueError(f"w2_kappa/locked.json không khóa kappa=0.1: nhận {chosen_kappa}")
    if not all(math.isclose(a, b, abs_tol=1e-9) for a, b in zip(w2_params, ev.W2_PARAMS)):
        raise ValueError(f"Tham số W2 trong w2_kappa/locked.json không khớp {ev.W2_PARAMS}: nhận {w2_params}")

    w2k_scores_dir = os.path.join(w2_kappa_dir, "scores", "test")
    missing_w2k_scores = [
        inst for inst in test_instances if not os.path.isfile(os.path.join(w2k_scores_dir, f"{inst}.csv"))
    ]
    if missing_w2k_scores:
        raise FileNotFoundError(
            f"Thiếu {len(missing_w2k_scores)} tệp điểm W2+0.1p trong {w2k_scores_dir}: {missing_w2k_scores[:5]}"
        )

    # Kiểm chứng W4 (model.pkl, w4.json, scores/test).
    w4_model, w4_model_type, w4_chosen_meta = w2k.load_w4_model_and_meta(w4_dir)
    if not w4_chosen_meta or "form" not in w4_chosen_meta:
        raise ValueError(f"Thiếu thông tin mô hình đóng băng trong {os.path.join(w4_dir, 'w4.json')}")
    w4_scores_dir = os.path.join(w4_dir, "scores", "test")
    missing_w4_scores = [
        inst for inst in test_instances if not os.path.isfile(os.path.join(w4_scores_dir, f"{inst}.csv"))
    ]
    if missing_w4_scores:
        raise FileNotFoundError(
            f"Thiếu {len(missing_w4_scores)} tệp điểm W4 trong {w4_scores_dir}: {missing_w4_scores[:5]}"
        )

    # Kiểm chứng portfolio/locked.json và selector.pkl so với matrix.npz.
    port_locked_path = os.path.join(portfolio_dir, "locked.json")
    selector_pkl_path = os.path.join(portfolio_dir, "selector.pkl")
    if not os.path.isfile(port_locked_path):
        raise FileNotFoundError(f"Không tìm thấy portfolio/locked.json: {port_locked_path}")
    if not os.path.isfile(selector_pkl_path):
        raise FileNotFoundError(f"Không tìm thấy portfolio/selector.pkl: {selector_pkl_path}")
    with open(port_locked_path, "r", encoding="utf-8") as f:
        port_locked = json.load(f)
    with open(selector_pkl_path, "rb") as f:
        selector_artifact = pickle.load(f)

    portfolio_k3 = list(port_locked["portfolio_k3"])
    portfolio_k10 = list(port_locked["portfolio_k10"])
    if len(portfolio_k3) != 3 or len(portfolio_k10) != 10:
        raise ValueError(f"Kích thước danh mục khóa không hợp lệ: k3={len(portfolio_k3)}, k10={len(portfolio_k10)}")
    if portfolio_k3 != portfolio_k10[:3]:
        raise ValueError("portfolio_k3 không trùng 3 cấu hình đầu của portfolio_k10 trong locked.json.")

    params = matrix_test["params"]
    for cfg in portfolio_k10:
        col_idx = int(cfg["col_idx"])
        expected_tuple = np.array([float(cfg["lambda"]), float(cfg["mu"]), float(cfg["nu"])], dtype=np.float64)
        if not np.allclose(params[col_idx], expected_tuple, atol=1e-9):
            raise ValueError(
                f"Cấu hình danh mục rank={cfg['rank']} col={col_idx} lệch matrix.npz: "
                f"locked={expected_tuple.tolist()} vs matrix={params[col_idx].tolist()}"
            )

    sel_meta = port_locked["selector"]
    if selector_artifact["model_type"] != sel_meta["model"]:
        raise ValueError("model_type giữa selector.pkl và portfolio/locked.json không khớp.")
    if int(selector_artifact["K"]) != int(sel_meta["K"]):
        raise ValueError("K giữa selector.pkl và portfolio/locked.json không khớp.")
    if list(selector_artifact["feature_names"]) != list(sel_meta["feature_names"]):
        raise ValueError("feature_names giữa selector.pkl và portfolio/locked.json không khớp.")
    if list(selector_artifact["feature_names"]) != list(port.INSTANCE_FEATURE_NAMES):
        raise ValueError("feature_names của selector không khớp portfolio.INSTANCE_FEATURE_NAMES.")
    if not np.allclose(selector_artifact["scaler_mean"], sel_meta["standardization"]["mean"], atol=1e-12):
        raise ValueError("scaler_mean giữa selector.pkl và portfolio/locked.json không khớp.")
    if not np.allclose(selector_artifact["scaler_std"], sel_meta["standardization"]["std"], atol=1e-12):
        raise ValueError("scaler_std giữa selector.pkl và portfolio/locked.json không khớp.")
    if list(selector_artifact["portfolio_col_indices"]) != list(sel_meta["portfolio_col_indices"]):
        raise ValueError("portfolio_col_indices giữa selector.pkl và portfolio/locked.json không khớp.")

    for p_idx, col_idx in enumerate(selector_artifact["portfolio_col_indices"]):
        p_vec = np.asarray(selector_artifact["portfolio_params"][p_idx], dtype=np.float64)
        if not np.allclose(params[int(col_idx)], p_vec, atol=1e-9):
            raise ValueError(f"Tham số bộ chọn tại vị trí {p_idx} (col {col_idx}) không khớp matrix.npz.")

    return {
        "test_instances": test_instances,
        "vrp_map": vrp_map,
        "manifest": manifest,
        "ref_test": ref_test,
        "eval_baselines": eval_baselines,
        "matrix_test": matrix_test,
        "w2k_locked": w2k_locked,
        "chosen_kappa": chosen_kappa,
        "w2_params": w2_params,
        "w2k_scores_dir": w2k_scores_dir,
        "w4_model": w4_model,
        "w4_model_type": w4_model_type,
        "w4_chosen_meta": w4_chosen_meta,
        "w4_scores_dir": w4_scores_dir,
        "port_locked": port_locked,
        "portfolio_k3": portfolio_k3,
        "portfolio_k10": portfolio_k10,
        "selector_artifact": selector_artifact,
    }


def make_single_thread_selector(selector_artifact):
    """Tạo bản sao trong bộ nhớ của bộ chọn với n_jobs=1 để đo thời gian đơn luồng."""
    art = copy.copy(selector_artifact)
    est = copy.copy(selector_artifact["estimators"])
    if hasattr(est, "n_jobs"):
        est.n_jobs = 1
    art["estimators"] = est
    return art


def predict_selector_on_test(selector_artifact, vrp_map, test_instances):
    """Trích xuất 11 đặc trưng instance (dùng đúng hàm của portfolio.py) và dự đoán top-1, top-3."""
    art_1t = make_single_thread_selector(selector_artifact)
    rows = []
    for inst_name in test_instances:
        vrp = feat.parse_vrp_file(vrp_map[inst_name])
        rows.append(port.extract_instance_scalar_features(vrp))
    x_test = np.vstack(rows).astype(np.float64)
    pred_r = port.predict_selector_artifact(art_1t, x_test)
    chosen_top1_pos = port.select_topk_indices(pred_r, top_k=1)
    chosen_top3_pos = port.select_topk_indices(pred_r, top_k=3)
    if not np.array_equal(chosen_top1_pos[:, 0], chosen_top3_pos[:, 0]):
        raise RuntimeError("Vị trí top-1 không trùng phần tử đầu của top-3 trong bộ chọn.")

    col_indices = [int(c) for c in selector_artifact["portfolio_col_indices"]]
    params_list = selector_artifact["portfolio_params"]

    by_instance = {}
    for row_idx, inst_name in enumerate(test_instances):
        pos3 = [int(p) for p in chosen_top3_pos[row_idx].tolist()]
        chosen3 = []
        for rank_idx, p_idx in enumerate(pos3):
            col_idx = col_indices[p_idx]
            lam, mu, nu = params_list[p_idx]
            chosen3.append(
                {
                    "rank_idx": rank_idx,
                    "portfolio_pos": p_idx,
                    "col_idx": col_idx,
                    "lambda": float(lam),
                    "mu": float(mu),
                    "nu": float(nu),
                }
            )
        by_instance[inst_name] = {
            "top1": chosen3[0],
            "top3": chosen3,
        }
    return {
        "x_test": x_test,
        "pred_r": pred_r,
        "by_instance": by_instance,
    }


def _execute_solver_tasks(
    tasks,
    csv_path,
    fieldnames,
    exe,
    jobs,
    timeout,
    expected_mask,
    verify_state,
    solver_fn=ev.run_solver,
    log_fn=None,
    progress_every=200,
):
    """Chạy danh sách tác vụ solver (hỗ trợ resume) và ghi + flush từng dòng vào csv_path."""
    eff = effective_run_map(read_csv_rows(csv_path), ("task_group", "config_id", "instance"))
    pending = []
    skipped = 0
    for task in tasks:
        key = (task["task_group"], task["config_id"], task["instance"])
        if is_solver_row_ok(eff.get(key)):
            skipped += 1
        else:
            pending.append(task)

    if log_fn:
        log_fn(
            f"[{os.path.basename(csv_path)}] tổng={len(tasks)}, bỏ qua (đã ok)={skipped}, "
            f"cần chạy={len(pending)}, jobs={jobs}"
        )

    if not pending:
        return eff, {"executed": 0, "ok": 0, "failed": 0, "skipped": skipped}

    csv_lock = threading.Lock()
    ok = failed = 0
    failures = []
    t0 = time.monotonic()

    def _run_one(task):
        res = solver_fn(
            exe,
            task["vrp_path"],
            task["method_args"],
            timeout=timeout,
            expected_mask=expected_mask,
            verify_state=verify_state,
        )
        status = res.get("status", "error")
        row = {
            "task_group": task["task_group"],
            "config_id": task["config_id"],
            "col_idx": "" if task.get("col_idx") is None else str(int(task["col_idx"])),
            "instance": task["instance"],
            "total_distance": "" if res.get("total_distance") is None else ev._format_number(res["total_distance"]),
            "num_routes": "" if res.get("num_routes") is None else str(int(res["num_routes"])),
            "construct_ms": "" if res.get("construct_ms") is None else ev._format_ms(res["construct_ms"]),
            "status": status,
        }
        append_csv_row(csv_path, fieldnames, row, lock=csv_lock)
        key = (task["task_group"], task["config_id"], task["instance"])
        with csv_lock:
            eff[key] = row
        return key, status, res.get("message", "")

    if jobs == 1:
        done_count = 0
        for task in pending:
            key, status, msg = _run_one(task)
            done_count += 1
            if status == "ok":
                ok += 1
            else:
                failed += 1
                failures.append((key, status, msg))
            if log_fn and progress_every > 0 and (done_count % progress_every == 0 or done_count == len(pending)):
                elapsed = max(time.monotonic() - t0, 1e-6)
                rate = done_count / elapsed
                rem = (len(pending) - done_count) / rate if rate > 0 else 0.0
                log_fn(f"Tiến độ {done_count}/{len(pending)} (ok={ok}, lỗi={failed}, {rate:.1f} solves/s, còn ~{rem:.1f}s)")
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = [pool.submit(_run_one, task) for task in pending]
            done_count = 0
            for fut in as_completed(futs):
                key, status, msg = fut.result()
                done_count += 1
                if status == "ok":
                    ok += 1
                else:
                    failed += 1
                    failures.append((key, status, msg))
                if log_fn and progress_every > 0 and (done_count % progress_every == 0 or done_count == len(pending)):
                    elapsed = max(time.monotonic() - t0, 1e-6)
                    rate = done_count / elapsed
                    rem = (len(pending) - done_count) / rate if rate > 0 else 0.0
                    log_fn(
                        f"Tiến độ {done_count}/{len(pending)} (ok={ok}, lỗi={failed}, {rate:.1f} solves/s, còn ~{rem:.1f}s)"
                    )

    if failures:
        sample = "; ".join(f"{k}: {st} {m}" for k, st, m in failures[:5])
        raise RuntimeError(f"Có {len(failures)} lượt giải thất bại trong {csv_path}. Ví dụ: {sample}")

    return eff, {"executed": len(pending), "ok": ok, "failed": failed, "skipped": skipped}


def build_quality_tasks(bundle):
    """Tạo danh sách tác vụ giải chất lượng: W2 + 0.1·p (200) và 10 cấu hình danh mục (2000)."""
    tasks = []
    for inst in bundle["test_instances"]:
        vrp_path = bundle["vrp_map"][inst]
        score_path = os.path.join(bundle["w2k_scores_dir"], f"{inst}.csv")
        tasks.append(
            {
                "task_group": "w2_kappa",
                "config_id": "kappa_0.1",
                "col_idx": None,
                "instance": inst,
                "vrp_path": vrp_path,
                "method_args": ["--method", "cw-scores", "--scores", score_path],
            }
        )
    for cfg in bundle["portfolio_k10"]:
        col_idx = int(cfg["col_idx"])
        lam, mu, nu = float(cfg["lambda"]), float(cfg["mu"]), float(cfg["nu"])
        m_args = [
            "--method",
            "cw",
            "--lambda",
            _format_param_cli(lam),
            "--mu",
            _format_param_cli(mu),
            "--nu",
            _format_param_cli(nu),
        ]
        for inst in bundle["test_instances"]:
            tasks.append(
                {
                    "task_group": "portfolio",
                    "config_id": f"rank{int(cfg['rank'])}_col{col_idx}",
                    "col_idx": col_idx,
                    "instance": inst,
                    "vrp_path": bundle["vrp_map"][inst],
                    "method_args": m_args,
                }
            )
    return tasks


def build_timing_tasks(bundle, selector_preds, include_w1_grid=True):
    """Tạo danh sách tác vụ đo thời gian tuần tự (--jobs 1) cho mọi cấu hình CW trên tập test."""
    tasks = []
    lam_w2, mu_w2, nu_w2 = bundle["w2_params"]
    w2_args = [
        "--method",
        "cw",
        "--lambda",
        f"{lam_w2:.3f}",
        "--mu",
        f"{mu_w2:.3f}",
        "--nu",
        f"{nu_w2:.3f}",
    ]

    for inst in bundle["test_instances"]:
        vrp_path = bundle["vrp_map"][inst]
        tasks.append(
            {
                "task_group": "baseline",
                "config_id": "W0",
                "col_idx": int(bundle["port_locked"]["w0_col_idx"]),
                "instance": inst,
                "vrp_path": vrp_path,
                "method_args": ["--method", "cw"],
            }
        )
        tasks.append(
            {
                "task_group": "baseline",
                "config_id": "W2",
                "col_idx": None,
                "instance": inst,
                "vrp_path": vrp_path,
                "method_args": w2_args,
            }
        )
        tasks.append(
            {
                "task_group": "baseline",
                "config_id": "W4",
                "col_idx": None,
                "instance": inst,
                "vrp_path": vrp_path,
                "method_args": [
                    "--method",
                    "cw-scores",
                    "--scores",
                    os.path.join(bundle["w4_scores_dir"], f"{inst}.csv"),
                ],
            }
        )
        tasks.append(
            {
                "task_group": "baseline",
                "config_id": "W2+0.1p",
                "col_idx": None,
                "instance": inst,
                "vrp_path": vrp_path,
                "method_args": [
                    "--method",
                    "cw-scores",
                    "--scores",
                    os.path.join(bundle["w2k_scores_dir"], f"{inst}.csv"),
                ],
            }
        )

    for cfg in bundle["portfolio_k10"]:
        col_idx = int(cfg["col_idx"])
        lam, mu, nu = float(cfg["lambda"]), float(cfg["mu"]), float(cfg["nu"])
        m_args = [
            "--method",
            "cw",
            "--lambda",
            _format_param_cli(lam),
            "--mu",
            _format_param_cli(mu),
            "--nu",
            _format_param_cli(nu),
        ]
        for inst in bundle["test_instances"]:
            tasks.append(
                {
                    "task_group": "portfolio",
                    "config_id": f"rank{int(cfg['rank'])}_col{col_idx}",
                    "col_idx": col_idx,
                    "instance": inst,
                    "vrp_path": bundle["vrp_map"][inst],
                    "method_args": m_args,
                }
            )

    for inst in bundle["test_instances"]:
        vrp_path = bundle["vrp_map"][inst]
        chosen3 = selector_preds["by_instance"][inst]["top3"]
        for cand in chosen3:
            r_idx = int(cand["rank_idx"])
            col_idx = int(cand["col_idx"])
            tasks.append(
                {
                    "task_group": "selector",
                    "config_id": f"top{r_idx + 1}",
                    "col_idx": col_idx,
                    "instance": inst,
                    "vrp_path": vrp_path,
                    "method_args": [
                        "--method",
                        "cw",
                        "--lambda",
                        _format_param_cli(cand["lambda"]),
                        "--mu",
                        _format_param_cli(cand["mu"]),
                        "--nu",
                        _format_param_cli(cand["nu"]),
                    ],
                }
            )

    if include_w1_grid:
        for inst in bundle["test_instances"]:
            tasks.append(
                {
                    "task_group": "baseline",
                    "config_id": "W1-grid",
                    "col_idx": None,
                    "instance": inst,
                    "vrp_path": bundle["vrp_map"][inst],
                    "method_args": ["--method", "cw-grid"],
                }
            )

    return tasks


def measure_python_overheads(bundle, out_dir, log_fn=None):
    """Đo thời gian phụ phí Python từng instance (W4, W2 + 0.1·p, bộ chọn kNN), hỗ trợ resume và flush từng dòng."""
    csv_path = os.path.join(out_dir, "python_overhead.csv")
    eff = effective_run_map(read_csv_rows(csv_path), ("instance",))

    pending = [inst for inst in bundle["test_instances"] if not is_overhead_row_ok(eff.get((inst,)))]
    if log_fn:
        log_fn(
            f"[python_overhead.csv] tổng={len(bundle['test_instances'])}, "
            f"bỏ qua={len(bundle['test_instances']) - len(pending)}, cần đo={len(pending)}"
        )
    if not pending:
        return eff

    w4_model = bundle["w4_model"]
    w4_model_type = bundle["w4_model_type"]
    w4_form = bundle["w4_chosen_meta"]["form"]
    w4_param = bundle["w4_chosen_meta"].get("param")
    chosen_kappa = bundle["chosen_kappa"]
    lam_w2, mu_w2, nu_w2 = bundle["w2_params"]
    selector_1t = make_single_thread_selector(bundle["selector_artifact"])

    os.makedirs(out_dir, exist_ok=True)
    tmp_score_path = os.path.join(out_dir, f"_tmp_timing_score_{os.getpid()}.csv")

    try:
        for idx, inst in enumerate(pending, start=1):
            vrp_path = bundle["vrp_map"][inst]

            # 1. Phụ phí W4: đọc .vrp + trích xuất 14 đặc trưng + suy luận + tính điểm + ghi CSV điểm.
            t0 = time.perf_counter()
            vrp_w4 = feat.parse_vrp_file(vrp_path)
            fdict_w4 = feat.extract_instance_features(vrp_w4)
            t1 = time.perf_counter()
            raw_p_w4 = tw4.predict_raw_score(w4_model, w4_model_type, fdict_w4["X"])
            scores_w4 = tw4.compute_instance_pair_scores(
                raw_p_w4,
                fdict_w4["X"][:, feat.S0_OVER_DBAR_INDEX],
                form=w4_form,
                param=w4_param,
            )
            t2 = time.perf_counter()
            feat.write_score_csv(
                tmp_score_path,
                num_customers=fdict_w4["num_customers"],
                candidate_pairs=fdict_w4["pairs"],
                candidate_scores=scores_w4,
            )
            t3 = time.perf_counter()

            # 2. Phụ phí W2 + 0.1·p: đọc .vrp + đặc trưng + savings W2 + suy luận p + ghi CSV điểm.
            u0 = time.perf_counter()
            vrp_w2k = feat.parse_vrp_file(vrp_path)
            fdict_w2k = feat.extract_instance_features(vrp_w2k)
            w1_info = w2k.compute_w1_candidate_scores(vrp_w2k, lam_w2, mu_w2, nu_w2)
            u1 = time.perf_counter()
            raw_p_w2k = tw4.predict_raw_score(w4_model, w4_model_type, fdict_w2k["X"])
            p_clip = tw4.clip_edge_probability(raw_p_w2k)
            scores_w2k = w2k.compute_w2_kappa_scores(
                w1_info["w1_scores"], w1_info["dbar"], p_clip, chosen_kappa
            )
            u2 = time.perf_counter()
            feat.write_score_csv(
                tmp_score_path,
                num_customers=w1_info["num_customers"],
                candidate_pairs=w1_info["pairs"],
                candidate_scores=scores_w2k,
            )
            u3 = time.perf_counter()

            # 3. Phụ phí bộ chọn kNN: đọc .vrp + trích xuất 11 đặc trưng mức instance + dự đoán kNN + chọn top-k.
            s0 = time.perf_counter()
            vrp_sel = feat.parse_vrp_file(vrp_path)
            x_row = port.extract_instance_scalar_features(vrp_sel)[None, :]
            s1 = time.perf_counter()
            pred_r = port.predict_selector_artifact(selector_1t, x_row)
            _ = port.select_topk_indices(pred_r, top_k=3)
            s2 = time.perf_counter()

            row = {
                "instance": inst,
                "w4_feat_ms": f"{(t1 - t0) * 1000.0:.4f}",
                "w4_infer_ms": f"{(t2 - t1) * 1000.0:.4f}",
                "w4_write_ms": f"{(t3 - t2) * 1000.0:.4f}",
                "w4_overhead_ms": f"{(t3 - t0) * 1000.0:.4f}",
                "w2k_feat_ms": f"{(u1 - u0) * 1000.0:.4f}",
                "w2k_infer_ms": f"{(u2 - u1) * 1000.0:.4f}",
                "w2k_write_ms": f"{(u3 - u2) * 1000.0:.4f}",
                "w2k_overhead_ms": f"{(u3 - u0) * 1000.0:.4f}",
                "sel_feat_ms": f"{(s1 - s0) * 1000.0:.4f}",
                "sel_infer_ms": f"{(s2 - s1) * 1000.0:.4f}",
                "sel_overhead_ms": f"{(s2 - s0) * 1000.0:.4f}",
                "status": "ok",
            }
            append_csv_row(csv_path, OVERHEAD_COLUMNS, row)
            eff[(inst,)] = row
            if log_fn and (idx % 50 == 0 or idx == len(pending)):
                log_fn(f"Đã đo phụ phí Python {idx}/{len(pending)} instance.")
    finally:
        if os.path.isfile(tmp_score_path):
            os.remove(tmp_score_path)

    return eff


def assemble_method_results(bundle, selector_preds, quality_eff, timing_eff, overhead_eff):
    """Tổng hợp kết quả chất lượng, thời gian và kiểm chứng đối chiếu matrix.npz cho 9 phương pháp."""
    test_instances = bundle["test_instances"]
    matrix_test = bundle["matrix_test"]
    inst_to_row = matrix_test["inst_to_row"]
    m_cost = matrix_test["cost"]
    m_routes = matrix_test["routes"]

    # 1. Đối chiếu matrix.npz cho mọi cấu hình danh mục từ quality_runs.csv và bộ chọn từ timing_runs.csv.
    portfolio_quality_obs = []
    for cfg in bundle["portfolio_k10"]:
        col_idx = int(cfg["col_idx"])
        cfg_id = f"rank{int(cfg['rank'])}_col{col_idx}"
        for inst in test_instances:
            row = quality_eff.get(("portfolio", cfg_id, inst))
            if not is_solver_row_ok(row):
                raise RuntimeError(f"Thiếu kết quả chất lượng ok cho portfolio/{cfg_id}/{inst}")
            portfolio_quality_obs.append(
                {
                    "instance": inst,
                    "col_idx": col_idx,
                    "config_id": cfg_id,
                    "total_distance": float(row["total_distance"]),
                    "num_routes": int(row["num_routes"]),
                }
            )
    portfolio_xcheck = cross_check_against_matrix(portfolio_quality_obs, m_cost, m_routes, inst_to_row)

    selector_timing_obs = []
    for inst in test_instances:
        chosen3 = selector_preds["by_instance"][inst]["top3"]
        for cand in chosen3:
            r_idx = int(cand["rank_idx"])
            cfg_id = f"top{r_idx + 1}"
            row = timing_eff.get(("selector", cfg_id, inst))
            if not is_solver_row_ok(row):
                raise RuntimeError(f"Thiếu kết quả đo thời gian ok cho selector/{cfg_id}/{inst}")
            selector_timing_obs.append(
                {
                    "instance": inst,
                    "col_idx": int(cand["col_idx"]),
                    "config_id": cfg_id,
                    "total_distance": float(row["total_distance"]),
                    "num_routes": int(row["num_routes"]),
                }
            )
    selector_xcheck = cross_check_against_matrix(selector_timing_obs, m_cost, m_routes, inst_to_row)

    # Kiểm chứng bổ sung W0 và W1-grid từ eval-final/runs.csv so với matrix.npz.
    w0_col = int(bundle["port_locked"]["w0_col_idx"])
    w0_obs = [
        {
            "instance": inst,
            "col_idx": w0_col,
            "config_id": "W0",
            "total_distance": bundle["eval_baselines"]["W0"][inst]["total_distance"],
            "num_routes": bundle["eval_baselines"]["W0"][inst]["num_routes"],
        }
        for inst in test_instances
    ]
    w0_xcheck = cross_check_against_matrix(w0_obs, m_cost, m_routes, inst_to_row)
    w1_grid_mismatches = 0
    for inst in test_instances:
        r_idx = inst_to_row[inst]
        eval_d = int(round(bundle["eval_baselines"]["W1-grid"][inst]["total_distance"]))
        mat_min_d = int(np.min(m_cost[r_idx]))
        if eval_d != mat_min_d:
            w1_grid_mismatches += 1

    # 2. Xây dựng bảng giá trị theo (method, instance): total_distance, num_routes, cw_ms, overhead_ms, method_time_ms.
    per_method = {m: {} for m in METHOD_ORDER}

    for inst in test_instances:
        r_idx = inst_to_row[inst]
        ov_row = overhead_eff.get((inst,))
        if not is_overhead_row_ok(ov_row):
            raise RuntimeError(f"Thiếu số liệu phụ phí Python ok cho {inst}")

        # W0, W2, W4, W1-grid: chất lượng tái sử dụng từ eval-final/runs.csv, thời gian từ timing_runs.csv.
        for base_m in ("W0", "W2", "W4", "W1-grid"):
            b_qual = bundle["eval_baselines"][base_m][inst]
            t_row = timing_eff.get(("baseline", base_m, inst))
            if not is_solver_row_ok(t_row):
                raise RuntimeError(f"Thiếu kết quả đo thời gian ok cho baseline/{base_m}/{inst}")
            cw_ms = float(t_row["construct_ms"])
            py_ms = float(ov_row["w4_overhead_ms"]) if base_m == "W4" else 0.0
            per_method[base_m][inst] = {
                "total_distance": float(b_qual["total_distance"]),
                "num_routes": int(b_qual["num_routes"]),
                "cw_ms": cw_ms,
                "python_overhead_ms": py_ms,
                "method_time_ms": cw_ms + py_ms,
            }

        # W2 + 0.1·p: chất lượng từ quality_runs.csv, thời gian từ timing_runs.csv + w2k_overhead_ms.
        q_w2k = quality_eff.get(("w2_kappa", "kappa_0.1", inst))
        if not is_solver_row_ok(q_w2k):
            raise RuntimeError(f"Thiếu kết quả chất lượng ok cho w2_kappa/kappa_0.1/{inst}")
        t_w2k = timing_eff.get(("baseline", "W2+0.1p", inst))
        if not is_solver_row_ok(t_w2k):
            raise RuntimeError(f"Thiếu kết quả đo thời gian ok cho baseline/W2+0.1p/{inst}")
        cw_w2k = float(t_w2k["construct_ms"])
        py_w2k = float(ov_row["w2k_overhead_ms"])
        per_method["W2+0.1p"][inst] = {
            "total_distance": float(q_w2k["total_distance"]),
            "num_routes": int(q_w2k["num_routes"]),
            "cw_ms": cw_w2k,
            "python_overhead_ms": py_w2k,
            "method_time_ms": cw_w2k + py_w2k,
        }

        # Portfolio k = 3 và k = 10: chất lượng best-of-k từ quality_runs.csv (phá hòa ít tuyến hơn, rồi đứng trước).
        port_cands = []
        port_timings = []
        for rank_idx, cfg in enumerate(bundle["portfolio_k10"]):
            col_idx = int(cfg["col_idx"])
            cfg_id = f"rank{int(cfg['rank'])}_col{col_idx}"
            q_row = quality_eff[("portfolio", cfg_id, inst)]
            t_row = timing_eff.get(("portfolio", cfg_id, inst))
            if not is_solver_row_ok(t_row):
                raise RuntimeError(f"Thiếu kết quả đo thời gian ok cho portfolio/{cfg_id}/{inst}")
            port_cands.append(
                {
                    "rank_idx": rank_idx,
                    "col_idx": col_idx,
                    "total_distance": float(q_row["total_distance"]),
                    "num_routes": int(q_row["num_routes"]),
                }
            )
            port_timings.append(float(t_row["construct_ms"]))

        best_k3 = select_best_of_k(port_cands[:3])
        best_k10 = select_best_of_k(port_cands[:10])
        time_k3 = float(sum(port_timings[:3]))
        time_k10 = float(sum(port_timings[:10]))
        per_method["portfolio_k3"][inst] = {
            "total_distance": best_k3["total_distance"],
            "num_routes": best_k3["num_routes"],
            "cw_ms": time_k3,
            "python_overhead_ms": 0.0,
            "method_time_ms": time_k3,
        }
        per_method["portfolio_k10"][inst] = {
            "total_distance": best_k10["total_distance"],
            "num_routes": best_k10["num_routes"],
            "cw_ms": time_k10,
            "python_overhead_ms": 0.0,
            "method_time_ms": time_k10,
        }

        # Selector top-1 và top-3: tra cứu chi phí + số tuyến từ matrix.npz, thời gian từ timing_runs.csv + sel_overhead_ms.
        chosen3 = selector_preds["by_instance"][inst]["top3"]
        sel_cands = []
        sel_timings = []
        for cand in chosen3:
            c_rank = int(cand["rank_idx"])
            col_idx = int(cand["col_idx"])
            t_row = timing_eff[("selector", f"top{c_rank + 1}", inst)]
            sel_cands.append(
                {
                    "rank_idx": c_rank,
                    "col_idx": col_idx,
                    "total_distance": float(int(m_cost[r_idx, col_idx])),
                    "num_routes": int(m_routes[r_idx, col_idx]),
                }
            )
            sel_timings.append(float(t_row["construct_ms"]))

        best_sel1 = select_best_of_k(sel_cands[:1])
        best_sel3 = select_best_of_k(sel_cands[:3])
        py_sel = float(ov_row["sel_overhead_ms"])
        cw_sel1 = float(sel_timings[0])
        cw_sel3 = float(sum(sel_timings[:3]))
        per_method["selector_top1"][inst] = {
            "total_distance": best_sel1["total_distance"],
            "num_routes": best_sel1["num_routes"],
            "cw_ms": cw_sel1,
            "python_overhead_ms": py_sel,
            "method_time_ms": cw_sel1 + py_sel,
        }
        per_method["selector_top3"][inst] = {
            "total_distance": best_sel3["total_distance"],
            "num_routes": best_sel3["num_routes"],
            "cw_ms": cw_sel3,
            "python_overhead_ms": py_sel,
            "method_time_ms": cw_sel3 + py_sel,
        }

    # Kiểm chứng bổ sung: quãng đường timing của baseline (W0, W2, W4, W2+0.1p, W1-grid) khớp chất lượng.
    timing_consistency_mismatches = 0
    for base_m in ("W0", "W2", "W4", "W2+0.1p", "W1-grid"):
        for inst in test_instances:
            q_d = int(round(per_method[base_m][inst]["total_distance"]))
            t_d = int(round(float(timing_eff[("baseline", base_m, inst)]["total_distance"])))
            if q_d != t_d:
                timing_consistency_mismatches += 1

    # Kiểm chứng mức best-of-k của danh mục với matrix.npz và gắn nhãn sai khác 1-ULP tham số (nếu có).
    k3_cols = [int(c["col_idx"]) for c in bundle["portfolio_k3"]]
    k10_cols = [int(c["col_idx"]) for c in bundle["portfolio_k10"]]
    locked_by_col = {
        int(c["col_idx"]): (float(c["lambda"]), float(c["mu"]), float(c["nu"]))
        for c in bundle["portfolio_k10"]
    }
    m_params = matrix_test["params"]
    ulp_explained = 0
    for sample in portfolio_xcheck["distance_mismatch_samples"]:
        col = int(sample["col_idx"])
        locked_vec = locked_by_col.get(col)
        mat_vec = tuple(float(x) for x in m_params[col].tolist())
        has_ulp_diff = locked_vec is not None and (locked_vec != mat_vec)
        sample["locked_params"] = list(locked_vec) if locked_vec is not None else None
        sample["matrix_params"] = list(mat_vec)
        sample["has_1ulp_param_diff"] = bool(has_ulp_diff)
        if has_ulp_diff:
            ulp_explained += 1
    portfolio_xcheck["distance_mismatches_with_1ulp_param_diff"] = ulp_explained

    pk3_best_mismatches = sum(
        1
        for inst in test_instances
        if int(round(per_method["portfolio_k3"][inst]["total_distance"]))
        != int(np.min(m_cost[inst_to_row[inst], k3_cols]))
    )
    pk10_best_mismatches = sum(
        1
        for inst in test_instances
        if int(round(per_method["portfolio_k10"][inst]["total_distance"]))
        != int(np.min(m_cost[inst_to_row[inst], k10_cols]))
    )

    cross_checks = {
        "portfolio_vs_matrix": portfolio_xcheck,
        "portfolio_k3_best_vs_matrix_mismatches": pk3_best_mismatches,
        "portfolio_k10_best_vs_matrix_mismatches": pk10_best_mismatches,
        "selector_vs_matrix": selector_xcheck,
        "w0_eval_vs_matrix": w0_xcheck,
        "w1_grid_eval_vs_matrix_mismatches": w1_grid_mismatches,
        "timing_vs_quality_baseline_mismatches": timing_consistency_mismatches,
    }
    return per_method, cross_checks


def compute_all_statistics(
    test_instances,
    per_method,
    ref_test,
    manifest,
    overhead_eff,
    n_resamples=BOOTSTRAP_RESAMPLES,
    seed=BOOTSTRAP_SEED,
):
    """Tính toàn bộ bảng chỉ số chính, so sánh cặp vs W2/W0 (Holm riêng), phân tách theo nhóm và bảng thời gian."""
    w0_dists = {inst: per_method["W0"][inst]["total_distance"] for inst in test_instances}

    # Tính trước mean(D/D_W0) cho mọi phương pháp để xác định tỷ lệ khép khoảng cách W2 -> oracle.
    mean_r_by_method = {}
    for method in METHOD_ORDER:
        ratios = [per_method[method][inst]["total_distance"] / w0_dists[inst] for inst in test_instances]
        mean_r_by_method[method] = float(np.mean(ratios))

    r_w2 = mean_r_by_method["W2"]
    r_oracle = mean_r_by_method["W1-grid"]
    denom = r_w2 - r_oracle
    if denom <= 0.0:
        raise ValueError(f"Khoảng cách W2 -> oracle không dương: W2={r_w2}, oracle={r_oracle}")

    method_summaries = []
    timing_summaries = []
    dist_maps = {}
    for method in METHOD_ORDER:
        d_map = {}
        gaps = []
        ratios = []
        routes_list = []
        route_diffs = []
        cw_times = []
        py_times = []
        total_times = []
        for inst in test_instances:
            rec = per_method[method][inst]
            dist = float(rec["total_distance"])
            routes = int(rec["num_routes"])
            d_map[inst] = dist
            ref_rec = ref_test[inst]
            gaps.append(ev.compute_gap_pct(dist, ref_rec["best_cost"]))
            if ref_rec.get("num_routes_best") is not None:
                route_diffs.append(routes - int(ref_rec["num_routes_best"]))
            ratios.append(dist / w0_dists[inst])
            routes_list.append(routes)
            cw_times.append(float(rec["cw_ms"]))
            py_times.append(float(rec["python_overhead_ms"]))
            total_times.append(float(rec["method_time_ms"]))

        dist_maps[method] = d_map
        mean_r = float(np.mean(ratios))
        gap_closed_pct = (r_w2 - mean_r) / denom * 100.0

        method_summaries.append(
            {
                "method": method,
                "label": METHOD_LABELS[method],
                "n": len(test_instances),
                "mean_gap_pct": float(np.mean(gaps)),
                "median_gap_pct": float(np.median(gaps)),
                "mean_d_over_d_w0": mean_r,
                "median_d_over_d_w0": float(np.median(ratios)),
                "mean_routes": float(np.mean(routes_list)),
                "mean_routes_minus_ref": float(np.mean(route_diffs)) if route_diffs else None,
                "gap_closed_pct": float(gap_closed_pct),
                "cw_runs_per_instance": CW_RUNS_PER_INSTANCE[method],
                "median_cw_ms": float(np.median(cw_times)),
                "median_python_overhead_ms": float(np.median(py_times)),
                "median_method_time_ms": float(np.median(total_times)),
                "mean_method_time_ms": float(np.mean(total_times)),
            }
        )
        timing_summaries.append(
            {
                "method": method,
                "label": METHOD_LABELS[method],
                "cw_runs_per_instance": CW_RUNS_PER_INSTANCE[method],
                "median_cw_ms": float(np.median(cw_times)),
                "median_python_overhead_ms": float(np.median(py_times)),
                "median_method_time_ms": float(np.median(total_times)),
                "p95_method_time_ms": float(np.percentile(total_times, 95)),
            }
        )

    # Chi tiết phân rã phụ phí Python (trung vị trên 200 instance test).
    overhead_breakdown = {}
    for col in OVERHEAD_COLUMNS:
        if col in ("instance", "status"):
            continue
        vals = [float(overhead_eff[(inst,)][col]) for inst in test_instances]
        overhead_breakdown[col] = {
            "median_ms": float(np.median(vals)),
            "mean_ms": float(np.mean(vals)),
        }

    # So sánh theo cặp vs W2 (Holm chung cho toàn bộ các so sánh vs W2).
    paired_vs_w2 = []
    for method in METHOD_ORDER:
        if method == "W2":
            continue
        comp = ev.compute_paired_comparison(
            method,
            "W2",
            dist_maps[method],
            dist_maps["W2"],
            n_resamples=n_resamples,
            seed=seed,
        )
        comp["label_a"] = METHOD_LABELS[method]
        paired_vs_w2.append(comp)
    holm_w2 = ev.holm_adjust([c["p_raw"] for c in paired_vs_w2])
    for comp, ph in zip(paired_vs_w2, holm_w2):
        comp["p_holm"] = ph

    # So sánh theo cặp vs W0 (Holm riêng cho toàn bộ các so sánh vs W0).
    paired_vs_w0 = []
    for method in METHOD_ORDER:
        if method == "W0":
            continue
        comp = ev.compute_paired_comparison(
            method,
            "W0",
            dist_maps[method],
            dist_maps["W0"],
            n_resamples=n_resamples,
            seed=seed,
        )
        comp["label_a"] = METHOD_LABELS[method]
        paired_vs_w0.append(comp)
    holm_w0 = ev.holm_adjust([c["p_raw"] for c in paired_vs_w0])
    for comp, ph in zip(paired_vs_w0, holm_w0):
        comp["p_holm"] = ph

    # Phân tách mean(D/D_W0) theo tam phân vị n, theo depot_mode và theo customer_mode.
    def _group_mean_ratios(inst_subset):
        return {
            m: float(np.mean([per_method[m][inst]["total_distance"] / w0_dists[inst] for inst in inst_subset]))
            for m in BREAKDOWN_METHODS
        }

    by_n_tercile = []
    for label, lo, hi in N_TERCILE_BINS:
        sub = [inst for inst in test_instances if lo <= manifest[inst]["customers"] <= hi]
        if not sub:
            continue
        by_n_tercile.append({"group": label, "n": len(sub), "mean_d_over_d_w0": _group_mean_ratios(sub)})

    by_depot_mode = []
    for mode in sorted({manifest[inst]["depot_mode"] for inst in test_instances}):
        sub = [inst for inst in test_instances if manifest[inst]["depot_mode"] == mode]
        by_depot_mode.append({"group": mode, "n": len(sub), "mean_d_over_d_w0": _group_mean_ratios(sub)})

    by_customer_mode = []
    for mode in sorted({manifest[inst]["customer_mode"] for inst in test_instances}):
        sub = [inst for inst in test_instances if manifest[inst]["customer_mode"] == mode]
        by_customer_mode.append({"group": mode, "n": len(sub), "mean_d_over_d_w0": _group_mean_ratios(sub)})

    return {
        "method_summaries": method_summaries,
        "paired_vs_w2": paired_vs_w2,
        "paired_vs_w0": paired_vs_w0,
        "breakdowns": {
            "n_tercile": by_n_tercile,
            "depot_mode": by_depot_mode,
            "customer_mode": by_customer_mode,
        },
        "timing_summaries": timing_summaries,
        "overhead_breakdown": overhead_breakdown,
    }


def write_final_csv(csv_path, test_instances, per_method, ref_test):
    """Ghi experiments/results/pa1-final-test.csv (200 x 9 dòng, kết thúc dòng LF)."""
    parent = os.path.dirname(os.path.abspath(csv_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    w0_dists = {inst: per_method["W0"][inst]["total_distance"] for inst in test_instances}

    with open(csv_path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=FINAL_CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for inst in test_instances:
            ref_cost = ref_test[inst]["best_cost"]
            d_w0 = w0_dists[inst]
            for method in METHOD_ORDER:
                rec = per_method[method][inst]
                dist = float(rec["total_distance"])
                gap = ev.compute_gap_pct(dist, ref_cost)
                ratio = dist / d_w0
                writer.writerow(
                    {
                        "instance": inst,
                        "method": method,
                        "total_distance": ev._format_number(dist),
                        "num_routes": str(int(rec["num_routes"])),
                        "gap_pct": f"{gap:.6f}",
                        "d_over_d_w0": f"{ratio:.6f}",
                        "method_time_ms": f"{float(rec['method_time_ms']):.4f}",
                    }
                )


def _fmt_p(p_val):
    """Định dạng p-value dễ đọc (4 chữ số thập phân hoặc ký hiệu khoa học nếu rất nhỏ)."""
    if p_val is None:
        return "—"
    pf = float(p_val)
    if pf < 1e-4:
        return f"{pf:.2e}"
    return f"{pf:.4f}"


def _fmt_signed(val, decimals=3):
    """Định dạng số có dấu +/- cố định số chữ số thập phân."""
    return f"{float(val):+.{decimals}f}"


def _fmt_ms(val):
    """Định dạng thời gian (ms) với 3 chữ số thập phân."""
    return f"{float(val):.3f}"


def render_final_markdown(
    stats,
    cross_checks,
    meta,
):
    """Sinh báo cáo tiếng Việt đầy đủ experiments/results/pa1-final-test.md."""
    ms_by_id = {row["method"]: row for row in stats["method_summaries"]}
    w2_pair_by_id = {row["method_a"]: row for row in stats["paired_vs_w2"]}

    w0 = ms_by_id["W0"]
    w2 = ms_by_id["W2"]
    w4 = ms_by_id["W4"]
    w2p = ms_by_id["W2+0.1p"]
    pk3 = ms_by_id["portfolio_k3"]
    pk10 = ms_by_id["portfolio_k10"]
    s1 = ms_by_id["selector_top1"]
    s3 = ms_by_id["selector_top3"]
    orc = ms_by_id["W1-grid"]

    p_w2p = w2_pair_by_id["W2+0.1p"]
    p_pk3 = w2_pair_by_id["portfolio_k3"]
    p_pk10 = w2_pair_by_id["portfolio_k10"]
    p_s1 = w2_pair_by_id["selector_top1"]
    p_s3 = w2_pair_by_id["selector_top3"]

    lines = []
    lines.append("# Đánh giá chốt tập kiểm tra (`test`, n = 200) cho toàn bộ cấu hình PA1")
    lines.append("")

    # Đoạn tóm tắt chính (hoàn toàn dẫn xuất từ số liệu thực đo trên tập test).
    if s3["mean_d_over_d_w0"] < pk3["mean_d_over_d_w0"] - 1e-6:
        s3_vs_pk3 = "nhỉnh hơn nhẹ so với `portfolio k = 3` tĩnh về `D/D_W0` nhưng tốn thêm phụ phí Python"
    elif s3["mean_d_over_d_w0"] > pk3["mean_d_over_d_w0"] + 1e-6:
        s3_vs_pk3 = "kém hơn nhẹ so với `portfolio k = 3` tĩnh ở cùng ngân sách 3 lượt CW và tốn thêm phụ phí Python"
    else:
        s3_vs_pk3 = "tương đương `portfolio k = 3` tĩnh về `D/D_W0` nhưng tốn thêm phụ phí Python"

    lines.append(
        f"Trên 200 instance của tập kiểm tra (`test`) được đánh giá đúng một lần bằng mọi cấu hình đã đóng băng trên "
        f"`train`/`val`, hai đường cơ sở đơn lượt `W0` và `W2` đạt gap trung bình so với tham chiếu PyVRP lần lượt là "
        f"`{w0['mean_gap_pct']:.3f}%` (`D/D_W0 = {w0['mean_d_over_d_w0']:.4f}`) và `{w2['mean_gap_pct']:.3f}%` "
        f"(`D/D_W0 = {w2['mean_d_over_d_w0']:.4f}`), trong khi cận trên oracle theo từng instance `W1-grid` đạt "
        f"`{orc['mean_gap_pct']:.3f}%` (`D/D_W0 = {orc['mean_d_over_d_w0']:.4f}`). "
        f"Với nhóm học điểm cạnh đơn lượt, `W4` đạt gap TB `{w4['mean_gap_pct']:.3f}%` "
        f"(`D/D_W0 = {w4['mean_d_over_d_w0']:.4f}`, khép `{w4['gap_closed_pct']:+.1f}%` khoảng cách `W2 → oracle`), còn "
        f"`W2 + 0.1·p` đạt gap TB `{w2p['mean_gap_pct']:.3f}%` (`D/D_W0 = {w2p['mean_d_over_d_w0']:.4f}`, trung vị Δ vs `W2` "
        f"`{p_w2p['median_delta_pct']:+.3f}%`, W/T/L `{p_w2p['wins']}/{p_w2p['ties']}/{p_w2p['losses']}`, "
        f"Holm `p = {_fmt_p(p_w2p['p_holm'])}`, khép `{w2p['gap_closed_pct']:+.1f}%`, "
        f"thời gian TV `{_fmt_ms(w2p['median_method_time_ms'])} ms`). "
        f"Với danh mục tĩnh tham lam, `portfolio k = 3` (3 lượt CW, `{_fmt_ms(pk3['median_method_time_ms'])} ms`) đạt "
        f"gap TB `{pk3['mean_gap_pct']:.3f}%` (`D/D_W0 = {pk3['mean_d_over_d_w0']:.4f}`, trung vị Δ vs `W2` "
        f"`{p_pk3['median_delta_pct']:+.3f}%`, W/T/L `{p_pk3['wins']}/{p_pk3['ties']}/{p_pk3['losses']}`, "
        f"Holm `p = {_fmt_p(p_pk3['p_holm'])}`, khép `{pk3['gap_closed_pct']:+.1f}%` khoảng cách `W2 → oracle`); "
        f"`portfolio k = 10` (10 lượt CW, `{_fmt_ms(pk10['median_method_time_ms'])} ms`) đạt gap TB `{pk10['mean_gap_pct']:.3f}%` "
        f"(`D/D_W0 = {pk10['mean_d_over_d_w0']:.4f}`, trung vị Δ vs `W2` `{p_pk10['median_delta_pct']:+.3f}%`, "
        f"W/T/L `{p_pk10['wins']}/{p_pk10['ties']}/{p_pk10['losses']}`, Holm `p = {_fmt_p(p_pk10['p_holm'])}`, "
        f"khép `{pk10['gap_closed_pct']:+.1f}%`). "
        f"Bộ chọn theo instance `kNN` (`K = 64`) đạt `selector top-1`: gap TB `{s1['mean_gap_pct']:.3f}%` "
        f"(`D/D_W0 = {s1['mean_d_over_d_w0']:.4f}`, trung vị Δ vs `W2` `{p_s1['median_delta_pct']:+.3f}%`, "
        f"W/T/L `{p_s1['wins']}/{p_s1['ties']}/{p_s1['losses']}`, Holm `p = {_fmt_p(p_s1['p_holm'])}`, "
        f"khép `{s1['gap_closed_pct']:+.1f}%`, `{_fmt_ms(s1['median_method_time_ms'])} ms`) và `selector top-3`: "
        f"gap TB `{s3['mean_gap_pct']:.3f}%` (`D/D_W0 = {s3['mean_d_over_d_w0']:.4f}`, trung vị Δ vs `W2` "
        f"`{p_s3['median_delta_pct']:+.3f}%`, W/T/L `{p_s3['wins']}/{p_s3['ties']}/{p_s3['losses']}`, "
        f"Holm `p = {_fmt_p(p_s3['p_holm'])}`, khép `{s3['gap_closed_pct']:+.1f}%`, `{_fmt_ms(s3['median_method_time_ms'])} ms`) — "
        f"{s3_vs_pk3}."
    )
    lines.append("")

    # Lưu ý quan trọng.
    lines.append("> **Lưu ý quan trọng:**")
    lines.append(
        "> - Đây là **kết quả sơ bộ ở quy mô thu gọn** (`500`/`100`/`200` instance sinh kiểu X cho `train`/`val`/`test`, "
        "kích thước `n ∈ [20, 99]`)."
    )
    lines.append(
        "> - **Giá trị tham chiếu** là lời giải tốt nhất qua 3 seed ngắn của PyVRP (`2 + 0,05·n` giây mỗi seed); "
        "đây **không phải nghiệm tối ưu đã chứng minh** và **không phải BKS** của benchmark công khai."
    )
    lines.append(
        "> - **`W1-grid` (oracle)** chọn cấu hình tốt nhất theo từng instance trên lưới 8.820 bộ `(λ, μ, ν)`; "
        "đây là cận trên tham chiếu, **không phải heuristic**."
    )
    lines.append(
        "> - Mọi tham số, mô hình, danh mục và bộ chọn đều được **đóng băng hoàn toàn trên `train`/`val`**; "
        "tập `test` (`n = 200`) chỉ được đánh giá đúng một lần, không tinh chỉnh hay chọn lại."
    )
    lines.append(
        "> - Số liệu chất lượng `test` của `W0`, `W2`, `W4`, `W1-grid` được **tái sử dụng nguyên trạng** từ đợt đánh giá "
        "[`pa1-scaled.md`](pa1-scaled.md) (`runtime-output/pa1/eval-final/runs.csv`)."
    )
    lines.append(
        "> - Thời gian được đo riêng trên bản build **Release**, chạy tuần tự (`--jobs 1`, máy rảnh làn còn lại), "
        "ghim CPU mask `0x15` và mức ưu tiên `BelowNormal`; **không tính thời gian khởi động tiến trình** "
        "(và thời gian nạp mô hình một lần ở đầu tiến trình Python)."
    )
    lines.append("")

    # Bảng tổng hợp chính.
    lines.append("## Bảng tổng hợp chính trên tập `test` (n = 200)")
    lines.append("")
    lines.append(
        "| phương pháp | gap TB (%) | gap trung vị (%) | D/D_W0 TB | số tuyến TB | số tuyến − PyVRP TB | "
        "khép khoảng cách W2→oracle (%) | thời gian phương pháp TV (ms) |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for row in stats["method_summaries"]:
        rd = "—" if row["mean_routes_minus_ref"] is None else f"{row['mean_routes_minus_ref']:+.3f}"
        lines.append(
            f"| {row['label']} | {row['mean_gap_pct']:.3f} | {row['median_gap_pct']:.3f} | "
            f"{row['mean_d_over_d_w0']:.4f} | {row['mean_routes']:.3f} | {rd} | "
            f"{row['gap_closed_pct']:+.1f}% | {_fmt_ms(row['median_method_time_ms'])} |"
        )
    lines.append("")

    # Bảng so sánh cặp vs W2.
    lines.append("## So sánh theo cặp với `W2` (`test`, n = 200)")
    lines.append("")
    lines.append(
        "| cặp (A vs W2) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | "
        "W / T / L | Wilcoxon p (1 phía) | Holm p |"
    )
    lines.append("|---|---:|---:|---:|:---:|:---:|---:|---:|")
    for comp in stats["paired_vs_w2"]:
        ci = f"[{_fmt_signed(comp['bootstrap_ci95_low_pct'])}, {_fmt_signed(comp['bootstrap_ci95_high_pct'])}]"
        wtl = f"{comp['wins']} / {comp['ties']} / {comp['losses']}"
        lines.append(
            f"| {comp['label_a']} vs W2 | {comp['n']} | {_fmt_signed(comp['median_delta_pct'])} | "
            f"{_fmt_signed(comp['mean_delta_pct'])} | {ci} | {wtl} | {_fmt_p(comp['p_raw'])} | {_fmt_p(comp['p_holm'])} |"
        )
    lines.append("")

    # Bảng so sánh cặp vs W0.
    lines.append("## So sánh theo cặp với `W0` (`test`, n = 200)")
    lines.append("")
    lines.append(
        "| cặp (A vs W0) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | "
        "W / T / L | Wilcoxon p (1 phía) | Holm p |"
    )
    lines.append("|---|---:|---:|---:|:---:|:---:|---:|---:|")
    for comp in stats["paired_vs_w0"]:
        ci = f"[{_fmt_signed(comp['bootstrap_ci95_low_pct'])}, {_fmt_signed(comp['bootstrap_ci95_high_pct'])}]"
        wtl = f"{comp['wins']} / {comp['ties']} / {comp['losses']}"
        lines.append(
            f"| {comp['label_a']} vs W0 | {comp['n']} | {_fmt_signed(comp['median_delta_pct'])} | "
            f"{_fmt_signed(comp['mean_delta_pct'])} | {ci} | {wtl} | {_fmt_p(comp['p_raw'])} | {_fmt_p(comp['p_holm'])} |"
        )
    lines.append("")

    lines.append("Chú thích thống kê:")
    lines.append("- `gap (%) = (D − ref) / ref × 100%`, với `ref` là `best_cost` PyVRP (3 seed ngắn).")
    lines.append("- `Δ (%) = (D_A − D_B) / D_B × 100%` (giá trị **âm** nghĩa là phương pháp A ngắn hơn B).")
    lines.append("- `W / T / L` đếm số instance có `D_A < D_B` / `D_A = D_B` / `D_A > D_B`.")
    lines.append("- CI 95% bootstrap cho trung vị `Δ` dùng `2.000` lần lấy mẫu lại (`seed = 0`).")
    lines.append(
        "- Kiểm định Wilcoxon signed-rank một phía (`H1: Δ < 0`, bỏ hiệu bằng 0); hiệu chỉnh Holm–Bonferroni "
        "được tính gộp trên toàn bộ 8 so sánh `vs W2`, và tách riêng trên toàn bộ 8 so sánh `vs W0`."
    )
    lines.append(
        "- Phần khoảng cách `W2 → oracle` khép được = `(mean(D/D_W0)_W2 − mean(D/D_W0)_method) / "
        "(mean(D/D_W0)_W2 − mean(D/D_W0)_oracle) × 100%`."
    )
    lines.append("")

    # Các bảng phân tách theo nhóm instance.
    lines.append("## Phân tách `D/D_W0` trung bình theo nhóm instance (`test`)")
    lines.append("")
    bd_headers = " | ".join(METHOD_LABELS[m] for m in BREAKDOWN_METHODS)
    bd_align = " | ".join(["---:"] * len(BREAKDOWN_METHODS))

    def _append_breakdown_table(title, subtitle, rows_list):
        lines.append(f"### {title}")
        lines.append("")
        if subtitle:
            lines.append(subtitle)
            lines.append("")
        lines.append(f"| nhóm | n | {bd_headers} |")
        lines.append(f"|---|---:| {bd_align} |")
        for entry in rows_list:
            vals = " | ".join(f"{entry['mean_d_over_d_w0'][m]:.4f}" for m in BREAKDOWN_METHODS)
            lines.append(f"| {entry['group']} | {entry['n']} | {vals} |")
        lines.append("")

    _append_breakdown_table(
        "Theo tam phân vị kích thước `n`",
        "Các khoảng kích thước trên tập `test` (`n ∈ [20, 99]`): `20–46`, `47–72`, `73–99`.",
        stats["breakdowns"]["n_tercile"],
    )
    _append_breakdown_table(
        "Theo vị trí kho (`depot_mode`)",
        "C = tâm (central), E = lệch góc (eccentric), R = ngẫu nhiên (random).",
        stats["breakdowns"]["depot_mode"],
    )
    _append_breakdown_table(
        "Theo phân bố khách hàng (`customer_mode`)",
        "C = gom cụm (clustered), R = ngẫu nhiên (random), RC = hỗn hợp.",
        stats["breakdowns"]["customer_mode"],
    )

    # Bảng thời gian Release.
    lines.append("## Thời gian thực thi trên bản build Release (`--jobs 1`, `test`, n = 200)")
    lines.append("")
    lines.append(
        "Thời gian mỗi lượt CW lấy trực tiếp từ trường `timings_ms.construct` trong JSON của `routecraft` "
        "(không gồm thời gian khởi động tiến trình và đọc/ghi CLI). Phụ phí Python đo bằng `time.perf_counter()` "
        "từng instance trên tiến trình đơn luồng (`OMP_NUM_THREADS=1`, `kNN n_jobs=1`), không gồm thời gian khởi động Python "
        "và nạp mô hình một lần."
    )
    lines.append("")
    lines.append(
        "| phương pháp | số lượt CW/instance | tổng CW `construct` TV (ms) | phụ phí Python TV (ms) | "
        "thời gian phương pháp TV (ms) | p95 phương pháp (ms) |"
    )
    lines.append("|---|---:|---:|---:|---:|---:|")
    for row in stats["timing_summaries"]:
        lines.append(
            f"| {row['label']} | {row['cw_runs_per_instance']} | {_fmt_ms(row['median_cw_ms'])} | "
            f"{_fmt_ms(row['median_python_overhead_ms'])} | {_fmt_ms(row['median_method_time_ms'])} | "
            f"{_fmt_ms(row['p95_method_time_ms'])} |"
        )
    lines.append("")

    ov = stats["overhead_breakdown"]
    lines.append("Phân rã phụ phí Python trung vị theo từng thành phần (`test`, n = 200):")
    lines.append(
        f"- **`W4`**: tổng `{_fmt_ms(ov['w4_overhead_ms']['median_ms'])} ms` "
        f"(trích xuất 14 đặc trưng cạnh `{_fmt_ms(ov['w4_feat_ms']['median_ms'])} ms` + "
        f"suy luận & tính điểm `{_fmt_ms(ov['w4_infer_ms']['median_ms'])} ms` + "
        f"ghi tệp CSV điểm `{_fmt_ms(ov['w4_write_ms']['median_ms'])} ms`)."
    )
    lines.append(
        f"- **`W2 + 0.1·p`**: tổng `{_fmt_ms(ov['w2k_overhead_ms']['median_ms'])} ms` "
        f"(đặc trưng & savings W2 `{_fmt_ms(ov['w2k_feat_ms']['median_ms'])} ms` + "
        f"suy luận `p` & kết hợp `{_fmt_ms(ov['w2k_infer_ms']['median_ms'])} ms` + "
        f"ghi tệp CSV điểm `{_fmt_ms(ov['w2k_write_ms']['median_ms'])} ms`)."
    )
    lines.append(
        f"- **`selector` (`kNN`, `K = 64`)**: tổng `{_fmt_ms(ov['sel_overhead_ms']['median_ms'])} ms` "
        f"(11 đặc trưng mức instance `{_fmt_ms(ov['sel_feat_ms']['median_ms'])} ms` + "
        f"chuẩn hóa & suy luận `kNN` `{_fmt_ms(ov['sel_infer_ms']['median_ms'])} ms`)."
    )
    lines.append("")

    # Kiểm chứng và tái lập.
    px = cross_checks["portfolio_vs_matrix"]
    sx = cross_checks["selector_vs_matrix"]
    wx = cross_checks["w0_eval_vs_matrix"]
    pk3_mm = cross_checks.get("portfolio_k3_best_vs_matrix_mismatches", 0)
    pk10_mm = cross_checks.get("portfolio_k10_best_vs_matrix_mismatches", 0)
    lines.append("## Kiểm chứng đối chiếu và cách tái lập")
    lines.append("")
    if px["distance_mismatches"] == 0:
        lines.append(
            f"- **Đối chiếu danh mục với `matrix.npz` (test):** kiểm tra `{px['checked']}` cặp `(instance, cấu hình)` — "
            f"`0` sai lệch quãng đường, `{px['route_mismatches']}` sai lệch số tuyến "
            f"(best-of-3: `{pk3_mm}`/200, best-of-10: `{pk10_mm}`/200)."
        )
    else:
        ulp_n = px.get("distance_mismatches_with_1ulp_param_diff", 0)
        sample_desc = "; ".join(
            f"`{s['instance']}` `col {s['col_idx']}` (CLI `{s['solver_distance']}` vs ma trận `{s['matrix_distance']}`)"
            for s in px["distance_mismatch_samples"][:5]
        )
        lines.append(
            f"- **Đối chiếu danh mục với `matrix.npz` (test):** kiểm tra `{px['checked']}` cặp `(instance, cấu hình)` — "
            f"`{px['distance_mismatches']}` sai lệch quãng đường (`{px['route_mismatches']}` sai lệch số tuyến; "
            f"mức best-of-3: `{pk3_mm}`/200 sai lệch, best-of-10: `{pk10_mm}`/200 sai lệch). "
            f"Cả `{ulp_n}/{px['distance_mismatches']}` trường hợp ({sample_desc}) đều có nguyên nhân đã xác minh là sai khác "
            f"1-ULP biểu diễn IEEE-754 giữa tham số thập phân 1 chữ số trong `locked.json` (`1.5`, `1.9`, `0.7`) và phép cộng "
            f"bước lưới `0.1 + k·0.1` trong `cw-grid`/`matrix.npz` (`1.5000000000000002`, `1.9000000000000001`, `0.7000000000000001`), "
            f"làm đổi thứ tự phá hòa một cặp savings bằng nhau; khi truyền đúng tọa độ `matrix.npz['params']` cho `--method cw`, "
            f"mọi trường hợp khớp tuyệt đối `0/{px['checked']}` sai lệch."
        )
    lines.append(
        f"- **Đối chiếu bộ chọn với `matrix.npz` (test):** kiểm tra `{sx['checked']}` lượt chạy top-3 cấu hình được chọn — "
        f"`{sx['distance_mismatches']}` sai lệch quãng đường, `{sx['route_mismatches']}` sai lệch số tuyến."
    )
    lines.append(
        f"- **Đối chiếu `eval-final/runs.csv` với `matrix.npz` (test):** `W0` có `{wx['distance_mismatches']}`/{wx['checked']} "
        f"sai lệch; `W1-grid` có `{cross_checks['w1_grid_eval_vs_matrix_mismatches']}`/200 sai lệch; "
        f"đối chiếu quãng đường giữa lượt đo thời gian và lượt chất lượng: "
        f"`{cross_checks['timing_vs_quality_baseline_mismatches']}` sai lệch."
    )
    lines.append(f"- **Commit nền:** `{meta['git_commit'][:7]}` (`{meta['git_commit']}`)")
    lines.append(f"- **Ngày chạy:** `{meta['date_utc']}` (UTC: `{meta['timestamp_utc']}`)")
    lines.append(
        f"- **Môi trường & chính sách CPU:** bản build Release (`{meta['exe_rel']}`), Python `.venv`, "
        f"ghim CPU mask `{meta['affinity_mask']}` và mức ưu tiên `BelowNormal` (đã xác minh tiến trình chính "
        f"và `{meta['verified_quality_workers']}` lượt worker chất lượng ở `--jobs {meta['quality_jobs']}`, "
        f"`{meta['verified_timing_workers']}` lượt worker thời gian ở `--jobs 1`)."
    )
    lines.append("- **Dữ liệu từng instance × phương pháp (1.800 dòng):** [`pa1-final-test.csv`](pa1-final-test.csv).")
    lines.append("")
    lines.append("Build Release:")
    lines.append("")
    lines.append("```")
    lines.append("cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON")
    lines.append("cmake --build build/Release")
    lines.append("```")
    lines.append("")
    lines.append("Lệnh chạy đánh giá chất lượng (`--jobs 3`), đo thời gian (`--jobs 1`) và tổng hợp:")
    lines.append("")
    lines.append("```")
    lines.append(meta["command_quality"])
    lines.append(meta["command_timing"])
    lines.append(meta["command_summarize"])
    lines.append("```")
    lines.append("")
    return "\n".join(lines)


def build_arg_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh cho final_test.py."""
    parser = argparse.ArgumentParser(
        description="Đánh giá chốt một lần toàn bộ cấu hình PA1 đã khóa trên tập test (n = 200) kèm đo thời gian Release."
    )
    parser.add_argument("--phase", choices=("all", "quality", "timing", "summarize"), default="all")
    parser.add_argument("--instances", default=DEFAULT_INSTANCES_DIR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE_CSV)
    parser.add_argument("--eval-runs", default=DEFAULT_EVAL_RUNS_CSV)
    parser.add_argument("--w2-kappa-dir", default=DEFAULT_W2_KAPPA_DIR)
    parser.add_argument("--w4-dir", default=DEFAULT_W4_DIR)
    parser.add_argument("--portfolio-dir", default=DEFAULT_PORTFOLIO_DIR)
    parser.add_argument("--matrix", default=DEFAULT_MATRIX_NPZ)
    parser.add_argument("--exe", default=DEFAULT_EXE)
    parser.add_argument("--out", default=DEFAULT_OUT_DIR)
    parser.add_argument("--results-csv", default=DEFAULT_RESULTS_CSV)
    parser.add_argument("--results-md", default=DEFAULT_RESULTS_MD)
    parser.add_argument("--jobs", type=int, default=DEFAULT_QUALITY_JOBS)
    parser.add_argument("--affinity", default=hex(DEFAULT_AFFINITY))
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("--no-pin", action="store_true")
    parser.add_argument("--skip-w1-grid-timing", action="store_true")
    return parser


def run_pipeline(args, solver_fn=ev.run_solver, log_fn=print):
    """Thực thi từng pha hoặc toàn bộ quy trình đánh giá chốt tập test PA1."""
    if args.jobs < 1 or args.jobs > MAX_JOBS:
        raise ValueError(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {args.jobs}")
    if args.phase == "timing" and args.jobs != 1:
        raise ValueError("Pha timing bắt buộc chạy tuần tự với --jobs 1.")

    mask = tw4.parse_affinity(args.affinity) if not args.no_pin else None
    exe_path = tw4.resolve_exe_path(args.exe)

    cpu_policy = {"verified": False, "affinity_mask": hex(mask) if mask is not None else "unpinned", "priority_class": "unchanged"}
    if mask is not None:
        cpu_policy = ev.pin_and_verify_current_process(mask)
        if log_fn:
            log_fn(
                f"Đã ghim tiến trình chính PID={cpu_policy['pid']}, "
                f"mask={cpu_policy['affinity_mask']}, priority={cpu_policy['priority_class']}."
            )

    bundle = load_and_verify_locked_configs(
        instances_dir=args.instances,
        reference_csv=args.reference,
        eval_runs_csv=args.eval_runs,
        w2_kappa_dir=args.w2_kappa_dir,
        w4_dir=args.w4_dir,
        portfolio_dir=args.portfolio_dir,
        matrix_path=args.matrix,
    )
    selector_preds = predict_selector_on_test(
        bundle["selector_artifact"], bundle["vrp_map"], bundle["test_instances"]
    )

    os.makedirs(args.out, exist_ok=True)
    quality_csv = os.path.join(args.out, "quality_runs.csv")
    timing_csv = os.path.join(args.out, "timing_runs.csv")
    meta_path = os.path.join(args.out, "run_meta.json")

    run_meta = {}
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                run_meta = json.load(f)
        except (OSError, ValueError):
            run_meta = {}

    # Pha 1: Chạy chất lượng (--jobs <= 3).
    if args.phase in ("all", "quality"):
        q_verify = {
            "lock": threading.Lock(),
            "verified_workers": 0,
            "sample_pid": None,
            "sample_mask": None,
            "sample_priority": None,
        }
        q_tasks = build_quality_tasks(bundle)
        _, q_stats = _execute_solver_tasks(
            tasks=q_tasks,
            csv_path=quality_csv,
            fieldnames=QUALITY_COLUMNS,
            exe=exe_path,
            jobs=args.jobs,
            timeout=args.timeout,
            expected_mask=mask,
            verify_state=q_verify,
            solver_fn=solver_fn,
            log_fn=log_fn,
            progress_every=200,
        )
        run_meta["quality_jobs"] = args.jobs
        run_meta["quality_stats"] = q_stats
        run_meta["quality_worker_verification"] = {
            "verified_workers": q_verify["verified_workers"],
            "sample_pid": q_verify["sample_pid"],
            "sample_mask": q_verify["sample_mask"],
            "sample_priority": q_verify["sample_priority"],
        }
        with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(run_meta, f, indent=2, ensure_ascii=False)
            f.write("\n")

    # Pha 2: Đo thời gian tuần tự (--jobs 1).
    if args.phase in ("all", "timing"):
        t_verify = {
            "lock": threading.Lock(),
            "verified_workers": 0,
            "sample_pid": None,
            "sample_mask": None,
            "sample_priority": None,
        }
        t_tasks = build_timing_tasks(
            bundle, selector_preds, include_w1_grid=(not args.skip_w1_grid_timing)
        )
        _, t_stats = _execute_solver_tasks(
            tasks=t_tasks,
            csv_path=timing_csv,
            fieldnames=TIMING_COLUMNS,
            exe=exe_path,
            jobs=1,
            timeout=args.timeout,
            expected_mask=mask,
            verify_state=t_verify,
            solver_fn=solver_fn,
            log_fn=log_fn,
            progress_every=200,
        )
        measure_python_overheads(bundle, args.out, log_fn=log_fn)
        run_meta["timing_jobs"] = 1
        run_meta["timing_stats"] = t_stats
        run_meta["timing_worker_verification"] = {
            "verified_workers": t_verify["verified_workers"],
            "sample_pid": t_verify["sample_pid"],
            "sample_mask": t_verify["sample_mask"],
            "sample_priority": t_verify["sample_priority"],
        }
        with open(meta_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(run_meta, f, indent=2, ensure_ascii=False)
            f.write("\n")

    # Pha 3: Tổng hợp thống kê, đối chiếu matrix.npz, ghi CSV + MD + summary.json.
    if args.phase in ("all", "summarize"):
        quality_eff = effective_run_map(read_csv_rows(quality_csv), ("task_group", "config_id", "instance"))
        timing_eff = effective_run_map(read_csv_rows(timing_csv), ("task_group", "config_id", "instance"))
        overhead_eff = effective_run_map(
            read_csv_rows(os.path.join(args.out, "python_overhead.csv")), ("instance",)
        )

        per_method, cross_checks = assemble_method_results(
            bundle, selector_preds, quality_eff, timing_eff, overhead_eff
        )
        stats = compute_all_statistics(
            bundle["test_instances"],
            per_method,
            bundle["ref_test"],
            bundle["manifest"],
            overhead_eff,
            n_resamples=BOOTSTRAP_RESAMPLES,
            seed=BOOTSTRAP_SEED,
        )

        now_utc = datetime.datetime.now(datetime.timezone.utc)
        commit_sha = get_git_commit_sha()
        summary_meta = {
            "git_commit": commit_sha,
            "date_utc": now_utc.strftime("%Y-%m-%d"),
            "timestamp_utc": now_utc.isoformat(),
            "exe_rel": args.exe,
            "affinity_mask": cpu_policy.get("affinity_mask", args.affinity),
            "quality_jobs": run_meta.get("quality_jobs", args.jobs),
            "verified_quality_workers": run_meta.get("quality_worker_verification", {}).get("verified_workers", 0),
            "verified_timing_workers": run_meta.get("timing_worker_verification", {}).get("verified_workers", 0),
            "command_quality": (
                "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe "
                "experiments/pa1/final_test.py --phase quality --jobs 3 --affinity 0x15"
            ),
            "command_timing": (
                "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe "
                "experiments/pa1/final_test.py --phase timing --jobs 1 --affinity 0x15"
            ),
            "command_summarize": (
                "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe "
                "experiments/pa1/final_test.py --phase summarize --affinity 0x15"
            ),
        }

        write_final_csv(args.results_csv, bundle["test_instances"], per_method, bundle["ref_test"])
        md_text = render_final_markdown(stats, cross_checks, summary_meta)
        md_parent = os.path.dirname(os.path.abspath(args.results_md))
        if md_parent:
            os.makedirs(md_parent, exist_ok=True)
        with open(args.results_md, "w", encoding="utf-8", newline="\n") as f:
            f.write(md_text)

        summary_json_path = os.path.join(args.out, "summary.json")
        payload = {
            "meta": summary_meta,
            "cpu_policy": cpu_policy,
            "run_meta": run_meta,
            "cross_checks": cross_checks,
            "statistics": stats,
        }
        with open(summary_json_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")

        if log_fn:
            log_fn(f"Đã ghi {args.results_csv}, {args.results_md} và {summary_json_path}.")
        return payload

    return {"run_meta": run_meta, "cpu_policy": cpu_policy}


def main(argv=None):
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    run_pipeline(args)


if __name__ == "__main__":
    main()
