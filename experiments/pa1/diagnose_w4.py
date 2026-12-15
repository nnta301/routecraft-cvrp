#!/usr/bin/env python3
"""Chẩn đoán nguyên nhân điểm cạnh AUC cao (W4) cho thứ tự ghép Clarke-Wright kém trên tập val."""

import os

# Giới hạn số luồng OpenMP cho numpy/scikit-learn phù hợp giới hạn tối đa 3 CPU logic của lane 1.
os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")
os.environ.setdefault("MKL_NUM_THREADS", "3")

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from dataclasses import dataclass
import datetime
import hashlib
import json
import math
import pickle
import sys
import threading
import time

import numpy as np
from sklearn.metrics import roc_auc_score

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import features as feat  # noqa: E402
import train_w4 as tw4  # noqa: E402

DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_LABELS_DIR = "runtime-output/pa1/labels"
DEFAULT_W4_DIR = "runtime-output/pa1/w4"
DEFAULT_EVAL_RUNS = "runtime-output/pa1/eval-final/runs.csv"
DEFAULT_OUT_DIR = "runtime-output/pa1/diag"
DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_AFFINITY = 0x015
DEFAULT_JOBS = 3
MAX_JOBS = 3
DEFAULT_TIMEOUT = 60.0

TIE_BREAK_EPS = 1e-9
BEST_EDGE_OFFSET = 10.0
S0_UNIF_SCALE = 0.1
NN_K = 10
BEST_EDGES_EXCESS_THRESHOLD_PCT = 0.5

FREQ_SIGMAS = (0.0, 0.1, 0.2, 0.3)
FREQ_NOISE_SEEDS = (0, 1, 2)
S0_UNIF_SEEDS = tuple(range(10))
TWO_PHASE_TAUS = (0.5, 0.8, 0.9)

MIN_D0_INDEX = feat.FEATURE_NAMES.index("min_d0_over_dbar")
DIJ_OVER_DBAR_INDEX = feat.FEATURE_NAMES.index("dij_over_dbar")

RUNS_COLUMNS = [
    "variant",
    "seed",
    "instance",
    "total_distance",
    "num_routes",
    "num_merges",
    "sum_2d0",
    "sum_s0_merges",
    "identity_abs_error",
    "construct_ms",
    "status",
]

METRICS_COLUMNS = [
    "variant",
    "instance",
    "num_seeds",
    "d_w0",
    "d_pyvrp",
    "total_distance_mean",
    "d_over_d_w0",
    "d_over_d_pyvrp",
    "precision_at_nm",
    "num_routes",
    "num_merges",
    "sum_s0_merges",
    "auc_inst",
    "auc_10nn_inst",
    "max_identity_abs_error",
]

FIG1_COLUMNS = [
    "variant",
    "seed",
    "mean_precision_at_nm",
    "mean_d_over_d_w0",
]


@dataclass(frozen=True)
class VariantSpec:
    """Đặc tả một biến thể chẩn đoán thứ tự ghép Clarke-Wright."""

    name: str
    kind: str
    seeds: tuple
    param: object = None
    compute_auc: bool = False


def build_variant_specs():
    """Trả về danh sách biến thể chẩn đoán theo thứ tự chuẩn (best_edges chạy đầu tiên)."""
    return [
        VariantSpec("best_edges", "best_edges", (0,), param=None, compute_auc=False),
        VariantSpec("w0", "w0", (0,), param=None, compute_auc=True),
        VariantSpec("freq_sigma_0", "freq_noise", (0,), param=0.0, compute_auc=True),
        VariantSpec("freq_sigma_0.1", "freq_noise", FREQ_NOISE_SEEDS, param=0.1, compute_auc=True),
        VariantSpec("freq_sigma_0.2", "freq_noise", FREQ_NOISE_SEEDS, param=0.2, compute_auc=True),
        VariantSpec("freq_sigma_0.3", "freq_noise", FREQ_NOISE_SEEDS, param=0.3, compute_auc=True),
        VariantSpec("s0_unif", "s0_unif", S0_UNIF_SEEDS, param=S0_UNIF_SCALE, compute_auc=False),
        VariantSpec("neg_dist", "neg_dist", (0,), param=None, compute_auc=False),
        VariantSpec("p_only", "p_only", (0,), param=None, compute_auc=True),
        VariantSpec("w4_best", "w4_best", (0,), param=None, compute_auc=False),
        VariantSpec("two_phase_0.5", "two_phase", (0,), param=0.5, compute_auc=False),
        VariantSpec("two_phase_0.8", "two_phase", (0,), param=0.8, compute_auc=False),
        VariantSpec("two_phase_0.9", "two_phase", (0,), param=0.9, compute_auc=False),
    ]


def deterministic_rng(tag, seed, instance_name):
    """Tạo bộ sinh ngẫu nhiên tất định theo (tag, seed, instance_name) bằng SHA-256."""
    key = f"{tag}:{int(seed)}:{instance_name}".encode("utf-8")
    digest = hashlib.sha256(key).digest()
    seed_int = int.from_bytes(digest[:8], "little")
    return np.random.default_rng(seed_int)


def extract_route_customer_edges(routes):
    """Trích tập cạnh khách-khách không hướng (min(a, b), max(a, b)) từ danh sách tuyến.

    Hỗ trợ cả tuyến không có depot 0 (như best_routes trong JSON nhãn PyVRP) và tuyến có 0
    ở hai đầu (như đầu ra JSON của routecraft).
    """
    edges = []
    for route in routes:
        custs = [int(node) for node in route if int(node) != 0]
        for a, b in zip(custs[:-1], custs[1:]):
            edges.append((a, b) if a < b else (b, a))
    return edges


def compute_solution_accounting(routes, dist_matrix, reported_distance):
    """Tính số tuyến m, số phép ghép, tổng 2*d0i, tổng s0 của các phép ghép và sai số đồng nhất thức."""
    dm = np.asarray(dist_matrix, dtype=np.int64)
    n = int(dm.shape[0] - 1)
    sum_2d0 = int(2 * np.sum(dm[0, 1:]))

    non_empty_routes = []
    for route in routes:
        custs = [int(node) for node in route if int(node) != 0]
        if custs:
            non_empty_routes.append(custs)

    num_routes = len(non_empty_routes)
    edges = extract_route_customer_edges(non_empty_routes)
    num_merges = len(edges)
    if num_merges != n - num_routes:
        raise ValueError(
            f"Số phép ghép không khớp n - m: num_merges={num_merges}, n={n}, m={num_routes}"
        )

    sum_s0 = 0
    for a, b in edges:
        sum_s0 += int(dm[0, a] + dm[0, b] - dm[a, b])

    reconstructed_distance = sum_2d0 - sum_s0
    reported_int = int(round(float(reported_distance)))
    abs_err = abs(reported_int - reconstructed_distance)
    return {
        "num_routes": num_routes,
        "num_merges": num_merges,
        "sum_2d0": sum_2d0,
        "sum_s0_merges": sum_s0,
        "reconstructed_distance": reconstructed_distance,
        "identity_abs_error": abs_err,
    }


def compute_10nn_mask(dist_matrix, pairs, k=NN_K):
    """Trả về mặt nạ boolean các cặp (i, j) mà j thuộc k láng giềng gần nhất của i hoặc ngược lại."""
    pairs_arr = np.asarray(pairs, dtype=np.int64)
    if pairs_arr.shape[0] == 0:
        return np.empty((0,), dtype=bool)
    n = int(dist_matrix.shape[0] - 1)
    ranks = feat.compute_neighbor_ranks(dist_matrix)
    iu = pairs_arr[:, 0] - 1
    ju = pairs_arr[:, 1] - 1
    min_rank_1based = np.minimum(ranks[iu, ju], ranks[ju, iu]) * float(n)
    return min_rank_1based <= float(k) + 1e-9


def sort_candidate_indices(pairs, scores):
    """Sắp chỉ số cặp ứng viên đúng như C++ cw-scores: score giảm dần, hòa theo (i, j) tăng dần."""
    pairs_arr = np.asarray(pairs, dtype=np.int64)
    scores_arr = np.asarray(scores, dtype=np.float64)
    if scores_arr.shape[0] == 0:
        return np.empty((0,), dtype=np.int64)
    return np.lexsort((pairs_arr[:, 1], pairs_arr[:, 0], -scores_arr))


def compute_precision_at_k(pairs, scores, y_true, k):
    """Tính precision@k với thứ tự ưu tiên giống cw-scores (score giảm dần, hòa (i, j) tăng dần)."""
    k_int = int(k)
    if k_int <= 0:
        return float("nan")
    order = sort_candidate_indices(pairs, scores)
    top_idx = order[: min(k_int, len(order))]
    hits = int(np.sum(np.asarray(y_true, dtype=np.int8)[top_idx] == 1))
    return float(hits) / float(k_int)


def safe_roc_auc(y_true, scores):
    """Tính ROC-AUC, trả về NaN nếu tập nhãn chỉ có một lớp."""
    y_arr = np.asarray(y_true, dtype=np.int8)
    if y_arr.size == 0 or np.all(y_arr == 0) or np.all(y_arr == 1):
        return float("nan")
    return float(roc_auc_score(y_arr, np.asarray(scores, dtype=np.float64)))


def compute_variant_scores(
    spec,
    s0_over_dbar,
    dij_over_dbar,
    y_best,
    freq,
    p_clipped,
    instance_name,
    seed=0,
    w4_best_scores=None,
):
    """Tính vector điểm cho các cặp ứng viên của một instance theo biến thể spec."""
    s0_norm = np.asarray(s0_over_dbar, dtype=np.float64)
    tie = TIE_BREAK_EPS * s0_norm
    m = int(s0_norm.shape[0])
    if m == 0:
        return np.empty((0,), dtype=np.float64)

    kind = spec.kind
    if kind == "best_edges":
        y_arr = np.asarray(y_best, dtype=np.int8)
        return np.where(y_arr == 1, BEST_EDGE_OFFSET + s0_norm, s0_norm)

    if kind == "w0":
        return s0_norm.copy()

    if kind == "freq_noise":
        sigma = float(spec.param)
        freq_arr = np.asarray(freq, dtype=np.float64)
        if sigma == 0.0:
            return freq_arr + tie
        rng = deterministic_rng("freq_noise", seed, instance_name)
        noise = rng.standard_normal(m)
        return freq_arr + sigma * noise + tie

    if kind == "s0_unif":
        scale = float(spec.param)
        rng = deterministic_rng("s0_unif", seed, instance_name)
        u = rng.uniform(0.0, 1.0, size=m)
        return s0_norm + scale * u + tie

    if kind == "neg_dist":
        # -dij / dbar bảo toàn chính xác thứ tự -dij trên từng instance đồng thời giữ nguyên
        # phần phá hòa 1e-9 * s0/dbar qua định dạng %.12g của write_score_csv.
        dij_norm = np.asarray(dij_over_dbar, dtype=np.float64)
        return -dij_norm + tie

    if kind == "p_only":
        p_arr = np.asarray(p_clipped, dtype=np.float64)
        return p_arr + tie

    if kind == "w4_best":
        if w4_best_scores is None:
            raise ValueError("Biến thể w4_best yêu cầu cung cấp vector điểm từ tệp CSV có sẵn")
        return np.asarray(w4_best_scores, dtype=np.float64).copy()

    if kind == "two_phase":
        tau = float(spec.param)
        p_arr = np.asarray(p_clipped, dtype=np.float64)
        offset = max(10.0, float(np.max(s0_norm)) + 2.0)
        return np.where(p_arr >= tau, offset + p_arr + tie, s0_norm)

    raise ValueError(f"Loại biến thể không hợp lệ: {kind}")


def load_score_csv_for_pairs(csv_path, pairs):
    """Đọc tệp CSV điểm cặp cw-scores và trích đúng thứ tự theo mảng candidate pairs."""
    score_map = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader, None)
        if header != ["i", "j", "score"]:
            raise ValueError(f"Header CSV điểm không hợp lệ ở {csv_path}: {header}")
        for row in reader:
            if not row:
                continue
            score_map[(int(row[0]), int(row[1]))] = float(row[2])

    pairs_arr = np.asarray(pairs, dtype=np.int64)
    out = np.empty(pairs_arr.shape[0], dtype=np.float64)
    for idx, (i, j) in enumerate(pairs_arr):
        key = (int(i), int(j))
        if key not in score_map:
            raise KeyError(f"Thiếu cặp {key} trong tệp điểm {csv_path}")
        out[idx] = score_map[key]
    return out


def resolve_val_vrp_map(instances_dir):
    """Ánh xạ tên instance val -> đường dẫn tệp .vrp (chấp nhận cả thư mục cha hoặc thư mục val)."""
    val_subdir = os.path.join(instances_dir, "val")
    if os.path.isdir(val_subdir):
        return dict(feat.list_split_vrp_files(instances_dir, "val"))
    if os.path.isdir(instances_dir):
        vrps = sorted(f for f in os.listdir(instances_dir) if f.lower().endswith(".vrp"))
        if vrps:
            return {os.path.splitext(f)[0]: os.path.join(instances_dir, f) for f in vrps}
    raise FileNotFoundError(f"Không tìm thấy các tệp .vrp val trong {instances_dir}")


def resolve_label_path(labels_dir, instance_name):
    """Tìm đường dẫn JSON nhãn PyVRP cho một instance val."""
    nested = os.path.join(labels_dir, "val", f"{instance_name}.json")
    if os.path.isfile(nested):
        return nested
    direct = os.path.join(labels_dir, f"{instance_name}.json")
    if os.path.isfile(direct):
        return direct
    raise FileNotFoundError(f"Không tìm thấy tệp nhãn cho {instance_name} trong {labels_dir}")


def load_w0_distances_from_eval_runs(eval_runs_csv, instance_names):
    """Đọc khoảng cách D_W0 của tập val từ runs.csv đánh giá cuối (lấy dòng ok sau cùng)."""
    if not os.path.isfile(eval_runs_csv):
        raise FileNotFoundError(f"Không tìm thấy tệp eval-runs: {eval_runs_csv}")
    w0_map = {}
    with open(eval_runs_csv, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("split") == "val" and row.get("method") == "W0" and row.get("status") == "ok":
                w0_map[row["instance"]] = float(row["total_distance"])

    missing = [name for name in instance_names if name not in w0_map]
    if missing:
        raise ValueError(f"Thiếu D_W0 trong {eval_runs_csv} cho {len(missing)} instance, ví dụ: {missing[:3]}")
    return w0_map


def load_w4_model_and_type(w4_dir):
    """Nạp model.pkl và đọc model_type từ w4.json trong thư mục W4."""
    model_path = os.path.join(w4_dir, "model.pkl")
    w4_json_path = os.path.join(w4_dir, "w4.json")
    if not os.path.isfile(model_path):
        raise FileNotFoundError(f"Không tìm thấy model.pkl: {model_path}")
    with open(model_path, "rb") as f:
        model = pickle.load(f)

    model_type = None
    if os.path.isfile(w4_json_path):
        with open(w4_json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        model_type = meta.get("chosen", {}).get("model_type")
    if not model_type:
        model_type = "classifier" if hasattr(model, "predict_proba") else "regressor"
    return model, model_type


def read_diag_runs(csv_path):
    """Đọc toàn bộ các dòng đã ghi trong runs.csv của chẩn đoán."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_diag_runs(rows):
    """Dòng sau cùng của mỗi khóa (variant, int(seed), instance) là kết quả có hiệu lực."""
    eff = {}
    for row in rows:
        key = (row["variant"], int(row["seed"]), row["instance"])
        eff[key] = row
    return eff


def is_diag_run_ok(row):
    """Kiểm tra dòng chạy chẩn đoán có status=ok và đủ các cột kiểm toán số nguyên hợp lệ."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        merges = int(row["num_merges"])
        int(row["sum_2d0"])
        int(row["sum_s0_merges"])
        err = int(row["identity_abs_error"])
        return math.isfinite(dist) and dist > 0.0 and routes > 0 and merges >= 0 and err >= 0
    except (KeyError, TypeError, ValueError):
        return False


def append_diag_run_row(csv_path, row, lock):
    """Ghi nối và flush ngay một dòng vào runs.csv (an toàn đa luồng, kết thúc dòng LF)."""
    with lock:
        need_header = (not os.path.isfile(csv_path)) or (os.path.getsize(csv_path) == 0)
        parent = os.path.dirname(os.path.abspath(csv_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(csv_path, "a", encoding="utf-8", newline="\n") as f:
            writer = csv.DictWriter(f, fieldnames=RUNS_COLUMNS, lineterminator="\n")
            if need_header:
                writer.writeheader()
            writer.writerow(row)
            f.flush()


def evaluate_best_edges_check(inst_records, eff_runs):
    """Kiểm tra điều kiện dừng cho best_edges: đếm instance có D > best_cost và cạnh best có s0 <= 0."""
    gt_best_examples = []
    unexplained_examples = []
    excess_pcts = []
    total_s0_le0_edges = 0
    instances_with_s0_le0 = 0

    for rec in inst_records:
        name = rec["instance"]
        best_cost = float(rec["best_cost"])
        s0_le0 = int(rec["num_best_edges_s0_le0"])
        total_s0_le0_edges += s0_le0
        if s0_le0 > 0:
            instances_with_s0_le0 += 1

        row = eff_runs[("best_edges", 0, name)]
        dist = float(row["total_distance"])
        excess_pct = (dist - best_cost) / best_cost * 100.0
        excess_pcts.append(excess_pct)

        if dist > best_cost:
            item = {
                "instance": name,
                "best_edges_distance": int(round(dist)),
                "best_cost": int(round(best_cost)),
                "excess_pct": excess_pct,
                "num_best_edges_s0_le0": s0_le0,
            }
            gt_best_examples.append(item)
            if s0_le0 == 0:
                unexplained_examples.append(item)

    median_excess_pct = float(np.median(excess_pcts)) if excess_pcts else 0.0
    max_excess_pct = float(np.max(excess_pcts)) if excess_pcts else 0.0
    failed = (median_excess_pct > BEST_EDGES_EXCESS_THRESHOLD_PCT) or (len(unexplained_examples) > 0)
    return {
        "failed": failed,
        "num_instances": len(inst_records),
        "num_instances_gt_best": len(gt_best_examples),
        "num_unexplained_gt_best": len(unexplained_examples),
        "total_best_edges_s0_le0": total_s0_le0_edges,
        "instances_with_s0_le0": instances_with_s0_le0,
        "median_excess_pct": median_excess_pct,
        "max_excess_pct": max_excess_pct,
        "examples": (unexplained_examples or gt_best_examples)[:3],
    }


def compute_p_only_fp_depot_stats(inst_records, scores_by_inst):
    """Tính min(d0i, d0j)/dbar cho các dương tính giả trong top-(n - m) của p_only so với cạnh đúng (M2)."""
    fp_vals_all = []
    true_vals_all = []
    tp_vals_all = []
    fn_vals_all = []
    inst_fp_means = []
    inst_true_means = []

    for rec in inst_records:
        name = rec["instance"]
        pairs = rec["pairs"]
        y_best = rec["y_best"]
        min_d0_norm = rec["min_d0_over_dbar"]
        k = int(rec["num_best_edges"])
        scores = scores_by_inst[name]

        order = sort_candidate_indices(pairs, scores)
        top_mask = np.zeros(len(y_best), dtype=bool)
        top_mask[order[: min(k, len(order))]] = True

        fp_mask = top_mask & (y_best == 0)
        true_mask = y_best == 1
        tp_mask = top_mask & true_mask
        fn_mask = (~top_mask) & true_mask

        fp_vals = min_d0_norm[fp_mask]
        true_vals = min_d0_norm[true_mask]
        if fp_vals.size > 0:
            fp_vals_all.append(fp_vals)
            inst_fp_means.append(float(np.mean(fp_vals)))
        if true_vals.size > 0:
            true_vals_all.append(true_vals)
            inst_true_means.append(float(np.mean(true_vals)))
        if np.any(tp_mask):
            tp_vals_all.append(min_d0_norm[tp_mask])
        if np.any(fn_mask):
            fn_vals_all.append(min_d0_norm[fn_mask])

    fp_concat = np.concatenate(fp_vals_all) if fp_vals_all else np.empty((0,), dtype=np.float64)
    true_concat = np.concatenate(true_vals_all) if true_vals_all else np.empty((0,), dtype=np.float64)
    tp_concat = np.concatenate(tp_vals_all) if tp_vals_all else np.empty((0,), dtype=np.float64)
    fn_concat = np.concatenate(fn_vals_all) if fn_vals_all else np.empty((0,), dtype=np.float64)

    return {
        "fp_count": int(fp_concat.size),
        "true_edge_count": int(true_concat.size),
        "fp_pooled_mean_min_d0_over_dbar": float(np.mean(fp_concat)) if fp_concat.size else float("nan"),
        "true_pooled_mean_min_d0_over_dbar": float(np.mean(true_concat)) if true_concat.size else float("nan"),
        "tp_pooled_mean_min_d0_over_dbar": float(np.mean(tp_concat)) if tp_concat.size else float("nan"),
        "fn_pooled_mean_min_d0_over_dbar": float(np.mean(fn_concat)) if fn_concat.size else float("nan"),
        "fp_per_instance_mean": float(np.mean(inst_fp_means)) if inst_fp_means else float("nan"),
        "fp_per_instance_median": float(np.median(inst_fp_means)) if inst_fp_means else float("nan"),
        "true_per_instance_mean": float(np.mean(inst_true_means)) if inst_true_means else float("nan"),
        "true_per_instance_median": float(np.median(inst_true_means)) if inst_true_means else float("nan"),
    }


def _execute_variant_seed_runs(
    spec,
    seed,
    inst_records,
    scores_by_inst,
    w4_scores_val_dir,
    runs_csv,
    eff_runs,
    exe_path,
    out_dir,
    jobs,
    timeout,
    expected_mask,
    verify_state,
    solver_fn,
):
    """Chạy solver song song cho các instance chưa ok của một cặp (variant, seed) và flush ngay."""
    pending = [
        rec for rec in inst_records
        if not is_diag_run_ok(eff_runs.get((spec.name, int(seed), rec["instance"])))
    ]
    if not pending:
        return 0

    tmp_dir = os.path.join(out_dir, "scores_tmp", f"{spec.name}_s{int(seed)}")
    created_files = []
    tasks = []

    try:
        for rec in pending:
            inst_name = rec["instance"]
            vrp_path = rec["vrp_path"]
            if spec.kind == "w0":
                method_args = ["--method", "cw"]
            elif spec.kind == "w4_best":
                csv_path = os.path.join(w4_scores_val_dir, f"{inst_name}.csv")
                if not os.path.isfile(csv_path):
                    raise FileNotFoundError(f"Thiếu tệp điểm W4 có sẵn: {csv_path}")
                method_args = ["--method", "cw-scores", "--scores", csv_path]
            else:
                os.makedirs(tmp_dir, exist_ok=True)
                csv_path = os.path.join(tmp_dir, f"{inst_name}.csv")
                feat.write_score_csv(
                    csv_path,
                    num_customers=int(rec["num_customers"]),
                    candidate_pairs=rec["pairs"],
                    candidate_scores=scores_by_inst[inst_name],
                )
                created_files.append(csv_path)
                method_args = ["--method", "cw-scores", "--scores", csv_path]
            tasks.append((rec, method_args))

        csv_lock = threading.Lock()
        failures = []

        def _run_one(task):
            rec, method_args = task
            inst_name = rec["instance"]
            res = solver_fn(
                exe_path,
                rec["vrp_path"],
                method_args,
                timeout=timeout,
                expected_mask=expected_mask,
                verify_state=verify_state,
            )
            if res.get("status") == "ok":
                acc = compute_solution_accounting(
                    res["routes"], rec["dist_matrix"], res["total_distance"]
                )
                row = {
                    "variant": spec.name,
                    "seed": str(int(seed)),
                    "instance": inst_name,
                    "total_distance": f"{int(round(float(res['total_distance'])))}",
                    "num_routes": str(acc["num_routes"]),
                    "num_merges": str(acc["num_merges"]),
                    "sum_2d0": str(acc["sum_2d0"]),
                    "sum_s0_merges": str(acc["sum_s0_merges"]),
                    "identity_abs_error": str(acc["identity_abs_error"]),
                    "construct_ms": f"{float(res.get('construct_ms', 0.0)):.4f}",
                    "status": "ok",
                }
            else:
                row = {
                    "variant": spec.name,
                    "seed": str(int(seed)),
                    "instance": inst_name,
                    "total_distance": "",
                    "num_routes": "",
                    "num_merges": "",
                    "sum_2d0": "",
                    "sum_s0_merges": "",
                    "identity_abs_error": "",
                    "construct_ms": "",
                    "status": str(res.get("status", "error")),
                }
            append_diag_run_row(runs_csv, row, csv_lock)
            return inst_name, row, res

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futures = [pool.submit(_run_one, task) for task in tasks]
            for fut in as_completed(futures):
                inst_name, row, res = fut.result()
                eff_runs[(spec.name, int(seed), inst_name)] = row
                if not is_diag_run_ok(row):
                    failures.append((inst_name, res.get("status"), res.get("message", "")))

        if failures:
            first = failures[0]
            raise RuntimeError(
                f"Có {len(failures)} lượt giải lỗi ở {spec.name} (seed={seed}), "
                f"lỗi đầu tiên: {first[0]} [{first[1]}] {first[2]}"
            )
    finally:
        for path in created_files:
            if os.path.isfile(path):
                os.remove(path)
        try:
            if os.path.isdir(tmp_dir):
                os.rmdir(tmp_dir)
        except OSError:
            pass

    return len(pending)


def _fmt_float(val, digits=4):
    """Định dạng số thực cho bảng Markdown (hoặc '-' nếu NaN)."""
    if val is None or not math.isfinite(float(val)):
        return "-"
    return f"{float(val):.{digits}f}"


def write_summary_markdown(
    path,
    variant_summaries,
    auc_summaries,
    best_edges_check,
    fp_stats,
    max_identity_error,
    cpu_info,
):
    """Ghi tệp tóm tắt chẩn đoán dạng Markdown vào thư mục đầu ra."""
    lines = [
        "# Tóm tắt chẩn đoán W4 trên tập kiểm định (val)",
        "",
        f"- **Kiểm tra pipeline `best_edges`**: `D > best_cost` trên "
        f"{best_edges_check['num_instances_gt_best']}/{best_edges_check['num_instances']} instance "
        f"(chưa giải thích bởi `s0 <= 0`: {best_edges_check['num_unexplained_gt_best']}); "
        f"tổng cạnh lời giải tốt nhất có `s0 <= 0`: {best_edges_check['total_best_edges_s0_le0']}; "
        f"độ lệch trung vị: {best_edges_check['median_excess_pct']:+.4f}%.",
        f"- **Kiểm tra đồng nhất thức `D = Σ 2·d0i − Σ s0`**: sai số tuyệt đối lớn nhất = `{max_identity_error}`.",
        f"- **Ghim CPU**: tiến trình chính PID `{cpu_info['main_process'].get('pid')}` "
        f"(mask `{cpu_info['main_process'].get('affinity_mask')}`, "
        f"ưu tiên `{cpu_info['main_process'].get('priority_class')}`); "
        f"worker đã xác minh: `{cpu_info['verified_workers']}` "
        f"(mẫu PID `{cpu_info['sample_worker_pid']}`, mask `{cpu_info['sample_worker_mask']}`, "
        f"ưu tiên `{cpu_info['sample_worker_priority']}`).",
        "",
        "## Tổng hợp theo biến thể",
        "",
        "| biến thể | seeds | D/D_W0 TB | D/D_W0 TV | D/D_PyVRP TB | D/D_PyVRP TV | prec@(n-m) TB | prec@(n-m) TV | m TB | Σ s0 TB |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in variant_summaries:
        lines.append(
            f"| {row['variant']} | {row['num_seeds']} | "
            f"{_fmt_float(row['d_over_d_w0_mean'])} | {_fmt_float(row['d_over_d_w0_median'])} | "
            f"{_fmt_float(row['d_over_d_pyvrp_mean'])} | {_fmt_float(row['d_over_d_pyvrp_median'])} | "
            f"{_fmt_float(row['precision_at_nm_mean'])} | {_fmt_float(row['precision_at_nm_median'])} | "
            f"{_fmt_float(row['num_routes_mean'], 2)} | {_fmt_float(row['sum_s0_merges_mean'], 1)} |"
        )

    lines.extend([
        "",
        "## Bảng AUC (nhãn dương = cạnh khách-khách của lời giải tốt nhất PyVRP)",
        "",
        "| điểm xếp hạng | AUC gộp (pooled) | AUC theo instance (TB) | AUC theo instance (TV) | AUC 10-NN (gộp) | AUC 10-NN theo instance (TV) |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for row in auc_summaries:
        lines.append(
            f"| {row['variant']} | {_fmt_float(row['auc_pooled'])} | "
            f"{_fmt_float(row['auc_per_inst_mean'])} | {_fmt_float(row['auc_per_inst_median'])} | "
            f"{_fmt_float(row['auc_10nn_pooled'])} | {_fmt_float(row['auc_10nn_per_inst_median'])} |"
        )

    lines.extend([
        "",
        "## Thống kê khoảng cách tới depot của dương tính giả trong top-(n − m) của `p_only` (M2)",
        "",
        f"- Số dương tính giả trong top-(n − m): `{fp_stats['fp_count']}` "
        f"(trên tổng `{fp_stats['true_edge_count']}` cạnh đúng).",
        f"- Trung bình gộp `min(d0i, d0j) / dbar`: dương tính giả = "
        f"`{_fmt_float(fp_stats['fp_pooled_mean_min_d0_over_dbar'])}`, "
        f"cạnh đúng = `{_fmt_float(fp_stats['true_pooled_mean_min_d0_over_dbar'])}` "
        f"(TP trong top-(n − m) = `{_fmt_float(fp_stats['tp_pooled_mean_min_d0_over_dbar'])}`, "
        f"FN ngoài top-(n − m) = `{_fmt_float(fp_stats['fn_pooled_mean_min_d0_over_dbar'])}`).",
        f"- Trung bình / trung vị theo instance `min(d0i, d0j) / dbar`: dương tính giả = "
        f"`{_fmt_float(fp_stats['fp_per_instance_mean'])}` / `{_fmt_float(fp_stats['fp_per_instance_median'])}`, "
        f"cạnh đúng = `{_fmt_float(fp_stats['true_per_instance_mean'])}` / "
        f"`{_fmt_float(fp_stats['true_per_instance_median'])}`.",
        "",
    ])

    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def run_diagnosis(
    instances_dir=DEFAULT_INSTANCES_DIR,
    labels_dir=DEFAULT_LABELS_DIR,
    w4_dir=DEFAULT_W4_DIR,
    eval_runs_csv=DEFAULT_EVAL_RUNS,
    out_dir=DEFAULT_OUT_DIR,
    exe=DEFAULT_EXE,
    jobs=DEFAULT_JOBS,
    affinity=DEFAULT_AFFINITY,
    no_pin=False,
    timeout=DEFAULT_TIMEOUT,
    solver_fn=tw4.run_solver,
):
    """Chạy toàn bộ quy trình chẩn đoán W4 trên tập val và xuất runs/metrics/fig1/summary."""
    if jobs < 1 or jobs > MAX_JOBS:
        raise ValueError(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {jobs}")

    os.makedirs(out_dir, exist_ok=True)
    exe_path = tw4.resolve_exe_path(exe)

    main_pin_info = {"verified": False, "skipped": True}
    expected_mask = None
    if not no_pin:
        main_pin_info = tw4.pin_and_verify_current_process(mask=affinity)
        expected_mask = affinity

    verify_state = {
        "lock": threading.Lock(),
        "verified_workers": 0,
        "sample_pid": None,
        "sample_mask": None,
        "sample_priority": None,
    }

    t_start = time.perf_counter()

    # 1. Nạp đặc trưng val, mô hình W4 và D_W0 từ eval-runs.
    val_npz_path = os.path.join(w4_dir, "features_val.npz")
    val_ds = feat.load_dataset_npz(val_npz_path)
    model, model_type = load_w4_model_and_type(w4_dir)
    raw_p_all = tw4.predict_raw_score(model, model_type, val_ds["X"])
    p_all = tw4.clip_edge_probability(raw_p_all)

    val_names = [str(x) for x in val_ds["instance_names"].tolist()]
    vrp_map = resolve_val_vrp_map(instances_dir)
    w0_distances = load_w0_distances_from_eval_runs(eval_runs_csv, val_names)
    w4_scores_val_dir = os.path.join(w4_dir, "scores", "val")

    offsets = val_ds["offsets"]
    pairs_all = val_ds["pairs"]
    X_all = val_ds["X"]
    num_custs_all = val_ds["num_customers"]

    # 2. Chuẩn bị dữ liệu theo từng instance val (ma trận khoảng cách, nhãn best_routes, 10-NN, tần suất).
    inst_records = []
    for idx, inst_name in enumerate(val_names):
        if inst_name not in vrp_map:
            raise FileNotFoundError(f"Thiếu tệp .vrp cho {inst_name}")
        vrp_path = vrp_map[inst_name]
        inst = feat.parse_vrp_file(vrp_path)
        dist_matrix = feat.compute_distance_matrix(inst.coords)

        label_path = resolve_label_path(labels_dir, inst_name)
        with open(label_path, "r", encoding="utf-8") as f:
            label_data = json.load(f)
        edge_freq_map = feat.load_edge_labels(label_path)

        best_edges_list = extract_route_customer_edges(label_data["best_routes"])
        best_edges_set = set(best_edges_list)
        if len(best_edges_set) != len(best_edges_list):
            raise ValueError(f"Trùng cạnh trong best_routes của {inst_name}")

        start = int(offsets[idx])
        end = int(offsets[idx + 1])
        inst_pairs = pairs_all[start:end]
        inst_X = X_all[start:end]
        inst_p = p_all[start:end]

        pair_to_pos = {(int(a), int(b)): pos for pos, (a, b) in enumerate(inst_pairs)}
        y_best = np.zeros(inst_pairs.shape[0], dtype=np.int8)
        num_best_s0_le0 = 0
        for edge in best_edges_set:
            if edge in pair_to_pos:
                y_best[pair_to_pos[edge]] = 1
            else:
                num_best_s0_le0 += 1

        freq_vec = np.array(
            [edge_freq_map.get((int(a), int(b)), 0.0) for a, b in inst_pairs],
            dtype=np.float64,
        )
        nn10_mask = compute_10nn_mask(dist_matrix, inst_pairs, k=NN_K)

        w4_csv_path = os.path.join(w4_scores_val_dir, f"{inst_name}.csv")
        w4_best_scores = load_score_csv_for_pairs(w4_csv_path, inst_pairs)

        inst_records.append(
            {
                "instance": inst_name,
                "vrp_path": vrp_path,
                "num_customers": int(num_custs_all[idx]),
                "dist_matrix": dist_matrix,
                "pairs": inst_pairs,
                "s0_over_dbar": inst_X[:, feat.S0_OVER_DBAR_INDEX],
                "dij_over_dbar": inst_X[:, DIJ_OVER_DBAR_INDEX],
                "min_d0_over_dbar": inst_X[:, MIN_D0_INDEX],
                "p_clipped": inst_p,
                "freq": freq_vec,
                "y_best": y_best,
                "num_best_edges": len(best_edges_set),
                "num_best_edges_s0_le0": num_best_s0_le0,
                "best_cost": float(label_data["best_cost"]),
                "w0_distance": float(w0_distances[inst_name]),
                "nn10_mask": nn10_mask,
                "w4_best_scores": w4_best_scores,
            }
        )

    runs_csv = os.path.join(out_dir, "runs.csv")
    eff_runs = effective_diag_runs(read_diag_runs(runs_csv))
    specs = build_variant_specs()

    # 3. Sinh điểm và chạy từng biến thể (best_edges chạy trước để kiểm chứng chỉ số Python-C++).
    scores_cache = {}
    best_edges_check = None

    for spec in specs:
        scores_cache[spec.name] = {}
        new_runs = 0
        for seed in spec.seeds:
            seed_scores = {}
            for rec in inst_records:
                seed_scores[rec["instance"]] = compute_variant_scores(
                    spec=spec,
                    s0_over_dbar=rec["s0_over_dbar"],
                    dij_over_dbar=rec["dij_over_dbar"],
                    y_best=rec["y_best"],
                    freq=rec["freq"],
                    p_clipped=rec["p_clipped"],
                    instance_name=rec["instance"],
                    seed=seed,
                    w4_best_scores=rec["w4_best_scores"],
                )
            scores_cache[spec.name][int(seed)] = seed_scores
            new_runs += _execute_variant_seed_runs(
                spec=spec,
                seed=seed,
                inst_records=inst_records,
                scores_by_inst=seed_scores,
                w4_scores_val_dir=w4_scores_val_dir,
                runs_csv=runs_csv,
                eff_runs=eff_runs,
                exe_path=exe_path,
                out_dir=out_dir,
                jobs=jobs,
                timeout=timeout,
                expected_mask=expected_mask,
                verify_state=verify_state,
                solver_fn=solver_fn,
            )

        print(
            f"Hoàn tất biến thể {spec.name} ({len(spec.seeds)} seed, chạy mới {new_runs} lượt).",
            flush=True,
        )

        if spec.name == "best_edges":
            best_edges_check = evaluate_best_edges_check(inst_records, eff_runs)
            print(
                f"Kiểm tra best_edges: D > best_cost ở {best_edges_check['num_instances_gt_best']}/"
                f"{best_edges_check['num_instances']} instance "
                f"(chưa giải thích: {best_edges_check['num_unexplained_gt_best']}), "
                f"cạnh s0 <= 0: {best_edges_check['total_best_edges_s0_le0']}, "
                f"độ lệch trung vị: {best_edges_check['median_excess_pct']:+.4f}%.",
                flush=True,
            )
            if best_edges_check["failed"]:
                raise RuntimeError(
                    "DỪNG CHẨN ĐOÁN: best_edges vượt best_cost không giải thích được bởi cạnh s0 <= 0 "
                    f"(nghi lệch chỉ số Python-C++). Ví dụ: {json.dumps(best_edges_check['examples'])}"
                )

        if spec.name == "w0":
            for rec in inst_records:
                name = rec["instance"]
                d_run = float(eff_runs[("w0", 0, name)]["total_distance"])
                if d_run != rec["w0_distance"]:
                    raise RuntimeError(
                        f"W0 không khớp với --eval-runs ở {name}: chạy={d_run}, eval-runs={rec['w0_distance']}"
                    )

    # Dọn thư mục scores_tmp nếu rỗng.
    scores_tmp_root = os.path.join(out_dir, "scores_tmp")
    try:
        if os.path.isdir(scores_tmp_root):
            os.rmdir(scores_tmp_root)
    except OSError:
        pass

    # 4. Tính metrics theo từng (variant, instance), fig1_points theo (variant, seed), và tổng hợp.
    y_best_pooled = np.concatenate([rec["y_best"] for rec in inst_records])
    nn10_pooled = np.concatenate([rec["nn10_mask"] for rec in inst_records])

    metrics_rows = []
    fig1_rows = []
    variant_summaries = []
    auc_summaries = []
    max_identity_error = 0

    for spec in specs:
        per_inst_d_w0 = []
        per_inst_d_pyvrp = []
        per_inst_prec = []
        per_inst_routes = []
        per_inst_merges = []
        per_inst_sum_s0 = []

        # Tính điểm fig1 theo từng seed của biến thể.
        for seed in spec.seeds:
            seed_precs = []
            seed_ratios = []
            seed_scores = scores_cache[spec.name][int(seed)]
            for rec in inst_records:
                name = rec["instance"]
                row = eff_runs[(spec.name, int(seed), name)]
                dist = float(row["total_distance"])
                seed_ratios.append(dist / rec["w0_distance"])
                prec = compute_precision_at_k(
                    rec["pairs"], seed_scores[name], rec["y_best"], rec["num_best_edges"]
                )
                seed_precs.append(prec)
            fig1_rows.append(
                {
                    "variant": spec.name,
                    "seed": int(seed),
                    "mean_precision_at_nm": float(np.mean(seed_precs)),
                    "mean_d_over_d_w0": float(np.mean(seed_ratios)),
                }
            )

        # Tính AUC nếu biến thể thuộc nhóm cần báo cáo AUC (w0/s0, p_only, freq_sigma_*).
        auc_inst_by_name = {rec["instance"]: [] for rec in inst_records}
        auc_10nn_inst_by_name = {rec["instance"]: [] for rec in inst_records}
        if spec.compute_auc:
            pooled_aucs = []
            pooled_10nn_aucs = []
            for seed in spec.seeds:
                seed_scores = scores_cache[spec.name][int(seed)]
                scores_pooled = np.concatenate([seed_scores[rec["instance"]] for rec in inst_records])
                pooled_aucs.append(safe_roc_auc(y_best_pooled, scores_pooled))
                pooled_10nn_aucs.append(safe_roc_auc(y_best_pooled[nn10_pooled], scores_pooled[nn10_pooled]))
                for rec in inst_records:
                    name = rec["instance"]
                    sc = seed_scores[name]
                    auc_inst_by_name[name].append(safe_roc_auc(rec["y_best"], sc))
                    nn_m = rec["nn10_mask"]
                    auc_10nn_inst_by_name[name].append(safe_roc_auc(rec["y_best"][nn_m], sc[nn_m]))

        # Tổng hợp theo từng instance (trung bình qua các seed của biến thể).
        inst_auc_means = []
        inst_auc_10nn_means = []
        for rec in inst_records:
            name = rec["instance"]
            dists = []
            routes_list = []
            merges_list = []
            sum_s0_list = []
            precs = []
            inst_max_err = 0
            for seed in spec.seeds:
                row = eff_runs[(spec.name, int(seed), name)]
                dists.append(float(row["total_distance"]))
                routes_list.append(int(row["num_routes"]))
                merges_list.append(int(row["num_merges"]))
                sum_s0_list.append(int(row["sum_s0_merges"]))
                err = int(row["identity_abs_error"])
                if err > inst_max_err:
                    inst_max_err = err
                if err > max_identity_error:
                    max_identity_error = err
                sc = scores_cache[spec.name][int(seed)][name]
                precs.append(compute_precision_at_k(rec["pairs"], sc, rec["y_best"], rec["num_best_edges"]))

            dist_mean = float(np.mean(dists))
            ratio_w0 = dist_mean / rec["w0_distance"]
            ratio_pyvrp = dist_mean / rec["best_cost"]
            prec_mean = float(np.mean(precs))
            routes_mean = float(np.mean(routes_list))
            merges_mean = float(np.mean(merges_list))
            sum_s0_mean = float(np.mean(sum_s0_list))

            auc_inst_val = float(np.nanmean(auc_inst_by_name[name])) if spec.compute_auc else float("nan")
            auc_10nn_val = float(np.nanmean(auc_10nn_inst_by_name[name])) if spec.compute_auc else float("nan")
            if spec.compute_auc:
                inst_auc_means.append(auc_inst_val)
                inst_auc_10nn_means.append(auc_10nn_val)

            per_inst_d_w0.append(ratio_w0)
            per_inst_d_pyvrp.append(ratio_pyvrp)
            per_inst_prec.append(prec_mean)
            per_inst_routes.append(routes_mean)
            per_inst_merges.append(merges_mean)
            per_inst_sum_s0.append(sum_s0_mean)

            metrics_rows.append(
                {
                    "variant": spec.name,
                    "instance": name,
                    "num_seeds": len(spec.seeds),
                    "d_w0": f"{rec['w0_distance']:.0f}",
                    "d_pyvrp": f"{rec['best_cost']:.0f}",
                    "total_distance_mean": f"{dist_mean:.4f}",
                    "d_over_d_w0": f"{ratio_w0:.6f}",
                    "d_over_d_pyvrp": f"{ratio_pyvrp:.6f}",
                    "precision_at_nm": f"{prec_mean:.6f}",
                    "num_routes": f"{routes_mean:.4f}",
                    "num_merges": f"{merges_mean:.4f}",
                    "sum_s0_merges": f"{sum_s0_mean:.4f}",
                    "auc_inst": "" if not math.isfinite(auc_inst_val) else f"{auc_inst_val:.6f}",
                    "auc_10nn_inst": "" if not math.isfinite(auc_10nn_val) else f"{auc_10nn_val:.6f}",
                    "max_identity_abs_error": str(inst_max_err),
                }
            )

        auc_pooled_val = float(np.mean(pooled_aucs)) if spec.compute_auc else float("nan")
        auc_10nn_pooled_val = float(np.mean(pooled_10nn_aucs)) if spec.compute_auc else float("nan")
        auc_inst_mean_val = float(np.nanmean(inst_auc_means)) if spec.compute_auc else float("nan")
        auc_inst_median_val = float(np.nanmedian(inst_auc_means)) if spec.compute_auc else float("nan")
        auc_10nn_inst_median_val = float(np.nanmedian(inst_auc_10nn_means)) if spec.compute_auc else float("nan")

        if spec.compute_auc:
            auc_summaries.append(
                {
                    "variant": spec.name,
                    "auc_pooled": auc_pooled_val,
                    "auc_per_inst_mean": auc_inst_mean_val,
                    "auc_per_inst_median": auc_inst_median_val,
                    "auc_10nn_pooled": auc_10nn_pooled_val,
                    "auc_10nn_per_inst_median": auc_10nn_inst_median_val,
                }
            )

        variant_summaries.append(
            {
                "variant": spec.name,
                "num_seeds": len(spec.seeds),
                "num_instances": len(inst_records),
                "d_over_d_w0_mean": float(np.mean(per_inst_d_w0)),
                "d_over_d_w0_median": float(np.median(per_inst_d_w0)),
                "d_over_d_pyvrp_mean": float(np.mean(per_inst_d_pyvrp)),
                "d_over_d_pyvrp_median": float(np.median(per_inst_d_pyvrp)),
                "precision_at_nm_mean": float(np.mean(per_inst_prec)),
                "precision_at_nm_median": float(np.median(per_inst_prec)),
                "num_routes_mean": float(np.mean(per_inst_routes)),
                "num_routes_median": float(np.median(per_inst_routes)),
                "num_merges_mean": float(np.mean(per_inst_merges)),
                "sum_s0_merges_mean": float(np.mean(per_inst_sum_s0)),
                "sum_s0_merges_median": float(np.median(per_inst_sum_s0)),
                "auc_pooled": auc_pooled_val,
                "auc_per_inst_mean": auc_inst_mean_val,
                "auc_per_inst_median": auc_inst_median_val,
                "auc_10nn_pooled": auc_10nn_pooled_val,
                "auc_10nn_per_inst_median": auc_10nn_inst_median_val,
            }
        )

    # 5. Thống kê dương tính giả top-(n - m) của p_only (M2).
    fp_stats = compute_p_only_fp_depot_stats(inst_records, scores_cache["p_only"][0])

    # 6. Ghi metrics.csv, fig1_points.csv, summary.md và summary.json.
    metrics_csv = os.path.join(out_dir, "metrics.csv")
    with open(metrics_csv, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=METRICS_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(metrics_rows)

    fig1_csv = os.path.join(out_dir, "fig1_points.csv")
    with open(fig1_csv, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=FIG1_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in fig1_rows:
            writer.writerow(
                {
                    "variant": row["variant"],
                    "seed": str(row["seed"]),
                    "mean_precision_at_nm": f"{row['mean_precision_at_nm']:.6f}",
                    "mean_d_over_d_w0": f"{row['mean_d_over_d_w0']:.6f}",
                }
            )

    cpu_info = {
        "main_process": main_pin_info,
        "verified_workers": verify_state["verified_workers"],
        "sample_worker_pid": verify_state["sample_pid"],
        "sample_worker_mask": verify_state["sample_mask"],
        "sample_worker_priority": verify_state["sample_priority"],
    }

    summary_md = os.path.join(out_dir, "summary.md")
    write_summary_markdown(
        path=summary_md,
        variant_summaries=variant_summaries,
        auc_summaries=auc_summaries,
        best_edges_check=best_edges_check,
        fp_stats=fp_stats,
        max_identity_error=max_identity_error,
        cpu_info=cpu_info,
    )

    summary_payload = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "elapsed_seconds": time.perf_counter() - t_start,
        "num_instances": len(inst_records),
        "max_identity_abs_error": max_identity_error,
        "best_edges_check": best_edges_check,
        "p_only_fp_depot_stats": fp_stats,
        "variants": variant_summaries,
        "auc": auc_summaries,
        "cpu_verification": cpu_info,
    }
    summary_json = os.path.join(out_dir, "summary.json")
    with open(summary_json, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary_payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    print(
        f"Hoàn tất chẩn đoán trong {summary_payload['elapsed_seconds']:.2f}s | "
        f"sai số đồng nhất thức lớn nhất = {max_identity_error} | "
        f"worker đã xác minh = {verify_state['verified_workers']}.",
        flush=True,
    )
    return summary_payload


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh cho diagnose_w4.py."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instances", default=DEFAULT_INSTANCES_DIR, help="Thư mục chứa tập .vrp val")
    parser.add_argument("--labels", default=DEFAULT_LABELS_DIR, help="Thư mục chứa nhãn JSON PyVRP")
    parser.add_argument("--w4-dir", default=DEFAULT_W4_DIR, help="Thư mục đầu ra W4 (model.pkl, features_val.npz, scores/val)")
    parser.add_argument("--eval-runs", default=DEFAULT_EVAL_RUNS, help="Đường dẫn runs.csv chứa kết quả W0 trên val")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Thư mục đầu ra chẩn đoán")
    parser.add_argument("--exe", default=DEFAULT_EXE, help="Đường dẫn tệp thực thi routecraft")
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help=f"Số worker song song tối đa (1..{MAX_JOBS})")
    parser.add_argument("--affinity", default=hex(DEFAULT_AFFINITY), help="Mask CPU (mặc định 0x15 cho lane 1)")
    parser.add_argument("--no-pin", action="store_true", help="Tắt ghim CPU/độ ưu tiên (chỉ dùng cho kiểm thử)")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Giới hạn thời gian mỗi lần giải (giây)")
    return parser


def main(argv=None):
    """Điểm vào CLI cho quy trình chẩn đoán W4 trên tập kiểm định."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    affinity = tw4.parse_affinity(args.affinity)
    run_diagnosis(
        instances_dir=args.instances,
        labels_dir=args.labels,
        w4_dir=args.w4_dir,
        eval_runs_csv=args.eval_runs,
        out_dir=args.out,
        exe=args.exe,
        jobs=args.jobs,
        affinity=affinity,
        no_pin=args.no_pin,
        timeout=args.timeout,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
