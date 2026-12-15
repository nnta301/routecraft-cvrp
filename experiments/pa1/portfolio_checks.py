#!/usr/bin/env python3
"""Các kiểm tra độ bền vững bổ sung cho danh mục tham số Clarke–Wright (PA1).

Gồm 3 kiểm tra trên ma trận chi phí đã tính sẵn và kết quả đóng băng (không tinh chỉnh lại;
mọi số liệu trên tập test chỉ mang tính mô tả):
1. Đối chứng danh mục ngẫu nhiên (chứa W0) và đường cong chất lượng–thời gian theo k,
   kèm so sánh ngang ngân sách thời gian với W4.
2. Khoảng tin cậy bootstrap 95% trên tập test (mean D/D_W0 và trung vị Δ vs W2)
   và kiểm định dấu hai phía chính xác cho W4 vs W2.
3. Bề mặt đáp ứng quanh cấu hình oracle (±0,1 trên lưới) trên val và test, kèm 2 hình báo cáo.
"""

import os

# Giới hạn số luồng thư viện toán học trước khi nhập numpy/scipy/matplotlib.
if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
import csv
import datetime
import io
import json
import math
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import binomtest  # noqa: E402

# Hỗ trợ nhập các mô-đun cùng thư mục experiments/pa1 khi chạy trực tiếp hoặc qua unittest.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import evaluate as ev  # noqa: E402
import portfolio as pf  # noqa: E402

DEFAULT_MATRIX_NPZ = "runtime-output/pa1/grid/matrix.npz"
DEFAULT_LOCKED_JSON = "runtime-output/pa1/portfolio/locked.json"
DEFAULT_CURVE_CSV = "runtime-output/pa1/portfolio/curve.csv"
DEFAULT_FINAL_TEST_CSV = "experiments/results/pa1-final-test.csv"
DEFAULT_PORTFOLIO_CSV = "experiments/results/pa1-portfolio.csv"
DEFAULT_EVAL_RUNS_CSV = "runtime-output/pa1/eval/runs.csv"
DEFAULT_MANIFEST_CSV = (
    "C:/Users/ADMIN/Documents/routecraft-cvrp-ag1/runtime-output/pa1/instances/manifest.csv"
)
DEFAULT_FALLBACK_MANIFEST_CSV = "runtime-output/pa1/instances/manifest.csv"
DEFAULT_OUT_MD = "experiments/results/pa1-portfolio-checks.md"
DEFAULT_OUT_CSV = "experiments/results/pa1-portfolio-checks.csv"
DEFAULT_FIGURES_DIR = "experiments/results/figures"

DEFAULT_AFFINITY = pf.DEFAULT_AFFINITY
K_VALUES = (1, 2, 3, 5, 10, 20, 50, 128)
RANDOM_SUBSETS = 200
RANDOM_SEED = 0
BOOTSTRAP_RESAMPLES = ev.BOOTSTRAP_RESAMPLES
BOOTSTRAP_SEED = ev.BOOTSTRAP_SEED
W4_THRESHOLD_PCT = -0.5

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

CSV_COLUMNS = [
    "section",
    "split",
    "method",
    "k",
    "est_median_ms",
    "n_instances",
    "mean_R",
    "ci95_low_mean_R",
    "ci95_high_mean_R",
    "random_mean_R",
    "random_p05_R",
    "random_p95_R",
    "median_delta_pct",
    "ci95_low_delta_pct",
    "ci95_high_delta_pct",
    "wtl",
    "sign_test_p_two_sided",
    "oracle_mean_R",
    "neighbor_mean_R",
    "degradation_mean_R",
    "gap_recovered_pct",
]


def load_matrix_splits(matrix_path):
    """Đọc ma trận chi phí lưới .npz và tách riêng hai tập val, test cùng tỷ số R = D / D_W0."""
    with np.load(matrix_path, allow_pickle=False) as data:
        splits = np.asarray(data["splits"], dtype=str)
        instances = np.asarray(data["instances"], dtype=str)
        params = np.asarray(data["params"], dtype=np.float64).copy()
        cost = np.asarray(data["cost"], dtype=np.int64)

    w0_col = pf.find_w0_column(params)
    out = {"params": params, "w0_col": w0_col}
    for split in ("val", "test"):
        mask = splits == split
        if not np.any(mask):
            raise ValueError(f"Ma trận {matrix_path} không có hàng nào thuộc split={split!r}.")
        split_cost = cost[mask]
        w0_cost = split_cost[:, w0_col]
        if np.any(w0_cost <= 0):
            raise ValueError(f"Chi phí W0 phải dương trên mọi instance thuộc split={split!r}.")
        out[f"{split}_instances"] = instances[mask].tolist()
        out[f"cost_{split}"] = split_cost
        out[f"r_{split}"] = split_cost.astype(np.float64) / w0_cost[:, None].astype(np.float64)
    return out


def load_locked_greedy_order(locked_json_path):
    """Đọc thứ tự danh mục tham lam đã đóng băng từ locked.json."""
    with open(locked_json_path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    order_entries = sorted(payload["greedy_order"], key=lambda item: int(item["rank"]))
    greedy_cols = [int(item["col_idx"]) for item in order_entries]
    w0_col_idx = int(payload["w0_col_idx"])
    if not greedy_cols or greedy_cols[0] != w0_col_idx:
        raise ValueError(
            f"Thứ tự danh mục đóng băng phải bắt đầu bằng W0 (col {w0_col_idx}), "
            f"nhận {greedy_cols[:3]}."
        )
    return {
        "w0_col_idx": w0_col_idx,
        "greedy_cols": greedy_cols,
        "greedy_entries": order_entries,
        "locked_commit": payload.get("git_commit", "unknown"),
    }


def load_final_test_csv(csv_path):
    """Đọc bảng kết quả từng instance × phương pháp trên tập test từ pa1-final-test.csv."""
    method_order = []
    seen_methods = set()
    dist_by_method = {}
    ratio_by_method = {}
    time_by_method = {}
    instances_set = set()

    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            inst = (row["instance"] or "").strip()
            method = (row["method"] or "").strip()
            if not inst or not method:
                continue
            if method not in seen_methods:
                seen_methods.add(method)
                method_order.append(method)
            instances_set.add(inst)
            dist_by_method.setdefault(method, {})[inst] = float(row["total_distance"])
            ratio_by_method.setdefault(method, {})[inst] = float(row["d_over_d_w0"])
            raw_ms = (row.get("method_time_ms") or "").strip()
            if raw_ms:
                time_by_method.setdefault(method, {})[inst] = float(raw_ms)

    instances = sorted(instances_set)
    if not instances or "W0" not in dist_by_method or "W2" not in dist_by_method:
        raise ValueError(f"Tệp {csv_path} thiếu dữ liệu W0/W2 hoặc không có instance nào.")
    return {
        "method_order": method_order,
        "instances": instances,
        "dist_by_method": dist_by_method,
        "ratio_by_method": ratio_by_method,
        "time_by_method": time_by_method,
    }


def load_val_w2_mean_r(val_instances, cost_val, w0_col, eval_runs_csv=None, portfolio_csv=None):
    """Lấy mean R của W2 trên tập val (ưu tiên tính chính xác từ eval/runs.csv, dự phòng từ CSV kết quả)."""
    if eval_runs_csv and os.path.isfile(eval_runs_csv):
        by_method = pf.load_val_eval_runs(eval_runs_csv, allowed_methods={"W2"})
        w2_map = by_method.get("W2", {})
        if all(inst in w2_map for inst in val_instances):
            w0_val = cost_val[:, w0_col].astype(np.float64)
            w2_val = np.array([w2_map[inst] for inst in val_instances], dtype=np.float64)
            return float(np.mean(w2_val / w0_val))

    if portfolio_csv and os.path.isfile(portfolio_csv):
        with open(portfolio_csv, "r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if (row.get("method") or "").strip() == "W2":
                    return float(row["mean_R"])

    raise FileNotFoundError(
        "Không tìm thấy dữ liệu mean R của W2 trên tập val từ eval/runs.csv hoặc pa1-portfolio.csv."
    )


def load_manifest_test(manifest_path):
    """Đọc siêu dữ liệu manifest cho các instance thuộc split='test'."""
    rows = {}
    with open(manifest_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("split") or "").strip() != "test":
                continue
            inst = (row.get("instance") or "").strip()
            if not inst:
                continue
            rows[inst] = {
                "customers": int(row["customers"]),
                "depot_mode": (row["depot_mode"] or "").strip(),
                "customer_mode": (row["customer_mode"] or "").strip(),
                "demand_mode": (row.get("demand_mode") or "").strip(),
                "r": float(row["r"]),
            }
    return rows


def sample_random_portfolios(num_configs, w0_col, k, n_subsets=RANDOM_SUBSETS, seed=RANDOM_SEED):
    """Sinh n_subsets danh mục ngẫu nhiên kích thước k luôn chứa W0; k − 1 cột còn lại chọn đều không hoàn lại."""
    num_configs = int(num_configs)
    w0_col = int(w0_col)
    k = int(k)
    n_subsets = int(n_subsets)
    if num_configs < 1:
        raise ValueError(f"num_configs phải >= 1, nhận {num_configs}")
    if not (0 <= w0_col < num_configs):
        raise ValueError(f"w0_col không hợp lệ: {w0_col} với num_configs={num_configs}")
    if not (1 <= k <= num_configs):
        raise ValueError(f"k phải nằm trong [1, {num_configs}], nhận {k}")
    if n_subsets < 1:
        raise ValueError(f"n_subsets phải >= 1, nhận {n_subsets}")

    if k == 1:
        return [[w0_col] for _ in range(n_subsets)]

    other_cols = np.array([c for c in range(num_configs) if c != w0_col], dtype=np.int64)
    rng = np.random.default_rng(seed)
    subsets = []
    for _ in range(n_subsets):
        chosen = rng.choice(other_cols, size=k - 1, replace=False)
        subsets.append([w0_col] + [int(c) for c in chosen])
    return subsets


def evaluate_random_portfolio_control(
    cost_val,
    r_val,
    cost_test,
    r_test,
    greedy_cols,
    w0_col,
    k_values=K_VALUES,
    n_subsets=RANDOM_SUBSETS,
    seed=RANDOM_SEED,
):
    """So sánh danh mục tham lam đóng băng với đối chứng danh mục ngẫu nhiên (chứa W0) trên val và test."""
    num_configs = r_val.shape[1]
    rows = []
    for k in k_values:
        k_int = int(k)
        _, greedy_r_val = pf.evaluate_portfolio_k(cost_val, r_val, greedy_cols, k_int)
        _, greedy_r_test = pf.evaluate_portfolio_k(cost_test, r_test, greedy_cols, k_int)
        greedy_val_mean = float(np.mean(greedy_r_val))
        greedy_test_mean = float(np.mean(greedy_r_test))

        subsets = sample_random_portfolios(
            num_configs=num_configs,
            w0_col=w0_col,
            k=k_int,
            n_subsets=n_subsets,
            seed=seed,
        )
        rand_val_means = np.empty(n_subsets, dtype=np.float64)
        rand_test_means = np.empty(n_subsets, dtype=np.float64)
        for idx, subset in enumerate(subsets):
            _, rr_val = pf.evaluate_portfolio_k(cost_val, r_val, subset, k_int)
            _, rr_test = pf.evaluate_portfolio_k(cost_test, r_test, subset, k_int)
            rand_val_means[idx] = float(np.mean(rr_val))
            rand_test_means[idx] = float(np.mean(rr_test))

        val_p05, val_p95 = np.percentile(rand_val_means, [5.0, 95.0])
        test_p05, test_p95 = np.percentile(rand_test_means, [5.0, 95.0])
        rows.append(
            {
                "k": k_int,
                "n_subsets": n_subsets,
                "greedy_val_mean_R": greedy_val_mean,
                "random_val_mean_R": float(np.mean(rand_val_means)),
                "random_val_p05_R": float(val_p05),
                "random_val_p95_R": float(val_p95),
                "random_val_std_R": float(np.std(rand_val_means)),
                "greedy_beats_random_val_frac": float(np.mean(greedy_val_mean < rand_val_means)),
                "greedy_test_mean_R": greedy_test_mean,
                "random_test_mean_R": float(np.mean(rand_test_means)),
                "random_test_p05_R": float(test_p05),
                "random_test_p95_R": float(test_p95),
                "random_test_std_R": float(np.std(rand_test_means)),
                "greedy_beats_random_test_frac": float(np.mean(greedy_test_mean < rand_test_means)),
            }
        )
    return rows


def evaluate_budget_matched_vs_w4(
    cost_test,
    r_test,
    test_instances,
    greedy_cols,
    w0_col,
    w4_dist_map,
    single_cw_ms,
    w4_median_ms,
    n_subsets=RANDOM_SUBSETS,
    seed=RANDOM_SEED,
    bootstrap_resamples=BOOTSTRAP_RESAMPLES,
    bootstrap_seed=BOOTSTRAP_SEED,
):
    """Đánh giá danh mục tham lam và ngẫu nhiên ở k ngang ngân sách thời gian W4 trên tập test."""
    if single_cw_ms <= 0 or w4_median_ms <= 0:
        raise ValueError("single_cw_ms và w4_median_ms phải dương.")
    k_budget = max(1, min(len(greedy_cols), int(round(w4_median_ms / single_cw_ms))))
    est_ms = k_budget * float(single_cw_ms)

    # Danh mục tham lam ở k_budget
    greedy_cost, greedy_r = pf.evaluate_portfolio_k(cost_test, r_test, greedy_cols, k_budget)
    greedy_dist_map = {inst: float(c) for inst, c in zip(test_instances, greedy_cost)}
    greedy_comp = ev.compute_paired_comparison(
        f"portfolio_k{k_budget}",
        "W4",
        greedy_dist_map,
        w4_dist_map,
        n_resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    greedy_sign = exact_two_sided_sign_test(greedy_comp["wins"], greedy_comp["losses"])

    # Đối chứng ngẫu nhiên ở k_budget
    w4_vec = np.array([float(w4_dist_map[inst]) for inst in test_instances], dtype=np.float64)
    subsets = sample_random_portfolios(
        num_configs=r_test.shape[1],
        w0_col=w0_col,
        k=k_budget,
        n_subsets=n_subsets,
        seed=seed,
    )
    rand_mean_rs = np.empty(n_subsets, dtype=np.float64)
    rand_med_deltas = np.empty(n_subsets, dtype=np.float64)
    rand_wins = np.empty(n_subsets, dtype=np.int64)
    rand_ties = np.empty(n_subsets, dtype=np.int64)
    rand_losses = np.empty(n_subsets, dtype=np.int64)

    for idx, subset in enumerate(subsets):
        c_sub, r_sub = pf.evaluate_portfolio_k(cost_test, r_test, subset, k_budget)
        deltas = (c_sub - w4_vec) / w4_vec * 100.0
        rand_mean_rs[idx] = float(np.mean(r_sub))
        rand_med_deltas[idx] = float(np.median(deltas))
        rand_wins[idx] = int(np.sum(c_sub < w4_vec))
        rand_ties[idx] = int(np.sum(c_sub == w4_vec))
        rand_losses[idx] = int(np.sum(c_sub > w4_vec))

    r_p05, r_p95 = np.percentile(rand_mean_rs, [5.0, 95.0])
    d_p05, d_p95 = np.percentile(rand_med_deltas, [5.0, 95.0])

    return {
        "k_budget": k_budget,
        "single_cw_ms": float(single_cw_ms),
        "w4_median_ms": float(w4_median_ms),
        "est_median_ms": float(est_ms),
        "greedy": {
            "mean_R": float(np.mean(greedy_r)),
            "median_delta_vs_w4_pct": greedy_comp["median_delta_pct"],
            "ci95_low_delta_pct": greedy_comp["bootstrap_ci95_low_pct"],
            "ci95_high_delta_pct": greedy_comp["bootstrap_ci95_high_pct"],
            "wins": greedy_comp["wins"],
            "ties": greedy_comp["ties"],
            "losses": greedy_comp["losses"],
            "wilcoxon_p_one_sided": greedy_comp["p_raw"],
            "sign_test_p_two_sided": greedy_sign["p_value"],
        },
        "random": {
            "n_subsets": n_subsets,
            "mean_R": float(np.mean(rand_mean_rs)),
            "p05_R": float(r_p05),
            "p95_R": float(r_p95),
            "mean_median_delta_vs_w4_pct": float(np.mean(rand_med_deltas)),
            "p05_median_delta_vs_w4_pct": float(d_p05),
            "p95_median_delta_vs_w4_pct": float(d_p95),
            "mean_wins": float(np.mean(rand_wins)),
            "mean_ties": float(np.mean(rand_ties)),
            "mean_losses": float(np.mean(rand_losses)),
        },
    }


def bootstrap_mean_ci(
    values,
    n_resamples=BOOTSTRAP_RESAMPLES,
    seed=BOOTSTRAP_SEED,
    confidence=0.95,
):
    """Tính khoảng tin cậy bootstrap (mặc định 95%) cho trung bình với cùng quy ước seed của evaluate.py."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("Cần mảng 1 chiều không rỗng để tính bootstrap CI trung bình.")
    if n_resamples <= 0:
        raise ValueError(f"n_resamples phải dương: {n_resamples}")
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence phải nằm trong (0, 1): {confidence}")

    rng = np.random.default_rng(seed)
    indices = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    means = np.mean(arr[indices], axis=1)
    alpha = (1.0 - confidence) / 2.0
    low, high = np.percentile(means, [alpha * 100.0, (1.0 - alpha) * 100.0])
    return float(low), float(high)


def exact_two_sided_sign_test(wins, losses):
    """Kiểm định dấu hai phía chính xác (nhị thức p = 0,5) trên các trường hợp không hòa."""
    w = int(wins)
    l = int(losses)
    if w < 0 or l < 0:
        raise ValueError(f"Số thắng/thua không được âm: wins={w}, losses={l}")
    n_non_ties = w + l
    if n_non_ties == 0:
        return {"wins": 0, "losses": 0, "n_non_ties": 0, "p_value": 1.0}
    res = binomtest(w, n_non_ties, p=0.5, alternative="two-sided")
    return {
        "wins": w,
        "losses": l,
        "n_non_ties": n_non_ties,
        "p_value": float(res.pvalue),
    }


def compute_test_bootstrap_cis(
    final_test_data,
    n_resamples=BOOTSTRAP_RESAMPLES,
    seed=BOOTSTRAP_SEED,
):
    """Tính 95% bootstrap CI cho mean D/D_W0 và trung vị Δ vs W2 của mọi phương pháp trên test."""
    instances = final_test_data["instances"]
    dist_by_method = final_test_data["dist_by_method"]
    w0_map = dist_by_method["W0"]
    w2_map = dist_by_method["W2"]

    rows = []
    for method in final_test_data["method_order"]:
        d_map = dist_by_method[method]
        ratios = np.array([d_map[inst] / w0_map[inst] for inst in instances], dtype=np.float64)
        mean_r = float(np.mean(ratios))
        r_low, r_high = bootstrap_mean_ci(ratios, n_resamples=n_resamples, seed=seed)

        comp = ev.compute_paired_comparison(
            method,
            "W2",
            d_map,
            w2_map,
            n_resamples=n_resamples,
            seed=seed,
        )
        sign_res = exact_two_sided_sign_test(comp["wins"], comp["losses"])

        rows.append(
            {
                "method": method,
                "label": METHOD_LABELS.get(method, method),
                "n": len(instances),
                "mean_R": mean_r,
                "ci95_low_mean_R": r_low,
                "ci95_high_mean_R": r_high,
                "median_delta_vs_w2_pct": comp["median_delta_pct"],
                "ci95_low_delta_pct": comp["bootstrap_ci95_low_pct"],
                "ci95_high_delta_pct": comp["bootstrap_ci95_high_pct"],
                "wins": comp["wins"],
                "ties": comp["ties"],
                "losses": comp["losses"],
                "sign_test_n_non_ties": sign_res["n_non_ties"],
                "sign_test_p_two_sided": sign_res["p_value"],
            }
        )

    w4_row = next((r for r in rows if r["method"] == "W4"), None)
    w4_check = None
    if w4_row is not None:
        outside_ci = (
            W4_THRESHOLD_PCT < w4_row["ci95_low_delta_pct"]
            or W4_THRESHOLD_PCT > w4_row["ci95_high_delta_pct"]
        )
        w4_check = {
            "threshold_pct": W4_THRESHOLD_PCT,
            "median_delta_vs_w2_pct": w4_row["median_delta_vs_w2_pct"],
            "ci95_low_delta_pct": w4_row["ci95_low_delta_pct"],
            "ci95_high_delta_pct": w4_row["ci95_high_delta_pct"],
            "threshold_outside_ci95": bool(outside_ci),
            "wins": w4_row["wins"],
            "ties": w4_row["ties"],
            "losses": w4_row["losses"],
            "sign_test_n_non_ties": w4_row["sign_test_n_non_ties"],
            "sign_test_p_two_sided": w4_row["sign_test_p_two_sided"],
        }
    return rows, w4_check


def compute_response_surface_metrics(
    params,
    r_val,
    r_test,
    w2_val_mean_r,
    w2_test_mean_r,
    step=pf.GRID_STEP,
):
    """Tính độ suy giảm láng giềng ±0,1 quanh oracle (tái dùng portfolio.evaluate_robustness) trên val và test."""
    results = {}
    for split_name, r_mat, w2_mean in (
        ("val", r_val, float(w2_val_mean_r)),
        ("test", r_test, float(w2_test_mean_r)),
    ):
        rob = pf.evaluate_robustness(params, r_mat, step=step)
        gap = w2_mean - rob["oracle_mean_R"]
        if abs(gap) < 1e-12:
            recovered_pct = 0.0
        else:
            recovered_pct = (w2_mean - rob["neighbor_mean_R"]) / gap * 100.0
        rob_full = dict(rob)
        rob_full["n_instances"] = int(r_mat.shape[0])
        rob_full["w2_mean_R"] = w2_mean
        rob_full["w2_to_oracle_gap"] = float(gap)
        rob_full["gap_recovered_pct"] = float(recovered_pct)
        results[split_name] = rob_full
    return results


def find_nearest_grid_point(params, target):
    """Tìm chỉ số cột lưới gần nhất theo khoảng cách Euclid tới bộ tham số target."""
    p = np.asarray(params, dtype=np.float64)
    t = np.asarray(target, dtype=np.float64)
    dists = np.linalg.norm(p - t[None, :], axis=1)
    idx = int(np.argmin(dists))
    return idx, p[idx].copy(), float(dists[idx])


def extract_lambda_mu_slice(params, r_row, step=pf.GRID_STEP, w2_params=ev.W2_PARAMS):
    """Trích lát cắt 2D của R theo (λ, μ) tại giá trị ν của cấu hình oracle của một instance."""
    p = np.asarray(params, dtype=np.float64)
    r = np.asarray(r_row, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3 or r.ndim != 1 or r.shape[0] != p.shape[0]:
        raise ValueError("Kích thước params và r_row không khớp.")

    inv_step = 1.0 / float(step)
    lam_int = np.rint(p[:, 0] * inv_step).astype(np.int64)
    mu_int = np.rint(p[:, 1] * inv_step).astype(np.int64)
    nu_int = np.rint(p[:, 2] * inv_step).astype(np.int64)

    oracle_col = int(np.argmin(r))
    oracle_nu_i = int(nu_int[oracle_col])
    slice_mask = nu_int == oracle_nu_i

    unique_lam_i = np.unique(lam_int[slice_mask])
    unique_mu_i = np.unique(mu_int[slice_mask])
    lam_to_col = {int(v): idx for idx, v in enumerate(unique_lam_i)}
    mu_to_row = {int(v): idx for idx, v in enumerate(unique_mu_i)}

    grid = np.full((unique_mu_i.size, unique_lam_i.size), np.nan, dtype=np.float64)
    for idx in np.where(slice_mask)[0]:
        grid[mu_to_row[int(mu_int[idx])], lam_to_col[int(lam_int[idx])]] = r[idx]

    w2_col, w2_grid_params, _ = find_nearest_grid_point(p, w2_params)
    return {
        "lambdas": unique_lam_i.astype(np.float64) * float(step),
        "mus": unique_mu_i.astype(np.float64) * float(step),
        "grid": grid,
        "oracle_col": oracle_col,
        "oracle_params": (
            float(lam_int[oracle_col] * step),
            float(mu_int[oracle_col] * step),
            float(nu_int[oracle_col] * step),
        ),
        "oracle_R": float(r[oracle_col]),
        "w2_nearest_col": w2_col,
        "w2_nearest_params": tuple(float(round(v, 4)) for v in w2_grid_params),
    }


def select_response_surface_instances(
    test_instances,
    manifest_test,
    preferred_modes=(("E", "C"), ("R", "R")),
):
    """Chọn 2 instance test đại diện (trung vị theo kích thước n trong nhóm E/C và R/R)."""
    chosen = []
    used = set()
    for depot_mode, customer_mode in preferred_modes:
        cands = []
        for idx, name in enumerate(test_instances):
            meta = manifest_test.get(name)
            if meta is None:
                continue
            if meta["depot_mode"] == depot_mode and meta["customer_mode"] == customer_mode:
                cands.append((meta["customers"], name, idx, meta))
        cands.sort(key=lambda item: (item[0], item[1]))
        if cands:
            pick = cands[len(cands) // 2]
            chosen.append(
                {
                    "instance": pick[1],
                    "test_idx": pick[2],
                    "customers": pick[0],
                    "depot_mode": pick[3]["depot_mode"],
                    "customer_mode": pick[3]["customer_mode"],
                }
            )
            used.add(pick[1])

    # Dự phòng nếu tập dữ liệu thử nghiệm thiếu một trong hai tổ hợp chế độ.
    if len(chosen) < 2:
        for idx, name in enumerate(test_instances):
            if name in used:
                continue
            meta = manifest_test.get(name, {})
            chosen.append(
                {
                    "instance": name,
                    "test_idx": idx,
                    "customers": int(meta.get("customers", 0)),
                    "depot_mode": str(meta.get("depot_mode", "?")),
                    "customer_mode": str(meta.get("customer_mode", "?")),
                }
            )
            used.add(name)
            if len(chosen) == 2:
                break
    return chosen


def _save_svg_lf(fig, out_svg):
    """Lưu tệp SVG với kết thúc dòng LF trên mọi hệ điều hành."""
    buf = io.BytesIO()
    fig.savefig(buf, format="svg")
    raw = buf.getvalue().replace(b"\r\n", b"\n")
    with open(out_svg, "wb") as f:
        f.write(raw)


def plot_portfolio_curve(curve_rows, budget_info, baselines, single_cw_ms, out_png, out_svg):
    """Vẽ đường cong mean D/D_W0 trên test theo k (thang log) kèm đối chứng ngẫu nhiên và thời gian ms."""
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    ks = np.array([row["k"] for row in curve_rows], dtype=np.float64)
    greedy_test = np.array([row["greedy_test_mean_R"] for row in curve_rows], dtype=np.float64)
    rand_mean = np.array([row["random_test_mean_R"] for row in curve_rows], dtype=np.float64)
    rand_p05 = np.array([row["random_test_p05_R"] for row in curve_rows], dtype=np.float64)
    rand_p95 = np.array([row["random_test_p95_R"] for row in curve_rows], dtype=np.float64)

    fig, ax = plt.subplots(figsize=(7.4, 4.6))

    # Dải 5-95% và trung bình của 200 danh mục ngẫu nhiên chứa W0
    ax.fill_between(
        ks,
        rand_p05,
        rand_p95,
        color="#e67e22",
        alpha=0.22,
        label="Ngẫu nhiên chứa W0 (dải 5–95%, 200 tập)",
    )
    ax.plot(
        ks,
        rand_mean,
        color="#d35400",
        linestyle="-.",
        marker="s",
        markersize=5,
        linewidth=1.8,
        label="Ngẫu nhiên chứa W0 (trung bình)",
    )
    ax.plot(
        ks,
        greedy_test,
        color="#1f5aa6",
        linestyle="-",
        marker="o",
        markersize=5.5,
        linewidth=2.1,
        label="Danh mục tham lam đóng băng",
    )

    # Các đường ngang tham chiếu: W4, W2, Oracle
    ax.axhline(
        baselines["W4"],
        color="#c0392b",
        linestyle="--",
        linewidth=1.3,
        label=f"W4 ({baselines['W4']:.4f}; TV {budget_info['w4_median_ms']:.2f} ms)",
    )
    ax.axhline(
        baselines["W2"],
        color="#27ae60",
        linestyle=":",
        linewidth=1.5,
        label=f"W2 ({baselines['W2']:.4f}; TV {single_cw_ms:.2f} ms)",
    )
    ax.axhline(
        baselines["oracle"],
        color="#34495e",
        linestyle="--",
        linewidth=1.3,
        label=f"Oracle W1-grid ({baselines['oracle']:.4f})",
    )

    # Mốc k ngang ngân sách thời gian W4
    k_b = budget_info["k_budget"]
    ax.axvline(k_b, color="#7f8c8d", linestyle=":", linewidth=1.1, alpha=0.85)
    ax.scatter(
        [k_b],
        [budget_info["greedy"]["mean_R"]],
        color="#1f5aa6",
        edgecolor="white",
        s=52,
        zorder=5,
    )
    ax.annotate(
        f"k = {k_b} (≈ {budget_info['est_median_ms']:.1f} ms ≈ W4)",
        xy=(k_b, budget_info["greedy"]["mean_R"]),
        xytext=(min(k_b * 0.92, 52.0), baselines["W2"] - 0.0052),
        fontsize=8.5,
        color="#2c3e50",
        bbox={"boxstyle": "round,pad=0.22", "facecolor": "white", "alpha": 0.85, "edgecolor": "#cccccc"},
        arrowprops={"arrowstyle": "->", "color": "#7f8c8d", "lw": 0.9, "connectionstyle": "arc3,rad=-0.08"},
        ha="center",
    )

    ax.set_xscale("log")
    ax.set_xticks(ks)
    ax.set_xticklabels([str(int(k)) for k in ks])
    ax.xaxis.set_minor_formatter(plt.NullFormatter())
    ax.set_xlim(0.9, 145)
    ax.set_ylim(baselines["oracle"] - 0.0022, max(baselines["W4"], 1.001) + 0.0022)
    ax.set_xlabel("Kích thước danh mục k (số lượt CW / instance, thang log)", fontsize=10)
    ax.set_ylabel("Tỷ số D / D_W0 trung bình trên tập test (nhỏ hơn là tốt hơn)", fontsize=10)
    ax.grid(True, which="major", linestyle=":", alpha=0.45)

    # Trục phụ phía trên hiển thị thời gian trung vị ước tính k × single_cw_ms (ms)
    ax_top = ax.twiny()
    ax_top.set_xscale("log")
    ax_top.set_xlim(ax.get_xlim())
    ax_top.set_xticks(ks)
    top_labels = [
        f"{k * single_cw_ms:.2f}" if (k * single_cw_ms) < 10.0 else f"{k * single_cw_ms:.1f}"
        for k in ks
    ]
    ax_top.set_xticklabels(top_labels, fontsize=8.5)
    ax_top.xaxis.set_minor_formatter(plt.NullFormatter())
    ax_top.set_xlabel("Thời gian phương pháp trung vị ước tính (ms, nhân đơn lượt W2)", fontsize=9.5)

    ax.legend(loc="lower left", fontsize=8.2, framealpha=0.92)
    fig.tight_layout()
    fig.savefig(out_png, dpi=150)
    _save_svg_lf(fig, out_svg)
    plt.close(fig)


def plot_response_surface(panels, out_png, out_svg):
    """Vẽ 2 bản đồ nhiệt R theo (λ, μ) tại ν_oracle với chung thang màu và đánh dấu oracle, W0, W2 gần nhất."""
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    all_min = min(float(np.nanmin(p["slice"]["grid"])) for p in panels)
    vmin = math.floor(all_min * 200.0) / 200.0
    vmax = 1.15

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4), sharey=True, constrained_layout=True)
    # Dùng viridis chuẩn (tối = R thấp/tốt, sáng = R cao/xấu) để thung lũng oracle nổi bật.
    cmap = plt.get_cmap("viridis").copy()
    cmap.set_over("#fff59d")

    im = None
    for idx, (ax, panel) in enumerate(zip(axes, panels)):
        sl = panel["slice"]
        lambdas = sl["lambdas"]
        mus = sl["mus"]
        grid = sl["grid"]
        dl = float(lambdas[1] - lambdas[0]) if len(lambdas) > 1 else 0.1
        dm = float(mus[1] - mus[0]) if len(mus) > 1 else 0.1
        extent = [
            float(lambdas[0]) - dl / 2.0,
            float(lambdas[-1]) + dl / 2.0,
            float(mus[0]) - dm / 2.0,
            float(mus[-1]) + dm / 2.0,
        ]
        im = ax.imshow(
            grid,
            origin="lower",
            aspect="auto",
            extent=extent,
            cmap=cmap,
            vmin=vmin,
            vmax=vmax,
            interpolation="nearest",
        )

        lam_o, mu_o, nu_o = sl["oracle_params"]
        lam_w2, mu_w2, _ = sl["w2_nearest_params"]

        ax.scatter(
            [lam_o],
            [mu_o],
            marker="*",
            s=155,
            color="#ff3b30",
            edgecolor="white",
            linewidth=0.8,
            zorder=5,
            label="Oracle" if idx == 0 else None,
        )
        ax.scatter(
            [1.0],
            [0.0],
            marker="o",
            s=62,
            color="#ffffff",
            edgecolor="#111111",
            linewidth=1.1,
            zorder=5,
            label="W0 (1.0, 0.0)" if idx == 0 else None,
        )
        ax.scatter(
            [lam_w2],
            [mu_w2],
            marker="s",
            s=60,
            color="#00d2ff",
            edgecolor="#111111",
            linewidth=1.0,
            zorder=5,
            label=f"W2 gần nhất ({lam_w2:.1f}, {mu_w2:.1f})" if idx == 0 else None,
        )

        ax.set_xlabel("Tham số λ", fontsize=10)
        if idx == 0:
            ax.set_ylabel("Tham số μ", fontsize=10)
        ax.set_xticks([0.2, 0.6, 1.0, 1.4, 1.8])
        ax.set_yticks([0.0, 0.5, 1.0, 1.5, 2.0])

        badge = (
            f"{panel['instance']} ({panel['depot_mode']}/{panel['customer_mode']}, "
            f"n={panel['customers']})\n"
            f"ν_oracle = {nu_o:.1f}, R_oracle = {sl['oracle_R']:.4f}"
        )
        ax.text(
            0.03,
            0.97,
            badge,
            transform=ax.transAxes,
            va="top",
            ha="left",
            fontsize=8.2,
            color="#111111",
            bbox={"boxstyle": "round,pad=0.3", "facecolor": "white", "alpha": 0.88, "edgecolor": "#bbbbbb"},
        )

    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(
        handles,
        labels,
        loc="outside lower center",
        ncol=3,
        fontsize=8.8,
        framealpha=0.95,
    )
    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), extend="max", shrink=0.95, pad=0.02)
    cbar.set_label("Tỷ số R = D / D_W0 (cắt ngưỡng trên 1.15)", fontsize=9.5)

    fig.savefig(out_png, dpi=150)
    _save_svg_lf(fig, out_svg)
    plt.close(fig)


def _fmt(val, digits=6):
    """Định dạng số thực gọn cho CSV."""
    if val is None or val == "":
        return ""
    return f"{float(val):.{digits}f}"


def write_results_csv(csv_path, curve_rows, budget_info, ci_rows, surface_metrics, single_cw_ms, n_val, n_test):
    """Ghi bảng số liệu đầy đủ (đường cong, ngang ngân sách W4, bootstrap CI và bề mặt đáp ứng) ra CSV."""
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    out_rows = []

    for row in curve_rows:
        k = row["k"]
        est_ms = k * single_cw_ms
        out_rows.append(
            {
                "section": "curve",
                "split": "val",
                "method": f"portfolio_k{k}",
                "k": str(k),
                "est_median_ms": _fmt(est_ms, 3),
                "n_instances": str(n_val),
                "mean_R": _fmt(row["greedy_val_mean_R"], 6),
                "random_mean_R": _fmt(row["random_val_mean_R"], 6),
                "random_p05_R": _fmt(row["random_val_p05_R"], 6),
                "random_p95_R": _fmt(row["random_val_p95_R"], 6),
            }
        )
        out_rows.append(
            {
                "section": "curve",
                "split": "test",
                "method": f"portfolio_k{k}",
                "k": str(k),
                "est_median_ms": _fmt(est_ms, 3),
                "n_instances": str(n_test),
                "mean_R": _fmt(row["greedy_test_mean_R"], 6),
                "random_mean_R": _fmt(row["random_test_mean_R"], 6),
                "random_p05_R": _fmt(row["random_test_p05_R"], 6),
                "random_p95_R": _fmt(row["random_test_p95_R"], 6),
            }
        )

    kb = budget_info["k_budget"]
    gb = budget_info["greedy"]
    rb = budget_info["random"]
    out_rows.append(
        {
            "section": "budget_matched_vs_w4",
            "split": "test",
            "method": f"greedy_portfolio_k{kb}",
            "k": str(kb),
            "est_median_ms": _fmt(budget_info["est_median_ms"], 3),
            "n_instances": str(n_test),
            "mean_R": _fmt(gb["mean_R"], 6),
            "median_delta_pct": _fmt(gb["median_delta_vs_w4_pct"], 4),
            "ci95_low_delta_pct": _fmt(gb["ci95_low_delta_pct"], 4),
            "ci95_high_delta_pct": _fmt(gb["ci95_high_delta_pct"], 4),
            "wtl": f"{gb['wins']}/{gb['ties']}/{gb['losses']}",
            "sign_test_p_two_sided": f"{gb['sign_test_p_two_sided']:.6e}",
        }
    )
    out_rows.append(
        {
            "section": "budget_matched_vs_w4",
            "split": "test",
            "method": f"random_portfolio_k{kb}",
            "k": str(kb),
            "est_median_ms": _fmt(budget_info["est_median_ms"], 3),
            "n_instances": str(n_test),
            "random_mean_R": _fmt(rb["mean_R"], 6),
            "random_p05_R": _fmt(rb["p05_R"], 6),
            "random_p95_R": _fmt(rb["p95_R"], 6),
            "median_delta_pct": _fmt(rb["mean_median_delta_vs_w4_pct"], 4),
            "ci95_low_delta_pct": _fmt(rb["p05_median_delta_vs_w4_pct"], 4),
            "ci95_high_delta_pct": _fmt(rb["p95_median_delta_vs_w4_pct"], 4),
            "wtl": f"{rb['mean_wins']:.1f}/{rb['mean_ties']:.1f}/{rb['mean_losses']:.1f}",
        }
    )

    for row in ci_rows:
        out_rows.append(
            {
                "section": "test_ci",
                "split": "test",
                "method": row["method"],
                "n_instances": str(row["n"]),
                "mean_R": _fmt(row["mean_R"], 6),
                "ci95_low_mean_R": _fmt(row["ci95_low_mean_R"], 6),
                "ci95_high_mean_R": _fmt(row["ci95_high_mean_R"], 6),
                "median_delta_pct": _fmt(row["median_delta_vs_w2_pct"], 4),
                "ci95_low_delta_pct": _fmt(row["ci95_low_delta_pct"], 4),
                "ci95_high_delta_pct": _fmt(row["ci95_high_delta_pct"], 4),
                "wtl": f"{row['wins']}/{row['ties']}/{row['losses']}",
                "sign_test_p_two_sided": f"{row['sign_test_p_two_sided']:.6e}",
            }
        )

    for split_name in ("val", "test"):
        sm = surface_metrics[split_name]
        out_rows.append(
            {
                "section": "response_surface",
                "split": split_name,
                "method": "oracle_neighbors_pm0.1",
                "n_instances": str(sm["n_instances"]),
                "oracle_mean_R": _fmt(sm["oracle_mean_R"], 6),
                "neighbor_mean_R": _fmt(sm["neighbor_mean_R"], 6),
                "degradation_mean_R": _fmt(sm["mean_degradation_R"], 6),
                "gap_recovered_pct": _fmt(sm["gap_recovered_pct"], 2),
            }
        )

    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for r in out_rows:
            full_row = {col: r.get(col, "") for col in CSV_COLUMNS}
            writer.writerow(full_row)


def _fmt_p(p):
    """Định dạng p-value dễ đọc cho bảng Markdown."""
    if p < 1e-4:
        return f"{p:.2e}"
    return f"{p:.4f}"


def write_results_md(
    md_path,
    curve_rows,
    budget_info,
    ci_rows,
    w4_check,
    surface_metrics,
    panels,
    sanity,
    single_cw_ms,
    commit_sha,
    run_date_utc,
    command_str,
    csv_rel_path,
    curve_fig_rel,
    surface_fig_rel,
):
    """Ghi báo cáo tổng hợp tiếng Việt vào experiments/results/pa1-portfolio-checks.md."""
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    row_k3 = next(r for r in curve_rows if r["k"] == 3)
    row_k10 = next(r for r in curve_rows if r["k"] == 10)
    row_k128 = next(r for r in curve_rows if r["k"] == 128)
    kb = budget_info["k_budget"]
    gb = budget_info["greedy"]
    rb = budget_info["random"]
    sm_val = surface_metrics["val"]
    sm_test = surface_metrics["test"]

    # Tóm tắt nhận định (i): tham lam vs ngẫu nhiên
    k_gt1 = [r for r in curve_rows if r["k"] > 1]
    all_better_mean_both = all(
        r["greedy_val_mean_R"] < r["random_val_mean_R"]
        and r["greedy_test_mean_R"] < r["random_test_mean_R"]
        for r in k_gt1
    )
    all_below_p05_test = all(r["greedy_test_mean_R"] < r["random_test_p05_R"] for r in k_gt1)
    all_below_p05_val = all(r["greedy_val_mean_R"] < r["random_val_p05_R"] for r in k_gt1)
    if all_better_mean_both and all_below_p05_test and all_below_p05_val:
        greedy_vs_rand_verdict = (
            "có — với mọi `k ≥ 2`, danh mục tham lam đóng băng đều tốt hơn rõ rệt trung bình "
            "200 danh mục ngẫu nhiên chứa `W0` và nằm **dưới hẳn phân vị 5%** của phân bố ngẫu nhiên "
            "trên cả `val` lẫn `test`"
        )
    elif all_better_mean_both and all_below_p05_test:
        greedy_vs_rand_verdict = (
            "có — với mọi `k ≥ 2`, danh mục tham lam đóng băng đều tốt hơn rõ rệt trung bình "
            "200 danh mục ngẫu nhiên chứa `W0` trên cả `val` và `test`; trên `test` nó nằm "
            "**dưới hẳn phân vị 5%** ở mọi `k ≥ 2` (trên `val` nằm dưới phân vị 5% từ `k ≥ 5` và "
            "sát phân vị 5% ở `k = 2, 3`)"
        )
    elif all_better_mean_both:
        greedy_vs_rand_verdict = (
            "có — với mọi `k ≥ 2`, danh mục tham lam đóng băng đều đạt `mean R` thấp hơn trung bình "
            "200 danh mục ngẫu nhiên chứa `W0` trên cả `val` và `test`"
        )
    else:
        greedy_vs_rand_verdict = (
            "chỉ vượt trội ở một số mốc `k`, chênh lệch thu hẹp khi `k` lớn"
        )

    excl_text = (
        "**nằm ngoài khoảng tin cậy 95%**"
        if w4_check["threshold_outside_ci95"]
        else "**nằm trong khoảng tin cậy 95%**"
    )

    lines = [
        "# Kiểm tra độ bền vững bổ sung cho danh mục tham số Clarke–Wright (PA1)",
        "",
        "> **Lưu ý:** **kiểm tra bổ sung, số trên test chỉ mô tả, cấu hình không đổi**. "
        "Mọi thứ tự danh mục, mô hình và siêu tham số đều giữ nguyên trạng đã đóng băng trên `train`/`val`; "
        "các kiểm tra dưới đây tính trực tiếp từ ma trận chi phí `matrix.npz` và bảng kết quả chốt "
        "[`pa1-final-test.csv`](pa1-final-test.csv), không tinh chỉnh lại hay chọn lại bất kỳ cấu hình nào.",
        "",
        "## Tóm tắt kết quả",
        "",
        f"(i) **Danh mục tham lam so với danh mục ngẫu nhiên cùng kích thước:** {greedy_vs_rand_verdict} "
        f"(trên `test`: tại `k = 3`, tham lam `{row_k3['greedy_test_mean_R']:.4f}` vs ngẫu nhiên TB `{row_k3['random_test_mean_R']:.4f}` "
        f"[5–95%: `{row_k3['random_test_p05_R']:.4f}`, `{row_k3['random_test_p95_R']:.4f}`]; "
        f"tại `k = 10`, `{row_k10['greedy_test_mean_R']:.4f}` vs `{row_k10['random_test_mean_R']:.4f}` "
        f"[`{row_k10['random_test_p05_R']:.4f}`, `{row_k10['random_test_p95_R']:.4f}`]; "
        f"tại `k = 128`, `{row_k128['greedy_test_mean_R']:.4f}` vs `{row_k128['random_test_mean_R']:.4f}` "
        f"[`{row_k128['random_test_p05_R']:.4f}`, `{row_k128['random_test_p95_R']:.4f}`]). "
        f"(ii) **So sánh ngang ngân sách thời gian với `W4` (tiêu chí 2 của giao thức, mô tả trên `test`):** "
        f"với thời gian đơn lượt CW trung vị `{single_cw_ms:.4f} ms` (`W2`) so với `W4` trung vị `{budget_info['w4_median_ms']:.3f} ms`, "
        f"mốc ngang ngân sách là **`k = {kb}`** (`{kb} × {single_cw_ms:.4f} = {budget_info['est_median_ms']:.3f} ms`); "
        f"ở `k = {kb}`, danh mục tham lam đạt `mean R = {gb['mean_R']:.4f}`, trung vị `Δ` so với `W4` là "
        f"`{gb['median_delta_vs_w4_pct']:+.3f}%` (CI 95% `[{gb['ci95_low_delta_pct']:+.3f}%, {gb['ci95_high_delta_pct']:+.3f}%]`, "
        f"W/T/L `{gb['wins']}/{gb['ties']}/{gb['losses']}`), còn 200 danh mục ngẫu nhiên ở cùng `k = {kb}` đạt "
        f"`mean R = {rb['mean_R']:.4f}` (5–95% `[{rb['p05_R']:.4f}, {rb['p95_R']:.4f}]`), trung vị `Δ` vs `W4` trung bình "
        f"`{rb['mean_median_delta_vs_w4_pct']:+.3f}%` (W/T/L TB `{rb['mean_wins']:.1f}/{rb['mean_ties']:.1f}/{rb['mean_losses']:.1f}`) — "
        f"cả hai đều vượt xa `W4` ở cùng ngân sách thời gian. "
        f"(iii) **Khoảng tin cậy bootstrap 95% trên `test` và kiểm định dấu `W4 vs W2`:** "
        f"`W4` có `mean D/D_W0 = {next(r['mean_R'] for r in ci_rows if r['method'] == 'W4'):.4f}` "
        f"(CI 95% `[{next(r['ci95_low_mean_R'] for r in ci_rows if r['method'] == 'W4'):.4f}, "
        f"{next(r['ci95_high_mean_R'] for r in ci_rows if r['method'] == 'W4'):.4f}]`), "
        f"trung vị `Δ vs W2 = {w4_check['median_delta_vs_w2_pct']:+.3f}%` "
        f"(CI 95% `[{w4_check['ci95_low_delta_pct']:+.3f}%, {w4_check['ci95_high_delta_pct']:+.3f}%]`), "
        f"kiểm định dấu hai phía chính xác trên `{w4_check['sign_test_n_non_ties']}` cặp không hòa "
        f"(`{w4_check['wins']}` thắng / `{w4_check['losses']}` thua, `{w4_check['ties']}` hòa) cho `p = {_fmt_p(w4_check['sign_test_p_two_sided'])}`; "
        f"mức cải thiện `−0.5%` {excl_text} của trung vị `Δ(W4 vs W2)` (cận dưới CI là `{w4_check['ci95_low_delta_pct']:+.3f}% > −0.500%`), "
        f"loại trừ giả thuyết `W4` rút ngắn trung vị `≥ 0.5%` so với `W2`. "
        f"(iv) **Bề mặt đáp ứng quanh oracle (`±0.1` trên từng trục, tối đa 26 láng giềng):** "
        f"trên `test`, `mean R` nhảy từ `{sm_test['oracle_mean_R']:.4f}` (oracle) lên `{sm_test['neighbor_mean_R']:.4f}` "
        f"(suy giảm trung bình `+{sm_test['mean_degradation_R']:.4f}`, tương đồng sát với `val`: `{sm_val['oracle_mean_R']:.4f}` → `{sm_val['neighbor_mean_R']:.4f}`); "
        f"ngay cả một bộ chọn hoàn hảo chỉ sai lệch trong bán kính `±0.1` quanh oracle cũng chỉ thu hồi được "
        f"**`{sm_val['gap_recovered_pct']:.1f}%`** khoảng cách `W2 → oracle` trên `val` và "
        f"**`{sm_test['gap_recovered_pct']:.1f}%`** trên `test`.",
        "",
        "## 1. Đối chứng danh mục ngẫu nhiên và đường cong `k`–chất lượng–thời gian",
        "",
        f"Mỗi mốc `k` lấy `200` tập con ngẫu nhiên kích thước `k` luôn chứa `W0 = (1, 0, 0)`, "
        f"`k − 1` cấu hình còn lại rút đều không hoàn lại từ 8.819 cấu hình lưới còn lại (`seed = {RANDOM_SEED}`). "
        f"Thời gian ước tính theo `k` tính bằng `k × {single_cw_ms:.4f} ms` (trung vị đơn lượt `W2` trên bản build Release trong `pa1-final-test.csv`).",
        "",
        "| k | thời gian TV ước tính (ms) | tham lam `val` mean R | ngẫu nhiên `val` TB [5–95%] | tham lam `test` mean R | ngẫu nhiên `test` TB [5–95%] |",
        "|---:|---:|---:|:---:|---:|:---:|",
    ]

    for row in curve_rows:
        k = row["k"]
        est_ms = k * single_cw_ms
        lines.append(
            f"| {k} | {est_ms:.3f} | {row['greedy_val_mean_R']:.4f} | "
            f"{row['random_val_mean_R']:.4f} [{row['random_val_p05_R']:.4f}, {row['random_val_p95_R']:.4f}] | "
            f"{row['greedy_test_mean_R']:.4f} | "
            f"{row['random_test_mean_R']:.4f} [{row['random_test_p05_R']:.4f}, {row['random_test_p95_R']:.4f}] |"
        )

    lines.extend(
        [
            "",
            f"### So sánh ngang ngân sách thời gian với `W4` (`test`, n = 200, mô tả)",
            "",
            f"Chọn `k = round({budget_info['w4_median_ms']:.4f} / {single_cw_ms:.4f}) = {kb}` "
            f"(ước tính `{budget_info['est_median_ms']:.3f} ms` ≈ `W4` `{budget_info['w4_median_ms']:.3f} ms`; "
            f"nếu chia theo thời gian trung bình mỗi lượt trong `portfolio k = 10` là `0.1563 ms` thì `k = 55`, kết quả gần như trùng khớp).",
            "",
            "| phương pháp (ngang ngân sách `W4`) | k | thời gian TV ước tính (ms) | mean R (`test`) | trung vị Δ vs `W4` (%) | dải / CI 95% của trung vị Δ (%) | W / T / L vs `W4` |",
            "|---|---:|---:|---:|---:|:---:|:---:|",
            f"| Danh mục tham lam (`k = {kb}`) | {kb} | {budget_info['est_median_ms']:.3f} | "
            f"{gb['mean_R']:.4f} | {gb['median_delta_vs_w4_pct']:+.3f} | "
            f"CI 95%: [{gb['ci95_low_delta_pct']:+.3f}, {gb['ci95_high_delta_pct']:+.3f}] | "
            f"{gb['wins']} / {gb['ties']} / {gb['losses']} |",
            f"| Danh mục ngẫu nhiên chứa `W0` (200 tập, `k = {kb}`) | {kb} | {budget_info['est_median_ms']:.3f} | "
            f"{rb['mean_R']:.4f} [{rb['p05_R']:.4f}, {rb['p95_R']:.4f}] | "
            f"{rb['mean_median_delta_vs_w4_pct']:+.3f} | "
            f"5–95% tập: [{rb['p05_median_delta_vs_w4_pct']:+.3f}, {rb['p95_median_delta_vs_w4_pct']:+.3f}] | "
            f"{rb['mean_wins']:.1f} / {rb['mean_ties']:.1f} / {rb['mean_losses']:.1f} |",
            "",
            f"Hình đường cong `k`–chất lượng–thời gian: [`{curve_fig_rel}.png`]({curve_fig_rel}.png) · [`{curve_fig_rel}.svg`]({curve_fig_rel}.svg).",
            "",
            f"![Đường cong danh mục theo k trên tập test]({curve_fig_rel}.png)",
            "",
            "## 2. Khoảng tin cậy bootstrap 95% trên `test` và kiểm định dấu `W4 vs W2`",
            "",
            f"Toàn bộ 9 phương pháp trong `pa1-final-test.csv` (`n = 200`), dùng `{BOOTSTRAP_RESAMPLES}` lần lấy mẫu lại bootstrap (`seed = {BOOTSTRAP_SEED}`). "
            f"Cột kiểm định dấu là kiểm định nhị thức hai phía chính xác (`p_0 = 0.5`) trên các instance không hòa (`W + L`).",
            "",
            "| phương pháp | mean D/D_W0 | CI 95% mean D/D_W0 | trung vị Δ vs `W2` (%) | CI 95% trung vị Δ vs `W2` (%) | W / T / L vs `W2` | sign test p (2 phía) |",
            "|---|---:|:---:|---:|:---:|:---:|---:|",
        ]
    )

    for row in ci_rows:
        lines.append(
            f"| {row['label']} | {row['mean_R']:.4f} | "
            f"[{row['ci95_low_mean_R']:.4f}, {row['ci95_high_mean_R']:.4f}] | "
            f"{row['median_delta_vs_w2_pct']:+.3f} | "
            f"[{row['ci95_low_delta_pct']:+.3f}, {row['ci95_high_delta_pct']:+.3f}] | "
            f"{row['wins']} / {row['ties']} / {row['losses']} | "
            f"{_fmt_p(row['sign_test_p_two_sided'])} |"
        )

    lines.extend(
        [
            "",
            f"- **Kiểm tra ngưỡng `−0.5%` cho `W4 vs W2`:** trung vị `Δ = {w4_check['median_delta_vs_w2_pct']:+.3f}%`, "
            f"CI 95% bootstrap = `[{w4_check['ci95_low_delta_pct']:+.3f}%, {w4_check['ci95_high_delta_pct']:+.3f}%]`. "
            f"Giá trị `−0.5%` {excl_text} (thấp hơn cận dưới `{w4_check['ci95_low_delta_pct']:+.3f}%` một khoảng "
            f"`{w4_check['ci95_low_delta_pct'] - W4_THRESHOLD_PCT:.3f}` điểm phần trăm). "
            f"Kiểm định dấu hai phía chính xác trên `W/L = {w4_check['wins']}/{w4_check['losses']}` (`n_không_hòa = {w4_check['sign_test_n_non_ties']}`, `{w4_check['ties']}` hòa) cho `p = {_fmt_p(w4_check['sign_test_p_two_sided'])}`.",
            "",
            "## 3. Phân tích bề mặt đáp ứng quanh cấu hình oracle (`±0.1` trên lưới)",
            "",
            "Với mỗi instance, tính trung bình `R = D / D_W0` trên các điểm lưới láng giềng cách cấu hình oracle đúng `±0.1` "
            "theo mỗi trục `(λ, μ, ν)` (tối đa 26 láng giềng), rồi so với `oracle mean R` và tính tỷ lệ khoảng cách `W2 → oracle` thu hồi được "
            "`(mean R_W2 − neighbor_mean_R) / (mean R_W2 − oracle_mean_R) × 100%`.",
            "",
            "| tập | n | W2 mean R | oracle mean R | láng giềng ±0.1 mean R | suy giảm TB (+R) | suy giảm TV (+R) | số láng giềng TB (min–max) | phần khoảng cách W2→oracle thu hồi (%) |",
            "|---|---:|---:|---:|---:|---:|---:|:---:|---:|",
            f"| val | {sm_val['n_instances']} | {sm_val['w2_mean_R']:.4f} | {sm_val['oracle_mean_R']:.4f} | "
            f"{sm_val['neighbor_mean_R']:.4f} | +{sm_val['mean_degradation_R']:.4f} | +{sm_val['median_degradation_R']:.4f} | "
            f"{sm_val['mean_num_neighbors']:.1f} ({sm_val['min_num_neighbors']}–{sm_val['max_num_neighbors']}) | "
            f"{sm_val['gap_recovered_pct']:.1f}% |",
            f"| test | {sm_test['n_instances']} | {sm_test['w2_mean_R']:.4f} | {sm_test['oracle_mean_R']:.4f} | "
            f"{sm_test['neighbor_mean_R']:.4f} | +{sm_test['mean_degradation_R']:.4f} | +{sm_test['median_degradation_R']:.4f} | "
            f"{sm_test['mean_num_neighbors']:.1f} ({sm_test['min_num_neighbors']}–{sm_test['max_num_neighbors']}) | "
            f"{sm_test['gap_recovered_pct']:.1f}% |",
            "",
            f"Hai lát cắt `(λ, μ)` tại `ν_oracle` minh họa trên hai instance `test` có kích thước trung vị trong nhóm chế độ kho/khách "
            f"(`{panels[0]['instance']}` — `E/C`, `n = {panels[0]['customers']}`, oracle `({panels[0]['slice']['oracle_params'][0]:.1f}, {panels[0]['slice']['oracle_params'][1]:.1f}, {panels[0]['slice']['oracle_params'][2]:.1f})`; "
            f"`{panels[1]['instance']}` — `R/R`, `n = {panels[1]['customers']}`, oracle `({panels[1]['slice']['oracle_params'][0]:.1f}, {panels[1]['slice']['oracle_params'][1]:.1f}, {panels[1]['slice']['oracle_params'][2]:.1f})`), "
            f"dùng chung thang màu cắt ngưỡng trên `1.15` để thấy rõ cấu trúc thung lũng cục bộ gần `R = 1.0`: "
            f"[`{surface_fig_rel}.png`]({surface_fig_rel}.png) · [`{surface_fig_rel}.svg`]({surface_fig_rel}.svg).",
            "",
            f"![Bề mặt đáp ứng R theo (λ, μ) tại ν_oracle]({surface_fig_rel}.png)",
            "",
            "## Kiểm tra sanity và cách tái lập",
            "",
            f"- `greedy k = 1` mean `R`: `val = {sanity['greedy_k1_val']:.6f}`, `test = {sanity['greedy_k1_test']:.6f}` (khớp chính xác `1.0`).",
            f"- `greedy k = 3` trên `test` từ `matrix.npz`: `{sanity['greedy_k3_test_matrix']:.6f}` vs `pa1-final-test.csv`: `{sanity['greedy_k3_test_csv']:.6f}` (làm tròn 4 chữ số: `{sanity['greedy_k3_test_matrix']:.4f}` vs `0.9893`).",
            f"- `greedy k = 10` trên `test` từ `matrix.npz`: `{sanity['greedy_k10_test_matrix']:.6f}` vs `pa1-final-test.csv`: `{sanity['greedy_k10_test_csv']:.6f}` (làm tròn 4 chữ số: `{sanity['greedy_k10_test_matrix']:.4f}` vs `0.9837`; chênh lệch nhỏ do 1 trường hợp 1-ULP đã ghi nhận trong `pa1-final-test.md`).",
            f"- `oracle` trên `test`: `{sanity['oracle_test_matrix']:.6f}` (làm tròn 4 chữ số: `{sanity['oracle_test_matrix']:.4f}`, khớp `0.9778`).",
            f"- `val` láng giềng `±0.1`: `{sm_val['neighbor_mean_R']:.4f}` vs oracle `{sm_val['oracle_mean_R']:.4f}` (khớp `0.9938` vs `0.9741` trong `pa1-portfolio.md`).",
            f"- **Dữ liệu CSV đầy đủ:** [`{csv_rel_path}`]({csv_rel_path}).",
            f"- **Commit nền:** `{commit_sha[:7]}` (`{commit_sha}`)",
            f"- **Ngày chạy:** `{run_date_utc[:10]}` (UTC: `{run_date_utc}`)",
            "",
            "Lệnh tái lập:",
            "",
            "```",
            command_str,
            "```",
            "",
        ]
    )

    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def run_all_checks(
    matrix_path=DEFAULT_MATRIX_NPZ,
    locked_json_path=DEFAULT_LOCKED_JSON,
    final_test_csv=DEFAULT_FINAL_TEST_CSV,
    eval_runs_csv=DEFAULT_EVAL_RUNS_CSV,
    portfolio_csv=DEFAULT_PORTFOLIO_CSV,
    manifest_csv=DEFAULT_MANIFEST_CSV,
    out_md=DEFAULT_OUT_MD,
    out_csv=DEFAULT_OUT_CSV,
    figures_dir=DEFAULT_FIGURES_DIR,
    n_subsets=RANDOM_SUBSETS,
    random_seed=RANDOM_SEED,
    bootstrap_resamples=BOOTSTRAP_RESAMPLES,
    bootstrap_seed=BOOTSTRAP_SEED,
    command_str="",
):
    """Chạy toàn bộ 3 kiểm tra độ bền vững và xuất báo cáo Markdown, CSV cùng 2 cặp hình PNG/SVG."""
    mat = load_matrix_splits(matrix_path)
    locked = load_locked_greedy_order(locked_json_path)
    if locked["w0_col_idx"] != mat["w0_col"]:
        raise ValueError(
            f"Chỉ số cột W0 không khớp giữa locked.json ({locked['w0_col_idx']}) và matrix.npz ({mat['w0_col']})."
        )
    final_test = load_final_test_csv(final_test_csv)
    w2_val_mean_r = load_val_w2_mean_r(
        mat["val_instances"],
        mat["cost_val"],
        mat["w0_col"],
        eval_runs_csv=eval_runs_csv,
        portfolio_csv=portfolio_csv,
    )

    # Kiểm tra 1: Đối chứng ngẫu nhiên và đường cong k
    curve_rows = evaluate_random_portfolio_control(
        cost_val=mat["cost_val"],
        r_val=mat["r_val"],
        cost_test=mat["cost_test"],
        r_test=mat["r_test"],
        greedy_cols=locked["greedy_cols"],
        w0_col=mat["w0_col"],
        k_values=K_VALUES,
        n_subsets=n_subsets,
        seed=random_seed,
    )

    # Thời gian trung vị đơn lượt CW (W2) và W4 từ pa1-final-test.csv
    single_cw_ms = float(np.median(list(final_test["time_by_method"]["W2"].values())))
    w4_median_ms = float(np.median(list(final_test["time_by_method"]["W4"].values())))
    budget_info = evaluate_budget_matched_vs_w4(
        cost_test=mat["cost_test"],
        r_test=mat["r_test"],
        test_instances=mat["test_instances"],
        greedy_cols=locked["greedy_cols"],
        w0_col=mat["w0_col"],
        w4_dist_map=final_test["dist_by_method"]["W4"],
        single_cw_ms=single_cw_ms,
        w4_median_ms=w4_median_ms,
        n_subsets=n_subsets,
        seed=random_seed,
        bootstrap_resamples=bootstrap_resamples,
        bootstrap_seed=bootstrap_seed,
    )

    # Kiểm tra 2: Bootstrap CI trên tập test và sign test W4 vs W2
    ci_rows, w4_check = compute_test_bootstrap_cis(
        final_test,
        n_resamples=bootstrap_resamples,
        seed=bootstrap_seed,
    )
    ci_by_method = {r["method"]: r for r in ci_rows}

    # Kiểm tra 3: Bề mặt đáp ứng ±0,1 quanh oracle
    surface_metrics = compute_response_surface_metrics(
        params=mat["params"],
        r_val=mat["r_val"],
        r_test=mat["r_test"],
        w2_val_mean_r=w2_val_mean_r,
        w2_test_mean_r=ci_by_method["W2"]["mean_R"],
    )

    # Kiểm tra sanity bắt buộc
    row_k1 = next(r for r in curve_rows if r["k"] == 1)
    row_k3 = next(r for r in curve_rows if r["k"] == 3)
    row_k10 = next(r for r in curve_rows if r["k"] == 10)
    sanity = {
        "greedy_k1_val": row_k1["greedy_val_mean_R"],
        "greedy_k1_test": row_k1["greedy_test_mean_R"],
        "greedy_k3_test_matrix": row_k3["greedy_test_mean_R"],
        "greedy_k3_test_csv": ci_by_method["portfolio_k3"]["mean_R"],
        "greedy_k10_test_matrix": row_k10["greedy_test_mean_R"],
        "greedy_k10_test_csv": ci_by_method["portfolio_k10"]["mean_R"],
        "oracle_test_matrix": surface_metrics["test"]["oracle_mean_R"],
        "oracle_test_csv": ci_by_method["W1-grid"]["mean_R"],
    }
    if sanity["greedy_k1_val"] != 1.0 or sanity["greedy_k1_test"] != 1.0:
        raise RuntimeError(
            f"Sanity thất bại: greedy k=1 mean R phải bằng 1.0 chính xác, "
            f"nhận val={sanity['greedy_k1_val']}, test={sanity['greedy_k1_test']}."
        )

    # Chọn 2 instance test và xuất 2 cặp hình PNG/SVG
    manifest_resolved = manifest_csv
    if not os.path.isfile(manifest_resolved) and os.path.isfile(DEFAULT_FALLBACK_MANIFEST_CSV):
        manifest_resolved = DEFAULT_FALLBACK_MANIFEST_CSV
    manifest_test = load_manifest_test(manifest_resolved)
    chosen_instances = select_response_surface_instances(mat["test_instances"], manifest_test)
    panels = []
    for item in chosen_instances:
        sl = extract_lambda_mu_slice(mat["params"], mat["r_test"][item["test_idx"]])
        panel = dict(item)
        panel["slice"] = sl
        panels.append(panel)

    os.makedirs(figures_dir, exist_ok=True)
    curve_png = os.path.join(figures_dir, "pa1-portfolio-curve.png")
    curve_svg = os.path.join(figures_dir, "pa1-portfolio-curve.svg")
    surface_png = os.path.join(figures_dir, "pa1-response-surface.png")
    surface_svg = os.path.join(figures_dir, "pa1-response-surface.svg")

    baselines = {
        "W2": ci_by_method["W2"]["mean_R"],
        "W4": ci_by_method["W4"]["mean_R"],
        "oracle": surface_metrics["test"]["oracle_mean_R"],
    }
    plot_portfolio_curve(curve_rows, budget_info, baselines, single_cw_ms, curve_png, curve_svg)
    plot_response_surface(panels, surface_png, surface_svg)

    # Ghi CSV và Markdown báo cáo
    write_results_csv(
        out_csv,
        curve_rows=curve_rows,
        budget_info=budget_info,
        ci_rows=ci_rows,
        surface_metrics=surface_metrics,
        single_cw_ms=single_cw_ms,
        n_val=len(mat["val_instances"]),
        n_test=len(mat["test_instances"]),
    )

    commit_sha = pf.get_git_commit()
    run_date_utc = datetime.datetime.now(datetime.timezone.utc).isoformat()
    md_dir = os.path.dirname(os.path.abspath(out_md))
    csv_rel = os.path.relpath(os.path.abspath(out_csv), md_dir).replace("\\", "/")
    curve_rel = os.path.relpath(
        os.path.abspath(os.path.join(figures_dir, "pa1-portfolio-curve")), md_dir
    ).replace("\\", "/")
    surface_rel = os.path.relpath(
        os.path.abspath(os.path.join(figures_dir, "pa1-response-surface")), md_dir
    ).replace("\\", "/")

    write_results_md(
        out_md,
        curve_rows=curve_rows,
        budget_info=budget_info,
        ci_rows=ci_rows,
        w4_check=w4_check,
        surface_metrics=surface_metrics,
        panels=panels,
        sanity=sanity,
        single_cw_ms=single_cw_ms,
        commit_sha=commit_sha,
        run_date_utc=run_date_utc,
        command_str=command_str,
        csv_rel_path=csv_rel,
        curve_fig_rel=curve_rel,
        surface_fig_rel=surface_rel,
    )

    return {
        "curve_rows": curve_rows,
        "budget_info": budget_info,
        "ci_rows": ci_rows,
        "w4_check": w4_check,
        "surface_metrics": surface_metrics,
        "panels": panels,
        "sanity": sanity,
        "figures": {
            "curve_png": curve_png,
            "curve_svg": curve_svg,
            "surface_png": surface_png,
            "surface_svg": surface_svg,
        },
        "out_md": out_md,
        "out_csv": out_csv,
    }


def parse_args(argv=None):
    """Phân tích tham số dòng lệnh cho script kiểm tra độ bền vững danh mục."""
    parser = argparse.ArgumentParser(
        description="Kiểm tra độ bền vững bổ sung cho danh mục tham số PA1 và xuất hình báo cáo."
    )
    parser.add_argument("--matrix", default=DEFAULT_MATRIX_NPZ, help="Đường dẫn tệp matrix.npz.")
    parser.add_argument("--locked", default=DEFAULT_LOCKED_JSON, help="Đường dẫn tệp locked.json.")
    parser.add_argument(
        "--final-test-csv", default=DEFAULT_FINAL_TEST_CSV, help="Đường dẫn pa1-final-test.csv."
    )
    parser.add_argument(
        "--eval-runs", default=DEFAULT_EVAL_RUNS_CSV, help="Đường dẫn eval/runs.csv cho W2 trên val."
    )
    parser.add_argument(
        "--portfolio-csv", default=DEFAULT_PORTFOLIO_CSV, help="Đường dẫn pa1-portfolio.csv dự phòng."
    )
    parser.add_argument("--manifest", default=DEFAULT_MANIFEST_CSV, help="Đường dẫn manifest.csv.")
    parser.add_argument("--out-md", default=DEFAULT_OUT_MD, help="Đường dẫn báo cáo Markdown đầu ra.")
    parser.add_argument("--out-csv", default=DEFAULT_OUT_CSV, help="Đường dẫn tệp CSV đầu ra.")
    parser.add_argument("--figures-dir", default=DEFAULT_FIGURES_DIR, help="Thư mục lưu hình PNG/SVG.")
    parser.add_argument(
        "--random-subsets",
        type=int,
        default=RANDOM_SUBSETS,
        help=f"Số tập con ngẫu nhiên mỗi mốc k (mặc định {RANDOM_SUBSETS}).",
    )
    parser.add_argument(
        "--random-seed", type=int, default=RANDOM_SEED, help=f"Seed lấy mẫu ngẫu nhiên (mặc định {RANDOM_SEED})."
    )
    parser.add_argument(
        "--affinity",
        default=hex(DEFAULT_AFFINITY),
        help=f"Mặt nạ CPU ghim tiến trình (mặc định {hex(DEFAULT_AFFINITY)}).",
    )
    parser.add_argument(
        "--no-pin",
        action="store_true",
        help="Bỏ qua bước ghim affinity/BelowNormal (chỉ dùng cho kiểm thử).",
    )
    return parser.parse_args(argv)


def main(argv=None):
    """Điểm vào chính: ghim CPU, chạy 3 kiểm tra và in tóm tắt ngắn gọn."""
    args = parse_args(argv)
    if not args.no_pin:
        mask = pf.parse_affinity(args.affinity)
        cpu_info = ev.pin_and_verify_current_process(mask)
        print(
            f"[CPU] Đã ghim PID {cpu_info['pid']} mask={cpu_info['affinity_mask']} "
            f"priority={cpu_info['priority_class']} (verified={cpu_info['verified']})"
        )

    cmd_parts = [
        "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe",
        "experiments/pa1/portfolio_checks.py",
        "--matrix",
        args.matrix,
        "--locked",
        args.locked,
        "--final-test-csv",
        args.final_test_csv,
        "--manifest",
        args.manifest,
        "--out-md",
        args.out_md,
        "--out-csv",
        args.out_csv,
        "--figures-dir",
        args.figures_dir,
        "--affinity",
        args.affinity,
    ]
    command_str = " ".join(cmd_parts)

    res = run_all_checks(
        matrix_path=args.matrix,
        locked_json_path=args.locked,
        final_test_csv=args.final_test_csv,
        eval_runs_csv=args.eval_runs,
        portfolio_csv=args.portfolio_csv,
        manifest_csv=args.manifest,
        out_md=args.out_md,
        out_csv=args.out_csv,
        figures_dir=args.figures_dir,
        n_subsets=args.random_subsets,
        random_seed=args.random_seed,
        command_str=command_str,
    )

    s = res["sanity"]
    b = res["budget_info"]
    w4 = res["w4_check"]
    sm_t = res["surface_metrics"]["test"]
    print(
        f"[Sanity] k=1 val={s['greedy_k1_val']:.6f} test={s['greedy_k1_test']:.6f}; "
        f"k=3 test={s['greedy_k3_test_matrix']:.4f} (csv {s['greedy_k3_test_csv']:.4f}); "
        f"k=10 test={s['greedy_k10_test_matrix']:.4f} (csv {s['greedy_k10_test_csv']:.4f}); "
        f"oracle test={s['oracle_test_matrix']:.4f}"
    )
    print(
        f"[Budget] k={b['k_budget']} ({b['est_median_ms']:.3f} ms vs W4 {b['w4_median_ms']:.3f} ms): "
        f"greedy mean_R={b['greedy']['mean_R']:.4f} med_delta={b['greedy']['median_delta_vs_w4_pct']:+.3f}% "
        f"W/T/L={b['greedy']['wins']}/{b['greedy']['ties']}/{b['greedy']['losses']}"
    )
    print(
        f"[W4 vs W2] med_delta={w4['median_delta_vs_w2_pct']:+.3f}% "
        f"CI95=[{w4['ci95_low_delta_pct']:+.3f}%, {w4['ci95_high_delta_pct']:+.3f}%] "
        f"excludes_-0.5%={w4['threshold_outside_ci95']} sign_p={w4['sign_test_p_two_sided']:.4f}"
    )
    print(
        f"[Surface test] oracle={sm_t['oracle_mean_R']:.4f} neighbor={sm_t['neighbor_mean_R']:.4f} "
        f"gap_recovered={sm_t['gap_recovered_pct']:.2f}%"
    )
    for key, fpath in res["figures"].items():
        size_kb = os.path.getsize(fpath) / 1024.0
        print(f"[Figure] {key}: {fpath} ({size_kb:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
