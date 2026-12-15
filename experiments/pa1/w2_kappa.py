#!/usr/bin/env python3
"""Kiểm tra bổ sung xác suất cạnh W4 (p) vào savings tham số hóa W2 theo công thức s_W2 + kappa * dbar * p."""

import os

# Giới hạn số luồng OpenMP cho numpy/scikit-learn phù hợp giới hạn tối đa 3 CPU logic của lane 1.
os.environ.setdefault("OMP_NUM_THREADS", "3")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "3")
os.environ.setdefault("MKL_NUM_THREADS", "3")

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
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
from scipy.stats import wilcoxon

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import features as feat  # noqa: E402
import train_w4 as tw4  # noqa: E402

DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_W4_DIR = "runtime-output/pa1/w4"
DEFAULT_EVAL_RUNS = "runtime-output/pa1/eval-final/runs.csv"
DEFAULT_OUT_DIR = "runtime-output/pa1/w2_kappa"
DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_KAPPAS = (0.0, 0.05, 0.1, 0.2, 0.5)
DEFAULT_W2_PARAMS = (1.169, 0.165, 1.141)
DEFAULT_AFFINITY = 0x015
DEFAULT_JOBS = 3
MAX_JOBS = 3
DEFAULT_TIMEOUT = 60.0
MAX_K0_MISMATCHES = 5
STOP_CRITERION_PCT = 0.1

RUNS_COLUMNS = [
    "kappa",
    "kappa_label",
    "instance",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

SUMMARY_CSV_COLUMNS = [
    "kappa",
    "n_instances",
    "d_over_d_w0_mean",
    "d_over_d_w0_median",
    "mean_improvement_vs_w2_pct",
    "mean_ratio_improvement_vs_w2_pct",
    "median_improvement_vs_w2_pct",
    "wins_vs_w2",
    "ties_vs_w2",
    "losses_vs_w2",
    "wilcoxon_n_nonzero",
    "wilcoxon_statistic",
    "wilcoxon_p_one_sided",
    "mean_routes",
]


def format_kappa(kappa):
    """Định dạng giá trị kappa thành chuỗi nhãn gọn, ổn định làm khóa và tên thư mục."""
    val = float(kappa)
    if val == 0.0:
        return "0"
    if val.is_integer():
        return str(int(val))
    return f"{val:g}"


def parse_kappas(raw_values):
    """Phân tích danh sách kappa từ CLI (hỗ trợ cả phân tách dấu cách hoặc dấu phẩy)."""
    if raw_values is None:
        return list(DEFAULT_KAPPAS)
    kappas = []
    seen = set()
    for item in raw_values:
        for token in str(item).split(","):
            tok = token.strip()
            if not tok:
                continue
            val = float(tok)
            if not math.isfinite(val):
                raise ValueError(f"Giá trị kappa không hữu hạn: {tok}")
            if val == 0.0:
                val = 0.0
            if val not in seen:
                seen.add(val)
                kappas.append(val)
    if not kappas:
        raise ValueError("Danh sách kappa không được rỗng.")
    return kappas


def get_git_commit_sha(cwd=None):
    """Đọc mã commit Git hiện tại (đầy đủ 40 ký tự); trả về 'unknown' nếu không đọc được."""
    try:
        res = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    except OSError:
        pass
    return "unknown"


def load_w2_parameters(w2_json_path=None, eval_runs_path=None):
    """Đọc bộ tham số W2 (lambda, mu, nu) từ kết quả tinh chỉnh/đánh giá nếu có, ngược lại dùng mặc định."""
    candidates = []
    if w2_json_path:
        candidates.append(w2_json_path)
    candidates.append(os.path.join("runtime-output", "pa1", "w2", "w2.json"))
    if eval_runs_path:
        candidates.append(os.path.join(os.path.dirname(os.path.abspath(eval_runs_path)), "summary.json"))

    for path in candidates:
        if not path or not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue

        for key in ("w2_parameters", "best_parameters", "chosen", "parameters"):
            obj = data.get(key)
            if isinstance(obj, dict) and all(k in obj for k in ("lambda", "mu", "nu")):
                params = (float(obj["lambda"]), float(obj["mu"]), float(obj["nu"]))
                if all(math.isfinite(x) for x in params):
                    return params, path
        if all(k in data for k in ("lambda", "mu", "nu")):
            params = (float(data["lambda"]), float(data["mu"]), float(data["nu"]))
            if all(math.isfinite(x) for x in params):
                return params, path

    return DEFAULT_W2_PARAMS, "default"


def compute_w1_candidate_scores(instance, lam, mu, nu):
    """Tính điểm W1 đúng như solver/src/clarke_wright.cpp cho mọi cặp ứng viên (1 <= i < j <= n, s0 > 0).

    Công thức C++ (dòng 144-156):
        value = d0i + d0j - lambda * dij + mu * |d0i - d0j|
        if mean_demand > 0:
            value += nu * (demand[i] + demand[j]) / mean_demand
    """
    if not (math.isfinite(lam) and math.isfinite(mu) and math.isfinite(nu)):
        raise ValueError("Tham số lambda, mu, nu phải là số hữu hạn.")

    n = instance.num_customers
    if n < 2:
        return {
            "pairs": np.empty((0, 2), dtype=np.int32),
            "savings": np.empty((0,), dtype=np.int64),
            "w1_scores": np.empty((0,), dtype=np.float64),
            "dbar": 0.0,
            "mean_demand": 0.0,
            "num_customers": n,
        }

    dist_matrix = feat.compute_distance_matrix(instance.coords)
    d0 = dist_matrix[0, 1:].astype(np.float64)
    dbar = float(np.mean(d0))

    cust_demands = instance.demands[1:].astype(np.float64)
    total_demand = float(np.sum(cust_demands))
    mean_demand = total_demand / float(n) if n > 0 else 0.0

    # Duyệt toàn bộ cặp 1 <= i < j <= n theo thứ tự từ điển khớp vòng lặp C++.
    iu, ju = np.triu_indices(n, k=1)
    i_nodes = iu + 1
    j_nodes = ju + 1

    d0i_int = dist_matrix[0, i_nodes]
    d0j_int = dist_matrix[0, j_nodes]
    dij_int = dist_matrix[i_nodes, j_nodes]
    s0_int = d0i_int + d0j_int - dij_int

    cand_mask = s0_int > 0
    i_cand = i_nodes[cand_mask]
    j_cand = j_nodes[cand_mask]
    s0_cand = s0_int[cand_mask].astype(np.int64)
    pairs = np.column_stack((i_cand, j_cand)).astype(np.int32)

    if pairs.shape[0] == 0:
        return {
            "pairs": pairs,
            "savings": s0_cand,
            "w1_scores": np.empty((0,), dtype=np.float64),
            "dbar": dbar,
            "mean_demand": mean_demand,
            "num_customers": n,
        }

    d0i = d0i_int[cand_mask].astype(np.float64)
    d0j = d0j_int[cand_mask].astype(np.float64)
    dij = dij_int[cand_mask].astype(np.float64)
    pair_demand = (instance.demands[i_cand] + instance.demands[j_cand]).astype(np.float64)

    lam_f = float(lam)
    mu_f = float(mu)
    nu_f = float(nu)
    scores = d0i + d0j - lam_f * dij + mu_f * np.abs(d0i - d0j)
    if mean_demand > 0.0:
        scores = scores + (nu_f * pair_demand) / mean_demand

    return {
        "pairs": pairs,
        "savings": s0_cand,
        "w1_scores": scores.astype(np.float64),
        "dbar": dbar,
        "mean_demand": mean_demand,
        "num_customers": n,
    }


def compute_w2_kappa_scores(s_w2, dbar, p_clipped, kappa):
    """Tính điểm kết hợp s_W2(i, j) + kappa * dbar * p(i, j) cho các cặp ứng viên."""
    s_arr = np.asarray(s_w2, dtype=np.float64)
    k_val = float(kappa)
    if not math.isfinite(k_val):
        raise ValueError(f"kappa phải hữu hạn: {kappa}")
    if k_val == 0.0:
        return s_arr.copy()
    p_arr = np.asarray(p_clipped, dtype=np.float64)
    if s_arr.shape != p_arr.shape:
        raise ValueError(f"Kích thước s_w2 {s_arr.shape} và p {p_arr.shape} không khớp.")
    dbar_f = float(dbar)
    if not math.isfinite(dbar_f):
        raise ValueError(f"dbar phải hữu hạn: {dbar}")
    return s_arr + (k_val * dbar_f) * p_arr


def sort_candidate_order(pairs, scores):
    """Trả về thứ tự chỉ số khớp quy tắc C++ candidate_before: score giảm dần, hòa theo i tăng dần rồi j tăng dần."""
    pairs_arr = np.asarray(pairs, dtype=np.int64)
    scores_arr = np.asarray(scores, dtype=np.float64)
    if scores_arr.shape[0] == 0:
        return np.empty((0,), dtype=np.int64)
    return np.lexsort((pairs_arr[:, 1], pairs_arr[:, 0], -scores_arr))


def load_w4_model_and_meta(w4_dir):
    """Nạp model.pkl và thông tin mô hình từ w4.json trong thư mục W4."""
    model_path = os.path.join(w4_dir, "model.pkl")
    w4_json_path = os.path.join(w4_dir, "w4.json")
    if not os.path.isfile(model_path):
        raise FileNotFoundError(f"Không tìm thấy model.pkl: {model_path}")
    with open(model_path, "rb") as f:
        model = pickle.load(f)

    chosen_meta = {}
    if os.path.isfile(w4_json_path):
        with open(w4_json_path, "r", encoding="utf-8") as f:
            meta = json.load(f)
        chosen_meta = dict(meta.get("chosen", {}))

    model_type = chosen_meta.get("model_type")
    if not model_type:
        model_type = "classifier" if hasattr(model, "predict_proba") else "regressor"
    return model, model_type, chosen_meta


def load_eval_val_baselines(eval_runs_csv, instance_names):
    """Đọc kết quả W0, W2, W4 trên tập val từ eval-final/runs.csv (dòng ok sau cùng cho mỗi khóa)."""
    if not os.path.isfile(eval_runs_csv):
        raise FileNotFoundError(f"Không tìm thấy tệp eval-runs: {eval_runs_csv}")

    latest = {}
    with open(eval_runs_csv, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("split") != "val":
                continue
            method = row.get("method", "")
            inst = row.get("instance", "")
            if method in ("W0", "W2", "W4") and row.get("status") == "ok":
                latest[(method, inst)] = {
                    "total_distance": float(row["total_distance"]),
                    "num_routes": int(row["num_routes"]),
                }

    baselines = {"W0": {}, "W2": {}, "W4": {}}
    for method in ("W0", "W2"):
        missing = []
        for name in instance_names:
            rec = latest.get((method, name))
            if rec is None:
                missing.append(name)
            else:
                baselines[method][name] = rec
        if missing:
            raise ValueError(
                f"Thiếu dòng ok cho {method} trong {eval_runs_csv} ở {len(missing)} instance, ví dụ: {missing[:3]}"
            )

    for name in instance_names:
        rec = latest.get(("W4", name))
        if rec is not None:
            baselines["W4"][name] = rec

    return baselines


def read_runs_csv(csv_path):
    """Đọc toàn bộ dòng hiện có trong runs.csv; trả về rỗng nếu chưa có tệp."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_runs(rows):
    """Dòng sau cùng của mỗi khóa (kappa_label, instance) là kết quả có hiệu lực."""
    eff = {}
    for row in rows:
        key = (row["kappa_label"], row["instance"])
        eff[key] = row
    return eff


def is_run_ok(row):
    """Kiểm tra một dòng runs.csv có status=ok và số liệu dương hợp lệ hay không."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        return math.isfinite(dist) and dist > 0.0 and routes > 0
    except (KeyError, TypeError, ValueError):
        return False


def append_run_row(csv_path, row, lock):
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


def prepare_split_records(instances_dir, split, features_npz_path, model, model_type, w2_params):
    """Chuẩn bị dữ liệu (pairs, s_w2, dbar, p_clipped) cho từng instance của một split và kiểm tra khớp npz."""
    if not os.path.isfile(features_npz_path):
        raise FileNotFoundError(f"Không tìm thấy tệp đặc trưng: {features_npz_path}")
    ds = feat.load_dataset_npz(features_npz_path)
    vrp_map = dict(feat.list_split_vrp_files(instances_dir, split))

    inst_names = [str(x) for x in ds["instance_names"].tolist()]
    offsets = ds["offsets"]
    pairs_all = ds["pairs"]
    savings_all = ds["savings"]
    num_custs = ds["num_customers"]

    raw_p_all = tw4.predict_raw_score(model, model_type, ds["X"])
    p_all = tw4.clip_edge_probability(raw_p_all)

    lam, mu, nu = w2_params
    records = []
    for idx, name in enumerate(inst_names):
        if name not in vrp_map:
            raise FileNotFoundError(f"Thiếu tệp .vrp cho {split}/{name} trong {instances_dir}")
        vrp_path = vrp_map[name]
        inst = feat.parse_vrp_file(vrp_path)
        w1_info = compute_w1_candidate_scores(inst, lam, mu, nu)

        start = int(offsets[idx])
        end = int(offsets[idx + 1])
        ds_pairs = pairs_all[start:end]
        ds_savings = savings_all[start:end]

        if int(num_custs[idx]) != w1_info["num_customers"]:
            raise ValueError(
                f"Số khách không khớp giữa npz và .vrp ở {split}/{name}: "
                f"{int(num_custs[idx])} != {w1_info['num_customers']}"
            )
        if not np.array_equal(ds_pairs, w1_info["pairs"]):
            raise ValueError(f"Danh sách cặp ứng viên không khớp giữa npz và .vrp ở {split}/{name}")
        if not np.array_equal(ds_savings, w1_info["savings"]):
            raise ValueError(f"Giá trị savings s0 không khớp giữa npz và .vrp ở {split}/{name}")

        records.append({
            "instance": name,
            "vrp_path": vrp_path,
            "num_customers": w1_info["num_customers"],
            "pairs": w1_info["pairs"],
            "savings": w1_info["savings"],
            "s_w2": w1_info["w1_scores"],
            "dbar": w1_info["dbar"],
            "p": p_all[start:end],
        })
    return records


def wilcoxon_one_sided_less(deltas):
    """Kiểm định Wilcoxon signed-rank một phía (D_kappa < D_W2, tức delta < 0), bỏ các hiệu bằng 0."""
    arr = np.asarray(deltas, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("Cần mảng delta 1 chiều không rỗng cho kiểm định Wilcoxon.")
    nonzero = arr[arr != 0.0]
    if nonzero.size == 0:
        return {"n_nonzero": 0, "statistic": None, "p_value": 1.0}
    res = wilcoxon(nonzero, zero_method="wilcox", alternative="less")
    return {
        "n_nonzero": int(nonzero.size),
        "statistic": float(res.statistic),
        "p_value": float(res.pvalue),
    }


def compute_kappa_metrics(kappa, dist_map, routes_map, w0_dist_map, w2_dist_map, instance_names):
    """Tính toàn bộ chỉ số tổng hợp trên tập val cho một giá trị kappa."""
    if not instance_names:
        raise ValueError("Danh sách instance val rỗng.")

    ratios_w0 = []
    ratios_w2_over_w0 = []
    improv_vs_w2_pct = []
    deltas_vs_w2_pct = []
    route_counts = []
    wins = ties = losses = 0

    for name in instance_names:
        d_k = float(dist_map[name])
        d_w0 = float(w0_dist_map[name])
        d_w2 = float(w2_dist_map[name])
        if not (math.isfinite(d_k) and d_k > 0.0 and math.isfinite(d_w0) and d_w0 > 0.0 and math.isfinite(d_w2) and d_w2 > 0.0):
            raise ValueError(f"Khoảng cách không hợp lệ ở {name}: d_k={d_k}, d_w0={d_w0}, d_w2={d_w2}")
        ratios_w0.append(d_k / d_w0)
        ratios_w2_over_w0.append(d_w2 / d_w0)
        delta_pct = (d_k - d_w2) / d_w2 * 100.0
        deltas_vs_w2_pct.append(delta_pct)
        improv_vs_w2_pct.append((d_w2 - d_k) / d_w2 * 100.0)
        route_counts.append(int(routes_map[name]))
        if d_k < d_w2:
            wins += 1
        elif d_k == d_w2:
            ties += 1
        else:
            losses += 1

    mean_ratio_w0 = float(np.mean(ratios_w0))
    median_ratio_w0 = float(np.median(ratios_w0))
    mean_w2_ratio_w0 = float(np.mean(ratios_w2_over_w0))
    mean_ratio_imp_pct = (mean_w2_ratio_w0 - mean_ratio_w0) / mean_w2_ratio_w0 * 100.0
    mean_imp_pct = float(np.mean(improv_vs_w2_pct))
    median_imp_pct = float(np.median(improv_vs_w2_pct))
    w_res = wilcoxon_one_sided_less(deltas_vs_w2_pct)

    return {
        "kappa": float(kappa),
        "kappa_label": format_kappa(kappa),
        "n_instances": len(instance_names),
        "d_over_d_w0_mean": mean_ratio_w0,
        "d_over_d_w0_median": median_ratio_w0,
        "mean_improvement_vs_w2_pct": mean_imp_pct,
        "mean_ratio_improvement_vs_w2_pct": mean_ratio_imp_pct,
        "median_improvement_vs_w2_pct": median_imp_pct,
        "wins_vs_w2": wins,
        "ties_vs_w2": ties,
        "losses_vs_w2": losses,
        "wilcoxon_n_nonzero": w_res["n_nonzero"],
        "wilcoxon_statistic": w_res["statistic"],
        "wilcoxon_p_one_sided": w_res["p_value"],
        "mean_routes": float(np.mean(route_counts)),
    }


def select_best_kappa(metrics_list, stop_criterion_pct=STOP_CRITERION_PCT):
    """Áp dụng quy tắc tiền đăng ký: chọn kappa có mean(D/D_W0) nhỏ nhất (hòa chọn kappa nhỏ hơn)."""
    if not metrics_list:
        raise ValueError("Danh sách chỉ số theo kappa rỗng.")
    chosen = min(metrics_list, key=lambda item: (item["d_over_d_w0_mean"], item["kappa"]))
    if chosen["kappa"] == 0.0:
        verdict = "no_gain"
        verdict_detail = "p adds nothing (kappa = 0 chosen)"
    elif chosen["mean_improvement_vs_w2_pct"] < float(stop_criterion_pct):
        verdict = "no_gain"
        verdict_detail = (
            f"no gain (mean improvement vs W2 = {chosen['mean_improvement_vs_w2_pct']:.4f}% "
            f"< {stop_criterion_pct:.1f}%)"
        )
    else:
        verdict = "gain"
        verdict_detail = (
            f"gain (mean improvement vs W2 = {chosen['mean_improvement_vs_w2_pct']:.4f}% "
            f">= {stop_criterion_pct:.1f}%)"
        )
    return chosen, verdict, verdict_detail


def diagnose_k0_mismatches(records, k0_dist_map, k0_routes_map, w2_baselines):
    """So khớp kappa = 0 với W2 trong eval-final/runs.csv và phân tích nếu có lệch do làm tròn %.12g."""
    mismatches = []
    exact_matches = 0
    for rec in records:
        name = rec["instance"]
        d_k0 = float(k0_dist_map[name])
        r_k0 = int(k0_routes_map[name])
        d_w2 = float(w2_baselines[name]["total_distance"])
        r_w2 = int(w2_baselines[name]["num_routes"])
        if d_k0 == d_w2:
            exact_matches += 1
            continue

        # Kiểm tra xem định dạng %.12g trong write_score_csv có đổi thứ tự cặp hòa hoặc gần hòa hay không.
        raw_scores = rec["s_w2"]
        rounded_scores = np.array(
            [0.0 if float(v) == 0.0 else float(f"{float(v):.12g}") for v in raw_scores],
            dtype=np.float64,
        )
        raw_order = sort_candidate_order(rec["pairs"], raw_scores)
        rounded_order = sort_candidate_order(rec["pairs"], rounded_scores)
        order_changed = not np.array_equal(raw_order, rounded_order)
        sorted_raw = raw_scores[raw_order]
        min_gap = float(np.min(np.abs(np.diff(sorted_raw)))) if sorted_raw.size >= 2 else float("inf")
        num_ties_rounded = int(np.sum(np.diff(np.sort(rounded_scores)) == 0.0)) if rounded_scores.size >= 2 else 0
        mismatches.append({
            "instance": name,
            "k0_distance": d_k0,
            "w2_distance": d_w2,
            "diff_distance": d_k0 - d_w2,
            "k0_routes": r_k0,
            "w2_routes": r_w2,
            "order_changed_after_12g": bool(order_changed),
            "min_adjacent_raw_score_gap": min_gap,
            "num_equal_pairs_after_12g": num_ties_rounded,
        })

    return {
        "n_instances": len(records),
        "exact_matches": exact_matches,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
    }


def write_summary_csv(csv_path, metrics_list):
    """Ghi bảng chỉ số tổng hợp theo từng kappa ra CSV (kết thúc dòng LF)."""
    parent = os.path.dirname(os.path.abspath(csv_path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=SUMMARY_CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for item in metrics_list:
            stat_val = "" if item["wilcoxon_statistic"] is None else f"{item['wilcoxon_statistic']:.1f}"
            writer.writerow({
                "kappa": format_kappa(item["kappa"]),
                "n_instances": item["n_instances"],
                "d_over_d_w0_mean": f"{item['d_over_d_w0_mean']:.6f}",
                "d_over_d_w0_median": f"{item['d_over_d_w0_median']:.6f}",
                "mean_improvement_vs_w2_pct": f"{item['mean_improvement_vs_w2_pct']:.6f}",
                "mean_ratio_improvement_vs_w2_pct": f"{item['mean_ratio_improvement_vs_w2_pct']:.6f}",
                "median_improvement_vs_w2_pct": f"{item['median_improvement_vs_w2_pct']:.6f}",
                "wins_vs_w2": item["wins_vs_w2"],
                "ties_vs_w2": item["ties_vs_w2"],
                "losses_vs_w2": item["losses_vs_w2"],
                "wilcoxon_n_nonzero": item["wilcoxon_n_nonzero"],
                "wilcoxon_statistic": stat_val,
                "wilcoxon_p_one_sided": f"{item['wilcoxon_p_one_sided']:.6g}",
                "mean_routes": f"{item['mean_routes']:.4f}",
            })


def write_test_score_files(test_records, chosen_kappa, out_dir):
    """Ghi tệp điểm cặp CSV cho toàn bộ tập test theo kappa đã chọn (không chạy solver trên test)."""
    test_scores_dir = os.path.join(out_dir, "scores", "test")
    os.makedirs(test_scores_dir, exist_ok=True)
    written = []
    for rec in test_records:
        scores = compute_w2_kappa_scores(rec["s_w2"], rec["dbar"], rec["p"], chosen_kappa)
        csv_path = os.path.join(test_scores_dir, f"{rec['instance']}.csv")
        feat.write_score_csv(
            csv_path,
            num_customers=rec["num_customers"],
            candidate_pairs=rec["pairs"],
            candidate_scores=scores,
        )
        written.append(csv_path)
    return test_scores_dir, written


def _evaluate_val_tasks(tasks, exe, runs_csv, eff_rows, jobs, timeout, expected_mask, verify_state, solver_fn):
    """Chạy song song tối đa `jobs` tiến trình cw-scores trên tập val và flush ngay từng dòng vào runs.csv."""
    if not tasks:
        return
    csv_lock = threading.Lock()
    failures = []

    def _run_one(task):
        kappa, kappa_label, inst_name, vrp_path, score_csv = task
        res = solver_fn(
            exe,
            vrp_path,
            ["--method", "cw-scores", "--scores", score_csv],
            timeout=timeout,
            expected_mask=expected_mask,
            verify_state=verify_state,
        )
        status = res.get("status", "error")
        row = {
            "kappa": f"{float(kappa):g}",
            "kappa_label": kappa_label,
            "instance": inst_name,
            "total_distance": "" if "total_distance" not in res else f"{float(res['total_distance']):.0f}",
            "num_routes": "" if "num_routes" not in res else str(int(res["num_routes"])),
            "construct_ms": "" if "construct_ms" not in res else f"{float(res['construct_ms']):.3f}",
            "status": status,
        }
        append_run_row(runs_csv, row, csv_lock)
        with csv_lock:
            eff_rows[(kappa_label, inst_name)] = row
        if status != "ok":
            return (kappa_label, inst_name, res.get("message", status))
        return None

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        futures = [pool.submit(_run_one, task) for task in tasks]
        for fut in as_completed(futures):
            err = fut.result()
            if err is not None:
                failures.append(err)

    if failures:
        sample = "; ".join(f"{k}/{inst}: {msg}" for k, inst, msg in failures[:5])
        raise RuntimeError(f"Có {len(failures)} lượt chạy val thất bại. Ví dụ: {sample}")


def run_pipeline(args, solver_fn=tw4.run_solver):
    """Thực thi toàn bộ quy trình quét kappa trên val, kiểm tra sanity, chọn kappa và ghi tệp điểm test."""
    t_start = time.perf_counter()
    if args.jobs < 1 or args.jobs > MAX_JOBS:
        raise ValueError(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {args.jobs}")

    kappas = parse_kappas(args.kappas)
    mask = tw4.parse_affinity(args.affinity) if not args.no_pin else None
    exe_path = tw4.resolve_exe_path(args.exe)

    cpu_policy = {"verified": False, "affinity_mask": None, "priority_class": "unchanged"}
    if mask is not None:
        cpu_policy = tw4.pin_and_verify_current_process(mask)

    w2_params, w2_source = load_w2_parameters(args.w2_json, args.eval_runs)
    model, model_type, w4_meta = load_w4_model_and_meta(args.w4_dir)

    val_npz = os.path.join(args.w4_dir, "features_val.npz")
    val_records = prepare_split_records(args.instances, "val", val_npz, model, model_type, w2_params)
    val_names = [rec["instance"] for rec in val_records]
    baselines = load_eval_val_baselines(args.eval_runs, val_names)

    os.makedirs(args.out, exist_ok=True)
    runs_csv = os.path.join(args.out, "runs.csv")
    eff_rows = effective_runs(read_runs_csv(runs_csv))

    verify_state = {
        "lock": threading.Lock(),
        "verified_workers": 0,
        "sample_pid": None,
        "sample_mask": None,
        "sample_priority": None,
    }

    # Chuẩn bị tệp điểm và danh sách tác vụ còn thiếu (hỗ trợ resume).
    pending_tasks = []
    skipped_count = 0
    for kappa in kappas:
        k_label = format_kappa(kappa)
        score_dir = os.path.join(args.out, "scores", "val", f"kappa_{k_label}")
        for rec in val_records:
            key = (k_label, rec["instance"])
            if is_run_ok(eff_rows.get(key)):
                skipped_count += 1
                continue
            score_csv = os.path.join(score_dir, f"{rec['instance']}.csv")
            scores = compute_w2_kappa_scores(rec["s_w2"], rec["dbar"], rec["p"], kappa)
            feat.write_score_csv(
                score_csv,
                num_customers=rec["num_customers"],
                candidate_pairs=rec["pairs"],
                candidate_scores=scores,
            )
            pending_tasks.append((kappa, k_label, rec["instance"], rec["vrp_path"], score_csv))

    _evaluate_val_tasks(
        tasks=pending_tasks,
        exe=exe_path,
        runs_csv=runs_csv,
        eff_rows=eff_rows,
        jobs=args.jobs,
        timeout=args.timeout,
        expected_mask=mask,
        verify_state=verify_state,
        solver_fn=solver_fn,
    )

    # Kiểm tra mọi khóa (kappa, val instance) đều đã ok.
    dist_by_kappa = {}
    routes_by_kappa = {}
    for kappa in kappas:
        k_label = format_kappa(kappa)
        d_map = {}
        r_map = {}
        for name in val_names:
            row = eff_rows.get((k_label, name))
            if not is_run_ok(row):
                raise RuntimeError(f"Thiếu kết quả ok cho kappa={k_label}, instance={name}")
            d_map[name] = float(row["total_distance"])
            r_map[name] = int(row["num_routes"])
        dist_by_kappa[k_label] = d_map
        routes_by_kappa[k_label] = r_map

    # Kiểm tra sanity: kappa = 0 so với W2 trong eval-final/runs.csv.
    sanity_k0 = None
    if "0" in dist_by_kappa:
        sanity_k0 = diagnose_k0_mismatches(
            records=val_records,
            k0_dist_map=dist_by_kappa["0"],
            k0_routes_map=routes_by_kappa["0"],
            w2_baselines=baselines["W2"],
        )

    w0_dist_map = {name: baselines["W0"][name]["total_distance"] for name in val_names}
    w2_dist_map = {name: baselines["W2"][name]["total_distance"] for name in val_names}

    metrics_list = []
    for kappa in kappas:
        k_label = format_kappa(kappa)
        metrics_list.append(
            compute_kappa_metrics(
                kappa=kappa,
                dist_map=dist_by_kappa[k_label],
                routes_map=routes_by_kappa[k_label],
                w0_dist_map=w0_dist_map,
                w2_dist_map=w2_dist_map,
                instance_names=val_names,
            )
        )

    summary_csv_path = os.path.join(args.out, "summary.csv")
    write_summary_csv(summary_csv_path, metrics_list)

    # Dừng sớm nếu kiểm tra sanity kappa = 0 vượt ngưỡng sai lệch cho phép (> 5 instance).
    if sanity_k0 is not None and sanity_k0["mismatch_count"] > MAX_K0_MISMATCHES:
        diag_path = os.path.join(args.out, "sanity_mismatch.json")
        with open(diag_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(sanity_k0, f, indent=2, ensure_ascii=False)
            f.write("\n")
        raise RuntimeError(
            f"Kiểm tra sanity kappa=0 thất bại: {sanity_k0['mismatch_count']}/{sanity_k0['n_instances']} "
            f"instance lệch so với W2 (> {MAX_K0_MISMATCHES}). Xem {diag_path}"
        )

    chosen, verdict, verdict_detail = select_best_kappa(metrics_list)

    # Ghi tệp điểm cặp cho tập test theo kappa đã chọn (tuyệt đối không chạy solver trên test).
    test_scores_dir = None
    test_files_written = 0
    test_solves = 0
    if args.write_test_scores:
        test_npz = os.path.join(args.w4_dir, "features_test.npz")
        test_records = prepare_split_records(args.instances, "test", test_npz, model, model_type, w2_params)
        test_scores_dir, written_paths = write_test_score_files(test_records, chosen["kappa"], args.out)
        test_files_written = len(written_paths)

    w0_mean_ratio = 1.0
    w2_mean_ratio = float(np.mean([w2_dist_map[n] / w0_dist_map[n] for n in val_names]))
    w4_mean_ratio = None
    if len(baselines["W4"]) == len(val_names):
        w4_mean_ratio = float(np.mean([baselines["W4"][n]["total_distance"] / w0_dist_map[n] for n in val_names]))

    commit_sha = get_git_commit_sha()
    elapsed_sec = time.perf_counter() - t_start

    locked_payload = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "git_commit": commit_sha,
        "chosen_kappa": chosen["kappa"],
        "chosen_kappa_label": chosen["kappa_label"],
        "w2_parameters": {
            "lambda": w2_params[0],
            "mu": w2_params[1],
            "nu": w2_params[2],
            "source": w2_source,
        },
        "w4_model": {
            "w4_dir": args.w4_dir,
            "model_type": model_type,
            "candidate_id": w4_meta.get("candidate_id"),
            "model_key": w4_meta.get("model_key"),
        },
        "kappas_evaluated": [float(k) for k in kappas],
        "selection_rule": "argmin_kappa mean(D / D_W0) on val (tie-break smaller kappa; kappa=0 included)",
        "stop_criterion_pct": STOP_CRITERION_PCT,
        "verdict": verdict,
        "verdict_detail": verdict_detail,
        "val_baselines_mean_d_over_d_w0": {
            "W0": w0_mean_ratio,
            "W2": w2_mean_ratio,
            "W4": w4_mean_ratio,
        },
        "val_chosen_metrics": chosen,
        "val_table": metrics_list,
        "sanity_k0_vs_w2": sanity_k0,
        "val_run_stats": {
            "executed": len(pending_tasks),
            "skipped_resume": skipped_count,
            "total_ok": len(kappas) * len(val_names),
        },
        "test_scores": {
            "written": bool(args.write_test_scores),
            "dir": test_scores_dir,
            "num_files": test_files_written,
            "test_solves": test_solves,
        },
        "cpu_policy": cpu_policy,
        "worker_verification": {
            "verified_workers": verify_state["verified_workers"],
            "sample_pid": verify_state["sample_pid"],
            "sample_mask": verify_state["sample_mask"],
            "sample_priority": verify_state["sample_priority"],
        },
        "elapsed_seconds": elapsed_sec,
    }

    locked_path = os.path.join(args.out, "locked.json")
    with open(locked_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(locked_payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return locked_payload


def build_arg_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh cho w2_kappa.py."""
    parser = argparse.ArgumentParser(
        description="Thử nghiệm s_W2(i, j) + kappa * dbar * p(i, j) trên tập val bằng cw-scores và xuất tệp điểm test cho kappa được chọn."
    )
    parser.add_argument("--instances", default=DEFAULT_INSTANCES_DIR, help="Thư mục chứa các split val/test (.vrp).")
    parser.add_argument("--w4-dir", default=DEFAULT_W4_DIR, help="Thư mục W4 chứa model.pkl, w4.json, features_{val,test}.npz.")
    parser.add_argument("--eval-runs", default=DEFAULT_EVAL_RUNS, help="Tệp runs.csv của đánh giá cuối (chứa W0, W2, W4 trên val).")
    parser.add_argument("--out", default=DEFAULT_OUT_DIR, help="Thư mục đầu ra cho runs.csv, scores/ và locked.json.")
    parser.add_argument(
        "--kappas",
        nargs="+",
        default=None,
        help="Danh sách giá trị kappa cần thử (mặc định: 0 0.05 0.1 0.2 0.5).",
    )
    parser.add_argument("--jobs", type=int, default=DEFAULT_JOBS, help="Số tiến trình solver song song (tối đa 3).")
    parser.add_argument("--affinity", default=hex(DEFAULT_AFFINITY), help="Mặt nạ CPU cho tiến trình và worker (mặc định 0x15).")
    parser.add_argument("--exe", default=DEFAULT_EXE, help="Đường dẫn tới tệp thực thi routecraft.")
    parser.add_argument("--write-test-scores", action="store_true", help="Ghi tệp điểm cặp cho tập test theo kappa được chọn (không chạy solver trên test).")
    parser.add_argument("--w2-json", default=None, help="Đường dẫn tùy chọn tới JSON tham số W2.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Giới hạn thời gian (giây) mỗi lần chạy solver.")
    parser.add_argument("--no-pin", action="store_true", help="Tắt ghim CPU affinity (chỉ dùng cho kiểm thử).")
    return parser


def main(argv=None):
    parser = build_arg_parser()
    args = parser.parse_args(argv)
    result = run_pipeline(args)

    sanity = result.get("sanity_k0_vs_w2")
    if sanity is not None:
        print(
            f"[Sanity kappa=0 vs W2] exact_matches={sanity['exact_matches']}/{sanity['n_instances']}, "
            f"mismatches={sanity['mismatch_count']}"
        )

    print("\nBảng kết quả tập val theo kappa:")
    header = (
        f"{'kappa':>6} | {'D/D_W0 TB':>9} | {'D/D_W0 TV':>9} | "
        f"{'Cải thiện TB vs W2%':>19} | {'Cải thiện TV vs W2%':>19} | "
        f"{'W/T/L vs W2':>11} | {'Wilcoxon p':>10}"
    )
    print(header)
    print("-" * len(header))
    for row in result["val_table"]:
        wtl = f"{row['wins_vs_w2']}/{row['ties_vs_w2']}/{row['losses_vs_w2']}"
        print(
            f"{row['kappa_label']:>6} | {row['d_over_d_w0_mean']:>9.6f} | {row['d_over_d_w0_median']:>9.6f} | "
            f"{row['mean_improvement_vs_w2_pct']:>+19.4f} | {row['median_improvement_vs_w2_pct']:>+19.4f} | "
            f"{wtl:>11} | {row['wilcoxon_p_one_sided']:>10.4g}"
        )

    chosen = result["val_chosen_metrics"]
    print(f"\nChọn kappa = {chosen['kappa_label']} (mean D/D_W0 = {chosen['d_over_d_w0_mean']:.6f})")
    print(f"Kết luận: {result['verdict_detail']}")
    print(
        f"Test scores written: {result['test_scores']['num_files']} "
        f"(test_solves = {result['test_scores']['test_solves']})"
    )
    print(
        f"CPU policy: mask={result['cpu_policy'].get('affinity_mask')}, "
        f"priority={result['cpu_policy'].get('priority_class')}, "
        f"verified_workers={result['worker_verification']['verified_workers']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
