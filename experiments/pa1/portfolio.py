#!/usr/bin/env python3
"""Xây dựng và đánh giá danh mục tĩnh (static portfolio) và bộ chọn cấu hình theo instance trên lưới W1 (PA1).

Chỉ sử dụng tập train và tập val từ ma trận chi phí đã tính sẵn; mọi hàng không thuộc
train/val được loại bỏ ngay sau khi đọc ma trận và không bao giờ được dùng cho bất kỳ chỉ số nào.
"""

import os

# Giới hạn số luồng thư viện toán học trước khi nhập numpy/sklearn để tôn trọng chính sách CPU.
if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    os.environ.setdefault("MKL_NUM_THREADS", "1")
    os.environ.setdefault("NUMEXPR_NUM_THREADS", "1")

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import datetime
import json
import math
import pickle
import subprocess
import sys
import time

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.model_selection import KFold
from sklearn.neighbors import KNeighborsRegressor

# Hỗ trợ nhập các mô-đun cùng thư mục experiments/pa1 khi chạy trực tiếp hoặc qua unittest.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import evaluate as ev  # noqa: E402
import features as feat_mod  # noqa: E402

ALLOWED_SPLITS = ("train", "val")
DEFAULT_AFFINITY = 0x540
MAX_JOBS = 3
MAX_PORTFOLIO_K = 128
PORTFOLIO_K_GRID = (16, 32, 64, 128)
KNN_K_GRID = (1, 3, 5, 10, 20, 40)
KNN_WEIGHTS_GRID = ("uniform", "distance")
HGBR_DEPTH_GRID = (2, 3)
HGBR_ITER_GRID = (100, 200)
CV_FOLDS = 5
CV_SEED = 0
RANDOM_TRANSFER_SEEDS = 20
GRID_STEP = 0.1

INSTANCE_FEATURE_NAMES = (
    "n",
    "total_demand_over_Q",
    "mean_q_over_Q",
    "cv_q_over_Q",
    "dbar_over_sqrt_area",
    "cv_d0",
    "depot_offset_over_sqrt_area",
    "mean_nn1_over_dbar",
    "mean_nn5_over_dbar",
    "frac_within_half_dbar",
    "clustering_index",
)


def parse_affinity(raw):
    """Chuyển chuỗi mặt nạ CPU (thập lục phân hoặc thập phân) sang số nguyên dương."""
    val = int(str(raw), 0)
    if val <= 0:
        raise ValueError(f"Mặt nạ CPU phải dương: {raw}")
    return val


def get_git_commit(cwd=None):
    """Lấy mã băm commit git hiện tại (trả về 'unknown' nếu không gọi được git)."""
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


def find_w0_column(params, tol=1e-9):
    """Tìm chỉ số cột duy nhất ứng với W0 = (1, 0, 0) trong mảng params (M, 3)."""
    p = np.asarray(params, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] != 3:
        raise ValueError(f"params phải có dạng (M, 3), nhận {p.shape}")
    matches = np.where(
        np.isclose(p[:, 0], 1.0, atol=tol)
        & np.isclose(p[:, 1], 0.0, atol=tol)
        & np.isclose(p[:, 2], 0.0, atol=tol)
    )[0]
    if matches.size != 1:
        raise ValueError(f"Cần đúng 1 cột W0=(1,0,0) trong lưới, tìm thấy {matches.tolist()}")
    return int(matches[0])


def load_matrix_train_val(matrix_path):
    """Đọc ma trận chi phí .npz và loại bỏ ngay mọi hàng ngoài train/val."""
    with np.load(matrix_path, allow_pickle=False) as data:
        raw_splits = np.asarray(data["splits"], dtype=str)
        keep_mask = (raw_splits == "train") | (raw_splits == "val")
        kept_splits = raw_splits[keep_mask]
        kept_instances = np.asarray(data["instances"], dtype=str)[keep_mask]
        kept_cost = np.asarray(data["cost"], dtype=np.int64)[keep_mask]
        params = np.asarray(data["params"], dtype=np.float64).copy()

    train_mask = kept_splits == "train"
    val_mask = kept_splits == "val"
    if not np.any(train_mask) or not np.any(val_mask):
        raise ValueError("Ma trận phải chứa cả hàng train và hàng val.")

    w0_col = find_w0_column(params)
    cost_train = kept_cost[train_mask]
    cost_val = kept_cost[val_mask]
    w0_train = cost_train[:, w0_col]
    w0_val = cost_val[:, w0_col]
    if np.any(w0_train <= 0) or np.any(w0_val <= 0):
        raise ValueError("Chi phí W0 phải dương trên mọi instance train và val.")

    r_train = cost_train.astype(np.float64) / w0_train[:, None].astype(np.float64)
    r_val = cost_val.astype(np.float64) / w0_val[:, None].astype(np.float64)

    return {
        "params": params,
        "w0_col": w0_col,
        "train_instances": kept_instances[train_mask].tolist(),
        "val_instances": kept_instances[val_mask].tolist(),
        "cost_train": cost_train,
        "cost_val": cost_val,
        "r_train": r_train,
        "r_val": r_val,
    }


def load_val_eval_runs(csv_path, allowed_methods=None):
    """Đọc khoảng cách hợp lệ (status=ok) trên tập val từ tệp runs.csv (bỏ qua mọi split khác)."""
    if not csv_path or not os.path.isfile(csv_path):
        return {}
    latest = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("split") or "").strip() != "val":
                continue
            method = (row.get("method") or "").strip()
            inst = (row.get("instance") or "").strip()
            if not inst or not method:
                continue
            if allowed_methods is not None and method not in allowed_methods:
                continue
            latest[(method, inst)] = row

    by_method = {}
    for (method, inst), row in latest.items():
        if (row.get("status") or "").strip() != "ok":
            continue
        val = float(row["total_distance"])
        if not math.isfinite(val) or val <= 0:
            continue
        by_method.setdefault(method, {})[inst] = val
    return by_method


def load_manifest_train_val(manifest_path):
    """Đọc bảng manifest chỉ cho hai tập train và val."""
    rows = {"train": {}, "val": {}}
    with open(manifest_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            split = (row.get("split") or "").strip()
            if split not in ALLOWED_SPLITS:
                continue
            inst = (row.get("instance") or "").strip()
            if not inst:
                continue
            rows[split][inst] = {
                "depot_mode": (row["depot_mode"] or "").strip(),
                "customer_mode": (row["customer_mode"] or "").strip(),
                "r": float(row["r"]),
            }
    return rows


def extract_instance_scalar_features(instance):
    """Tính 11 đặc trưng mức instance hoàn toàn từ tệp .vrp (mọi đặc trưng đều không thứ nguyên trừ n).

    Danh sách 11 đặc trưng:
    1. n: số lượng khách hàng.
    2. total_demand_over_Q: tổng nhu cầu chia sức chứa Q.
    3. mean_q_over_Q: trung bình q_i / Q.
    4. cv_q_over_Q: hệ số biến thiên std(q_i) / mean(q_i).
    5. dbar_over_sqrt_area: dbar / sqrt(diện tích hộp bao khách hàng).
    6. cv_d0: hệ số biến thiên std(d0i) / dbar.
    7. depot_offset_over_sqrt_area: khoảng cách từ kho tới trọng tâm khách hàng chia sqrt(diện tích).
    8. mean_nn1_over_dbar: trung bình khoảng cách láng giềng gần nhất (1-NN) giữa các khách chia dbar.
    9. mean_nn5_over_dbar: trung bình khoảng cách láng giềng thứ 5 (hoặc min(5, n-1)) chia dbar.
    10. frac_within_half_dbar: tỷ lệ khách hàng nằm trong bán kính 0.5 * dbar tính từ kho.
    11. clustering_index: chỉ số gom cụm mean_nn1 / (0.5 * sqrt(diện tích / n)).
    """
    n = instance.num_customers
    if n < 2:
        raise ValueError(f"Instance phải có ít nhất 2 khách hàng: {instance.name} (n={n})")

    dist = feat_mod.compute_distance_matrix(instance.coords)
    d0 = dist[0, 1:].astype(np.float64)
    dbar = float(np.mean(d0))
    if not math.isfinite(dbar) or dbar <= 0.0:
        raise ValueError(f"dbar phải dương cho {instance.name}: {dbar}")

    q = instance.demands[1:].astype(np.float64)
    cap = float(instance.capacity)
    q_norm = q / cap
    total_demand_over_q = float(np.sum(q_norm))
    mean_q_over_q = float(np.mean(q_norm))
    cv_q_over_q = float(np.std(q_norm) / mean_q_over_q) if mean_q_over_q > 0.0 else 0.0

    cust_coords = instance.coords[1:].astype(np.float64)
    depot_xy = instance.coords[0].astype(np.float64)
    spans = np.ptp(cust_coords, axis=0)
    area = float(spans[0] * spans[1])
    if area <= 0.0:
        all_spans = np.ptp(instance.coords.astype(np.float64), axis=0)
        area = float(all_spans[0] * all_spans[1])
    if area <= 0.0:
        # Phòng vệ cho trường hợp tọa độ thẳng hàng trong dữ liệu kiểm thử tổng hợp.
        max_span = float(max(np.max(spans), dbar, 1.0))
        area = max_span * max_span
    sqrt_area = math.sqrt(area)

    dbar_over_sqrt_area = dbar / sqrt_area
    cv_d0 = float(np.std(d0) / dbar)

    centroid = np.mean(cust_coords, axis=0)
    depot_offset = math.hypot(float(centroid[0] - depot_xy[0]), float(centroid[1] - depot_xy[1]))
    depot_offset_over_sqrt_area = depot_offset / sqrt_area

    cust_dist = dist[1:, 1:].astype(np.float64)
    # Đặt đường chéo bằng +inf rồi sắp tăng dần theo hàng để lấy khoảng cách tới láng giềng thứ 1 và thứ 5.
    np.fill_diagonal(cust_dist, np.inf)
    sorted_nn = np.sort(cust_dist, axis=1)
    nn1 = sorted_nn[:, 0]
    k5_idx = min(5, n - 1) - 1
    nn5 = sorted_nn[:, k5_idx]

    mean_nn1 = float(np.mean(nn1))
    mean_nn5 = float(np.mean(nn5))
    mean_nn1_over_dbar = mean_nn1 / dbar
    mean_nn5_over_dbar = mean_nn5 / dbar
    frac_within_half_dbar = float(np.mean(d0 <= 0.5 * dbar))

    expected_uniform_nn = 0.5 * math.sqrt(area / float(n))
    clustering_index = mean_nn1 / expected_uniform_nn if expected_uniform_nn > 0.0 else 0.0

    vec = np.array(
        [
            float(n),
            total_demand_over_q,
            mean_q_over_q,
            cv_q_over_q,
            dbar_over_sqrt_area,
            cv_d0,
            depot_offset_over_sqrt_area,
            mean_nn1_over_dbar,
            mean_nn5_over_dbar,
            frac_within_half_dbar,
            clustering_index,
        ],
        dtype=np.float64,
    )
    if not np.all(np.isfinite(vec)):
        raise ValueError(f"Đặc trưng không hữu hạn cho {instance.name}: {vec}")
    return vec


def build_feature_matrix(instances_dir, split, instance_names):
    """Tính ma trận đặc trưng (N, F) theo đúng thứ tự danh sách instance_names của một split."""
    if split not in ALLOWED_SPLITS:
        raise ValueError(f"Chỉ được trích xuất đặc trưng trên {ALLOWED_SPLITS}, nhận {split!r}")
    rows = []
    for name in instance_names:
        vrp_path = os.path.join(instances_dir, split, f"{name}.vrp")
        if not os.path.isfile(vrp_path):
            raise FileNotFoundError(f"Không tìm thấy tệp .vrp: {vrp_path}")
        inst = feat_mod.parse_vrp_file(vrp_path)
        rows.append(extract_instance_scalar_features(inst))
    return np.vstack(rows).astype(np.float64)


def greedy_forward_selection(r_train, w0_col, max_k=MAX_PORTFOLIO_K):
    """Chọn tham lam tiến trên tập train: bắt đầu từ W0, mỗi bước thêm cột làm giảm mean_train(min R) nhiều nhất.

    Khi hòa giá trị trung bình, chọn cột có chỉ số nhỏ nhất (np.argmin).
    """
    r = np.asarray(r_train, dtype=np.float64)
    if r.ndim != 2 or r.shape[0] == 0 or r.shape[1] == 0:
        raise ValueError("r_train phải là ma trận 2 chiều không rỗng.")
    num_configs = r.shape[1]
    if not (0 <= w0_col < num_configs):
        raise ValueError(f"w0_col không hợp lệ: {w0_col}")

    target_k = min(int(max_k), num_configs)
    if target_k < 1:
        raise ValueError(f"max_k phải >= 1, nhận {max_k}")

    selected = [int(w0_col)]
    selected_mask = np.zeros(num_configs, dtype=bool)
    selected_mask[w0_col] = True

    cur_best = r[:, w0_col].copy()
    train_means = [float(np.mean(cur_best))]

    for _ in range(1, target_k):
        # Tính mean_train(min(cur_best, r[:, c])) đồng loạt cho mọi cột c.
        cand_means = np.minimum(cur_best[:, None], r).mean(axis=0)
        cand_means[selected_mask] = np.inf
        best_col = int(np.argmin(cand_means))
        selected.append(best_col)
        selected_mask[best_col] = True
        cur_best = np.minimum(cur_best, r[:, best_col])
        train_means.append(float(np.mean(cur_best)))

    return selected, train_means


def evaluate_portfolio_curve(r_matrix, col_order):
    """Tính đường cong mean(min_{c in P_k} R) cho k = 1..len(col_order) và ma trận best R ở mọi bước."""
    r = np.asarray(r_matrix, dtype=np.float64)
    if not col_order:
        raise ValueError("col_order không được rỗng.")
    cur_best = r[:, col_order[0]].copy()
    means = [float(np.mean(cur_best))]
    for col in col_order[1:]:
        cur_best = np.minimum(cur_best, r[:, col])
        means.append(float(np.mean(cur_best)))
    return means


def evaluate_portfolio_k(cost_matrix, r_matrix, col_order, k):
    """Lấy chi phí và tỷ số R tốt nhất trong k cấu hình đầu của danh mục."""
    cols = list(col_order[:k])
    if len(cols) != k or k < 1:
        raise ValueError(f"Không đủ cột cho danh mục k={k} (chỉ có {len(col_order)}).")
    best_cost = np.min(cost_matrix[:, cols], axis=1).astype(np.float64)
    best_r = np.min(r_matrix[:, cols], axis=1).astype(np.float64)
    return best_cost, best_r


def fit_standardizer(x_train):
    """Tính trung bình và độ lệch chuẩn trên tập huấn luyện (cột hằng số dùng std = 1.0)."""
    arr = np.asarray(x_train, dtype=np.float64)
    mean = np.mean(arr, axis=0)
    std = np.std(arr, axis=0)
    std = np.where(std > 1e-12, std, 1.0)
    return mean, std


def apply_standardizer(x, mean, std):
    """Chuẩn hóa z-score dùng mean và std đã ước lượng trước."""
    return (np.asarray(x, dtype=np.float64) - mean) / std


def make_cv_folds(n_samples, n_splits=CV_FOLDS, seed=CV_SEED):
    """Tạo danh sách (train_idx, val_idx) cố định bằng KFold(shuffle=True, random_state=seed)."""
    kf = KFold(n_splits=n_splits, shuffle=True, random_state=seed)
    return [(tr_idx, va_idx) for tr_idx, va_idx in kf.split(np.arange(n_samples))]


def select_topk_indices(pred_r, top_k=1):
    """Chọn chỉ số top_k cấu hình có R dự đoán nhỏ nhất trên từng hàng (hòa chọn chỉ số nhỏ hơn)."""
    preds = np.asarray(pred_r, dtype=np.float64)
    if preds.ndim != 2 or preds.shape[1] == 0:
        raise ValueError("pred_r phải có dạng (N, K) với K >= 1.")
    k_eff = min(int(top_k), preds.shape[1])
    if k_eff < 1:
        raise ValueError(f"top_k phải >= 1, nhận {top_k}")
    if k_eff == 1:
        return np.argmin(preds, axis=1)[:, None]
    # mergesort bảo toàn thứ tự chỉ số ban đầu khi các dự đoán bằng nhau.
    return np.argsort(preds, axis=1, kind="mergesort")[:, :k_eff]


def evaluate_topk_predictions(pred_r, cost_sub, r_sub, top_k=1):
    """Đánh giá hiệu quả chạy top-k cấu hình dự đoán tốt nhất và giữ nghiệm ngắn nhất."""
    chosen = select_topk_indices(pred_r, top_k=top_k)
    row_idx = np.arange(pred_r.shape[0])[:, None]
    picked_costs = cost_sub[row_idx, chosen]
    picked_rs = r_sub[row_idx, chosen]
    best_cost = np.min(picked_costs, axis=1).astype(np.float64)
    best_r = np.min(picked_rs, axis=1).astype(np.float64)
    return best_cost, best_r, chosen


def _fit_predict_knn(x_tr_s, y_tr, x_va_s, n_neighbors, weights, jobs):
    """Huấn luyện kNN đa đầu ra và dự đoán trên tập kiểm định."""
    eff_k = min(int(n_neighbors), x_tr_s.shape[0])
    model = KNeighborsRegressor(n_neighbors=eff_k, weights=weights, n_jobs=jobs)
    model.fit(x_tr_s, y_tr)
    return model.predict(x_va_s)


def _fit_predict_hgbr(x_tr_s, y_tr, x_va_s, max_depth, max_iter, jobs):
    """Huấn luyện một HistGradientBoostingRegressor cho từng cấu hình trong P_K và dự đoán."""
    num_targets = y_tr.shape[1]

    def _fit_one(col_idx):
        reg = HistGradientBoostingRegressor(
            max_depth=max_depth,
            max_iter=max_iter,
            random_state=CV_SEED,
        )
        reg.fit(x_tr_s, y_tr[:, col_idx])
        return reg.predict(x_va_s)

    if jobs <= 1 or num_targets <= 1:
        preds = [_fit_one(j) for j in range(num_targets)]
    else:
        with ThreadPoolExecutor(max_workers=jobs) as executor:
            preds = list(executor.map(_fit_one, range(num_targets)))
    return np.column_stack(preds).astype(np.float64)


def _spec_tiebreak_key(record):
    """Khóa sắp xếp chọn ứng viên CV tốt nhất: mean R top-1 nhỏ nhất, hòa chọn mô hình đơn giản hơn."""
    model_rank = 0 if record["model"] == "knn" else 1
    weights_rank = 0 if record.get("weights") == "uniform" else 1
    return (
        record["cv_mean_R_top1"],
        record["K"],
        model_rank,
        record.get("k_neighbors") or 0,
        weights_rank,
        record.get("max_depth") or 0,
        record.get("max_iter") or 0,
    )


def run_selector_cv(
    x_train,
    cost_train,
    r_train,
    greedy_cols,
    k_grid=PORTFOLIO_K_GRID,
    knn_k_grid=KNN_K_GRID,
    knn_weights_grid=KNN_WEIGHTS_GRID,
    hgbr_depth_grid=HGBR_DEPTH_GRID,
    hgbr_iter_grid=HGBR_ITER_GRID,
    n_splits=CV_FOLDS,
    seed=CV_SEED,
    jobs=MAX_JOBS,
    log_fn=None,
):
    """Chọn mô hình + siêu tham số + K bằng 5-fold CV trên tập train theo mục tiêu mean R của top-1."""
    valid_ks = sorted({int(k) for k in k_grid if int(k) <= len(greedy_cols)})
    if not valid_ks:
        raise ValueError("Không có giá trị K hợp lệ nào <= độ dài danh mục tham lam.")
    max_k = max(valid_ks)
    p_cols = list(greedy_cols[:max_k])

    y_all = r_train[:, p_cols]
    cost_all = cost_train[:, p_cols]
    folds = make_cv_folds(x_train.shape[0], n_splits=n_splits, seed=seed)

    # Chuẩn hóa đặc trưng riêng trong từng fold huấn luyện để tuyệt đối không rò rỉ dữ liệu.
    fold_scaled = []
    for tr_idx, va_idx in folds:
        mean, std = fit_standardizer(x_train[tr_idx])
        fold_scaled.append(
            (
                tr_idx,
                va_idx,
                apply_standardizer(x_train[tr_idx], mean, std),
                apply_standardizer(x_train[va_idx], mean, std),
            )
        )

    records = []

    # 1. Nhóm mô hình kNN regression: huấn luyện 1 lần cho max_k rồi cắt theo từng K (toán học tương đương).
    for weights in knn_weights_grid:
        for k_nb in knn_k_grid:
            t0 = time.monotonic()
            oof_pred = np.empty_like(y_all)
            for tr_idx, va_idx, x_tr_s, x_va_s in fold_scaled:
                oof_pred[va_idx] = _fit_predict_knn(
                    x_tr_s, y_all[tr_idx], x_va_s, n_neighbors=k_nb, weights=weights, jobs=jobs
                )
            elapsed = time.monotonic() - t0
            for k_port in valid_ks:
                _, r_top1, _ = evaluate_topk_predictions(
                    oof_pred[:, :k_port], cost_all[:, :k_port], y_all[:, :k_port], top_k=1
                )
                _, r_top3, _ = evaluate_topk_predictions(
                    oof_pred[:, :k_port], cost_all[:, :k_port], y_all[:, :k_port], top_k=3
                )
                fold_means = [float(np.mean(r_top1[va_idx])) for _, va_idx in folds]
                records.append(
                    {
                        "model": "knn",
                        "K": k_port,
                        "k_neighbors": int(k_nb),
                        "weights": str(weights),
                        "max_depth": None,
                        "max_iter": None,
                        "cv_mean_R_top1": float(np.mean(r_top1)),
                        "cv_std_fold_R_top1": float(np.std(fold_means)),
                        "cv_mean_R_top3": float(np.mean(r_top3)),
                        "fit_seconds": elapsed,
                        "selected": False,
                    }
                )
    if log_fn:
        log_fn(f"Hoàn tất CV nhóm kNN ({len(records)} ứng viên).")

    # 2. Nhóm mô hình HistGradientBoostingRegressor (một mô hình cho từng cấu hình trong P_max_k).
    for max_depth in hgbr_depth_grid:
        for max_iter in hgbr_iter_grid:
            t0 = time.monotonic()
            oof_pred = np.empty_like(y_all)
            for tr_idx, va_idx, x_tr_s, x_va_s in fold_scaled:
                oof_pred[va_idx] = _fit_predict_hgbr(
                    x_tr_s,
                    y_all[tr_idx],
                    x_va_s,
                    max_depth=max_depth,
                    max_iter=max_iter,
                    jobs=jobs,
                )
            elapsed = time.monotonic() - t0
            for k_port in valid_ks:
                _, r_top1, _ = evaluate_topk_predictions(
                    oof_pred[:, :k_port], cost_all[:, :k_port], y_all[:, :k_port], top_k=1
                )
                _, r_top3, _ = evaluate_topk_predictions(
                    oof_pred[:, :k_port], cost_all[:, :k_port], y_all[:, :k_port], top_k=3
                )
                fold_means = [float(np.mean(r_top1[va_idx])) for _, va_idx in folds]
                records.append(
                    {
                        "model": "hgbr",
                        "K": k_port,
                        "k_neighbors": None,
                        "weights": None,
                        "max_depth": int(max_depth),
                        "max_iter": int(max_iter),
                        "cv_mean_R_top1": float(np.mean(r_top1)),
                        "cv_std_fold_R_top1": float(np.std(fold_means)),
                        "cv_mean_R_top3": float(np.mean(r_top3)),
                        "fit_seconds": elapsed,
                        "selected": False,
                    }
                )
            if log_fn:
                best_now = min(records[-len(valid_ks) :], key=lambda r: r["cv_mean_R_top1"])
                log_fn(
                    f"HGBR depth={max_depth} iter={max_iter}: {elapsed:.1f}s, "
                    f"tốt nhất K={best_now['K']} cv_mean_R_top1={best_now['cv_mean_R_top1']:.6f}"
                )

    records.sort(key=_spec_tiebreak_key)
    records[0]["selected"] = True
    return records, records[0]


def fit_final_selector(x_train, r_train, params, greedy_cols, spec, jobs=MAX_JOBS):
    """Huấn luyện bộ chọn đã chọn trên toàn bộ tập train và đóng gói thành từ điển có thể pickle."""
    k_port = int(spec["K"])
    p_cols = [int(c) for c in greedy_cols[:k_port]]
    p_params = params[p_cols].tolist()
    y_train = r_train[:, p_cols]

    mean, std = fit_standardizer(x_train)
    x_tr_s = apply_standardizer(x_train, mean, std)

    model_type = spec["model"]
    if model_type == "knn":
        n_neighbors = min(int(spec["k_neighbors"]), x_tr_s.shape[0])
        weights = str(spec["weights"])
        estimator = KNeighborsRegressor(n_neighbors=n_neighbors, weights=weights, n_jobs=jobs)
        estimator.fit(x_tr_s, y_train)
        hyperparameters = {"n_neighbors": n_neighbors, "weights": weights}
        estimators_payload = estimator
    elif model_type == "hgbr":
        max_depth = int(spec["max_depth"])
        max_iter = int(spec["max_iter"])

        def _fit_one(col_idx):
            reg = HistGradientBoostingRegressor(
                max_depth=max_depth,
                max_iter=max_iter,
                random_state=CV_SEED,
            )
            reg.fit(x_tr_s, y_train[:, col_idx])
            return reg

        if jobs <= 1 or k_port <= 1:
            estimators_payload = [_fit_one(j) for j in range(k_port)]
        else:
            with ThreadPoolExecutor(max_workers=jobs) as executor:
                estimators_payload = list(executor.map(_fit_one, range(k_port)))
        hyperparameters = {
            "max_depth": max_depth,
            "max_iter": max_iter,
            "random_state": CV_SEED,
        }
    else:
        raise ValueError(f"Loại mô hình không được hỗ trợ: {model_type}")

    return {
        "model_type": model_type,
        "hyperparameters": hyperparameters,
        "K": k_port,
        "portfolio_col_indices": p_cols,
        "portfolio_params": p_params,
        "feature_names": list(INSTANCE_FEATURE_NAMES),
        "scaler_mean": mean,
        "scaler_std": std,
        "estimators": estimators_payload,
    }


def predict_selector_artifact(artifact, x_eval):
    """Dự đoán ma trận R (N, K) từ gói bộ chọn đã huấn luyện."""
    x_s = apply_standardizer(x_eval, artifact["scaler_mean"], artifact["scaler_std"])
    model_type = artifact["model_type"]
    if model_type == "knn":
        return np.asarray(artifact["estimators"].predict(x_s), dtype=np.float64)
    if model_type == "hgbr":
        preds = [reg.predict(x_s) for reg in artifact["estimators"]]
        return np.column_stack(preds).astype(np.float64)
    raise ValueError(f"Loại mô hình không được hỗ trợ: {model_type}")


def evaluate_per_class(train_instances, val_instances, r_train, cost_val, r_val, manifest_rows):
    """Phân tích theo lớp (depot_mode x customer_mode x tam phân vị r trên train): chọn 1 cấu hình tốt nhất mỗi lớp."""
    r_vals_train = np.array(
        [manifest_rows["train"][name]["r"] for name in train_instances], dtype=np.float64
    )
    q1, q2 = np.quantile(r_vals_train, [1.0 / 3.0, 2.0 / 3.0])

    def _class_key(meta):
        rv = meta["r"]
        tercile = 0 if rv <= q1 else (1 if rv <= q2 else 2)
        return (meta["depot_mode"], meta["customer_mode"], tercile)

    train_groups = {}
    for idx, name in enumerate(train_instances):
        key = _class_key(manifest_rows["train"][name])
        train_groups.setdefault(key, []).append(idx)

    global_best_col = int(np.argmin(np.mean(r_train, axis=0)))
    class_best_col = {}
    for key, idx_list in train_groups.items():
        class_best_col[key] = int(np.argmin(np.mean(r_train[idx_list], axis=0)))

    chosen_cols = []
    for name in val_instances:
        key = _class_key(manifest_rows["val"][name])
        chosen_cols.append(class_best_col.get(key, global_best_col))
    chosen_cols = np.asarray(chosen_cols, dtype=np.int64)

    row_idx = np.arange(len(val_instances))
    val_cost = cost_val[row_idx, chosen_cols].astype(np.float64)
    val_r = r_val[row_idx, chosen_cols].astype(np.float64)
    return {
        "q1": float(q1),
        "q2": float(q2),
        "num_train_classes": len(class_best_col),
        "global_best_col": global_best_col,
        "class_best_col": {f"{d}_{c}_t{t}": col for (d, c, t), col in sorted(class_best_col.items())},
        "chosen_cols": chosen_cols,
        "val_cost": val_cost,
        "val_r": val_r,
    }


def evaluate_transfer(x_train, x_val, r_train, cost_val, r_val, w0_val, w2_val, n_seeds=RANDOM_TRANSFER_SEEDS):
    """Đánh giá chuyển giao cấu hình tốt nhất từ tập train sang val: (i) láng giềng gần nhất, (ii) ngẫu nhiên 20 seed."""
    train_best_cols = np.argmin(r_train, axis=1).astype(np.int64)
    mean, std = fit_standardizer(x_train)
    x_tr_s = apply_standardizer(x_train, mean, std)
    x_va_s = apply_standardizer(x_val, mean, std)

    # (i) Láng giềng gần nhất theo khoảng cách Euclid trong không gian đặc trưng chuẩn hóa.
    diffs = x_va_s[:, None, :] - x_tr_s[None, :, :]
    sq_dists = np.sum(diffs * diffs, axis=2)
    nn_train_idx = np.argmin(sq_dists, axis=1)
    nn_cols = train_best_cols[nn_train_idx]
    row_idx = np.arange(x_val.shape[0])
    nn_cost = cost_val[row_idx, nn_cols].astype(np.float64)
    nn_r = r_val[row_idx, nn_cols].astype(np.float64)

    # (ii) Chuyển giao ngẫu nhiên: trung bình qua n_seeds hạt giống.
    n_train = x_train.shape[0]
    n_val = x_val.shape[0]
    seed_mean_r = []
    seed_med_w0 = []
    seed_med_w2 = []
    seed_wins = []
    seed_ties = []
    seed_losses = []
    per_inst_costs = np.zeros((n_seeds, n_val), dtype=np.float64)
    per_inst_rs = np.zeros((n_seeds, n_val), dtype=np.float64)

    for seed in range(n_seeds):
        rng = np.random.default_rng(seed)
        rand_tr = rng.integers(0, n_train, size=n_val)
        rand_cols = train_best_cols[rand_tr]
        c_s = cost_val[row_idx, rand_cols].astype(np.float64)
        r_s = r_val[row_idx, rand_cols].astype(np.float64)
        per_inst_costs[seed] = c_s
        per_inst_rs[seed] = r_s
        seed_mean_r.append(float(np.mean(r_s)))
        seed_med_w0.append(float(np.median((w0_val - c_s) / w0_val * 100.0)))
        seed_med_w2.append(float(np.median((w2_val - c_s) / w2_val * 100.0)))
        seed_wins.append(int(np.sum(c_s < w2_val)))
        seed_ties.append(int(np.sum(c_s == w2_val)))
        seed_losses.append(int(np.sum(c_s > w2_val)))

    return {
        "nn_train_idx": nn_train_idx,
        "nn_cols": nn_cols,
        "nn_cost": nn_cost,
        "nn_r": nn_r,
        "random": {
            "n_seeds": n_seeds,
            "mean_R": float(np.mean(seed_mean_r)),
            "std_mean_R": float(np.std(seed_mean_r)),
            "median_imp_vs_w0_pct": float(np.mean(seed_med_w0)),
            "median_imp_vs_w2_pct": float(np.mean(seed_med_w2)),
            "mean_wins_vs_w2": float(np.mean(seed_wins)),
            "mean_ties_vs_w2": float(np.mean(seed_ties)),
            "mean_losses_vs_w2": float(np.mean(seed_losses)),
            "per_instance_mean_cost": np.mean(per_inst_costs, axis=0),
            "per_instance_mean_r": np.mean(per_inst_rs, axis=0),
        },
    }


def evaluate_robustness(params, r_val, step=GRID_STEP):
    """Đánh giá độ bền vững quanh cấu hình oracle của từng instance val (láng giềng ±0.1, tối đa 26 điểm)."""
    inv_step = 1.0 / step
    coord_to_col = {}
    grid_coords = []
    for col_idx, (lam, mu, nu) in enumerate(params):
        key = (int(round(lam * inv_step)), int(round(mu * inv_step)), int(round(nu * inv_step)))
        coord_to_col[key] = col_idx
        grid_coords.append(key)

    oracle_cols = np.argmin(r_val, axis=1)
    oracle_rs = r_val[np.arange(r_val.shape[0]), oracle_cols]
    neighbor_mean_rs = []
    neighbor_counts = []

    offsets = [
        (dl, dm, dn)
        for dl in (-1, 0, 1)
        for dm in (-1, 0, 1)
        for dn in (-1, 0, 1)
        if not (dl == 0 and dm == 0 and dn == 0)
    ]

    for row_idx, col_idx in enumerate(oracle_cols):
        il, im, inu = grid_coords[int(col_idx)]
        nbr_cols = []
        for dl, dm, dn in offsets:
            c = coord_to_col.get((il + dl, im + dm, inu + dn))
            if c is not None:
                nbr_cols.append(c)
        neighbor_counts.append(len(nbr_cols))
        if nbr_cols:
            neighbor_mean_rs.append(float(np.mean(r_val[row_idx, nbr_cols])))
        else:
            neighbor_mean_rs.append(float(oracle_rs[row_idx]))

    nbr_arr = np.asarray(neighbor_mean_rs, dtype=np.float64)
    degradation = nbr_arr - oracle_rs
    return {
        "oracle_mean_R": float(np.mean(oracle_rs)),
        "neighbor_mean_R": float(np.mean(nbr_arr)),
        "mean_degradation_R": float(np.mean(degradation)),
        "median_degradation_R": float(np.median(degradation)),
        "mean_degradation_pct_of_oracle": float(np.mean(degradation / oracle_rs) * 100.0),
        "mean_num_neighbors": float(np.mean(neighbor_counts)),
        "min_num_neighbors": int(np.min(neighbor_counts)),
        "max_num_neighbors": int(np.max(neighbor_counts)),
    }


def summarize_val_method(method_name, dists, w0_dists, w2_dists, cw_runs, r_w2, r_oracle):
    """Tính đầy đủ các chỉ số tổng hợp trên tập val cho một phương pháp tất định."""
    d = np.asarray(dists, dtype=np.float64)
    w0 = np.asarray(w0_dists, dtype=np.float64)
    w2 = np.asarray(w2_dists, dtype=np.float64)
    r = d / w0
    mean_r = float(np.mean(r))
    med_imp_w0 = float(np.median((w0 - d) / w0 * 100.0))
    med_imp_w2 = float(np.median((w2 - d) / w2 * 100.0))
    wins = int(np.sum(d < w2))
    ties = int(np.sum(d == w2))
    losses = int(np.sum(d > w2))
    gap_denom = r_w2 - r_oracle
    gap_closed_pct = float((r_w2 - mean_r) / gap_denom * 100.0) if gap_denom > 0 else 0.0
    return {
        "method": method_name,
        "mean_R": mean_r,
        "median_imp_vs_w0_pct": med_imp_w0,
        "median_imp_vs_w2_pct": med_imp_w2,
        "wins_vs_w2": wins,
        "ties_vs_w2": ties,
        "losses_vs_w2": losses,
        "wtl_vs_w2": f"{wins}/{ties}/{losses}",
        "cw_runs_per_instance": int(cw_runs),
        "gap_closed_pct": gap_closed_pct,
    }


def _config_entries(params, col_indices):
    """Định dạng danh sách cấu hình (rank, col_idx, lambda, mu, nu) cho locked.json."""
    entries = []
    for rank, col in enumerate(col_indices, start=1):
        lam, mu, nu = params[int(col)]
        entries.append(
            {
                "rank": rank,
                "col_idx": int(col),
                "lambda": round(float(lam), 6),
                "mu": round(float(mu), 6),
                "nu": round(float(nu), 6),
            }
        )
    return entries


def _write_csv(path, fieldnames, rows):
    """Ghi tệp CSV chuẩn kết thúc dòng LF."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def run_pipeline(
    matrix_path,
    instances_dir,
    manifest_path,
    eval_runs_path,
    out_dir,
    w4_runs_path=None,
    jobs=MAX_JOBS,
    max_portfolio_k=MAX_PORTFOLIO_K,
    k_grid=PORTFOLIO_K_GRID,
    knn_k_grid=KNN_K_GRID,
    knn_weights_grid=KNN_WEIGHTS_GRID,
    hgbr_depth_grid=HGBR_DEPTH_GRID,
    hgbr_iter_grid=HGBR_ITER_GRID,
    n_splits=CV_FOLDS,
    cv_seed=CV_SEED,
    random_seeds=RANDOM_TRANSFER_SEEDS,
    cpu_policy=None,
    log_fn=None,
):
    """Chạy trọn bộ quy trình danh mục tĩnh + bộ chọn theo instance + phân tích khả năng dự đoán (train/val)."""
    if jobs < 1 or jobs > MAX_JOBS:
        raise ValueError(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {jobs}")

    os.makedirs(out_dir, exist_ok=True)

    # 1. Đọc ma trận và loại bỏ ngay mọi hàng ngoài train/val.
    mat = load_matrix_train_val(matrix_path)
    params = mat["params"]
    w0_col = mat["w0_col"]
    train_instances = mat["train_instances"]
    val_instances = mat["val_instances"]
    cost_train = mat["cost_train"]
    cost_val = mat["cost_val"]
    r_train = mat["r_train"]
    r_val = mat["r_val"]
    w0_val = cost_val[:, w0_col].astype(np.float64)

    if log_fn:
        log_fn(
            f"Đã nạp ma trận (chỉ giữ train/val): n_train={len(train_instances)}, "
            f"n_val={len(val_instances)}, cấu hình={params.shape[0]}, W0_col={w0_col}."
        )

    # 2. Đọc chi phí W2 (và W4 nếu có) trên tập val.
    eval_val = load_val_eval_runs(eval_runs_path, allowed_methods={"W0", "W2", "W4"})
    if "W2" not in eval_val:
        raise ValueError(f"Không tìm thấy các dòng W2 trên tập val trong {eval_runs_path}")
    missing_w2 = [name for name in val_instances if name not in eval_val["W2"]]
    if missing_w2:
        raise ValueError(f"Thiếu W2 cho {len(missing_w2)} instance val (ví dụ {missing_w2[0]}).")
    w2_val = np.array([eval_val["W2"][name] for name in val_instances], dtype=np.float64)

    w4_val = None
    if w4_runs_path:
        eval_w4 = load_val_eval_runs(w4_runs_path, allowed_methods={"W4"})
        w4_map = eval_w4.get("W4", {})
    else:
        w4_map = eval_val.get("W4", {})
    if w4_map and all(name in w4_map for name in val_instances):
        w4_val = np.array([w4_map[name] for name in val_instances], dtype=np.float64)

    # 3. Kiểm tra sanity trên tập train (toàn bộ M cấu hình == oracle) và val oracle.
    train_oracle_mean_r = float(np.mean(np.min(r_train, axis=1)))
    train_all_configs_mean_r = float(np.mean(np.min(r_train[:, np.arange(params.shape[0])], axis=1)))
    train_all_equals_oracle = math.isclose(
        train_all_configs_mean_r, train_oracle_mean_r, rel_tol=0.0, abs_tol=1e-15
    )
    oracle_val_cost = np.min(cost_val, axis=1).astype(np.float64)
    oracle_val_r = np.min(r_val, axis=1).astype(np.float64)
    oracle_val_mean_r = float(np.mean(oracle_val_r))

    # 4. (d) Chọn tham lam tiến trên tập train cho k = 1..max_portfolio_k.
    t0 = time.monotonic()
    greedy_cols, train_curve = greedy_forward_selection(r_train, w0_col=w0_col, max_k=max_portfolio_k)
    val_curve = evaluate_portfolio_curve(r_val, greedy_cols)
    if log_fn:
        log_fn(
            f"Hoàn tất chọn tham lam k=1..{len(greedy_cols)} trong {time.monotonic() - t0:.2f}s: "
            f"val k=1 -> {val_curve[0]:.6f}, k=3 -> {val_curve[min(2, len(val_curve)-1)]:.6f}, "
            f"k=10 -> {val_curve[min(9, len(val_curve)-1)]:.6f}, "
            f"k={len(val_curve)} -> {val_curve[-1]:.6f}."
        )

    if val_curve[0] != 1.0:
        raise RuntimeError(f"Kiểm tra sanity thất bại: danh mục k=1 val mean R = {val_curve[0]} != 1.0")

    # 5. Trích xuất 11 đặc trưng mức instance hoàn toàn từ tệp .vrp (train & val).
    t0 = time.monotonic()
    x_train = build_feature_matrix(instances_dir, "train", train_instances)
    x_val = build_feature_matrix(instances_dir, "val", val_instances)
    if log_fn:
        log_fn(
            f"Đã trích xuất {x_train.shape[1]} đặc trưng .vrp cho train {x_train.shape} "
            f"và val {x_val.shape} trong {time.monotonic() - t0:.2f}s."
        )

    # 6. (a) Chọn bộ chọn theo instance bằng 5-fold CV trên tập train, rồi đánh giá đúng 1 lần trên val.
    cv_records, best_spec = run_selector_cv(
        x_train=x_train,
        cost_train=cost_train,
        r_train=r_train,
        greedy_cols=greedy_cols,
        k_grid=k_grid,
        knn_k_grid=knn_k_grid,
        knn_weights_grid=knn_weights_grid,
        hgbr_depth_grid=hgbr_depth_grid,
        hgbr_iter_grid=hgbr_iter_grid,
        n_splits=n_splits,
        seed=cv_seed,
        jobs=jobs,
        log_fn=log_fn,
    )
    selector_artifact = fit_final_selector(
        x_train=x_train,
        r_train=r_train,
        params=params,
        greedy_cols=greedy_cols,
        spec=best_spec,
        jobs=jobs,
    )
    val_pred_r = predict_selector_artifact(selector_artifact, x_val)
    sel_cols = selector_artifact["portfolio_col_indices"]
    sel_top1_cost, sel_top1_r, _ = evaluate_topk_predictions(
        val_pred_r, cost_val[:, sel_cols], r_val[:, sel_cols], top_k=1
    )
    sel_top3_cost, sel_top3_r, _ = evaluate_topk_predictions(
        val_pred_r, cost_val[:, sel_cols], r_val[:, sel_cols], top_k=3
    )
    if log_fn:
        log_fn(
            f"Bộ chọn CV thắng: model={best_spec['model']}, K={best_spec['K']}, "
            f"cv_top1={best_spec['cv_mean_R_top1']:.6f}; "
            f"trên val: top1={float(np.mean(sel_top1_r)):.6f}, top3={float(np.mean(sel_top3_r)):.6f}."
        )

    # 7. Phân tích khả năng dự đoán (train -> val): theo lớp, chuyển giao NN/ngẫu nhiên, độ bền vững.
    manifest_rows = load_manifest_train_val(manifest_path)
    per_class_res = evaluate_per_class(
        train_instances=train_instances,
        val_instances=val_instances,
        r_train=r_train,
        cost_val=cost_val,
        r_val=r_val,
        manifest_rows=manifest_rows,
    )
    transfer_res = evaluate_transfer(
        x_train=x_train,
        x_val=x_val,
        r_train=r_train,
        cost_val=cost_val,
        r_val=r_val,
        w0_val=w0_val,
        w2_val=w2_val,
        n_seeds=random_seeds,
    )
    robustness_res = evaluate_robustness(params=params, r_val=r_val)

    # 8. Tổng hợp bảng chỉ số trên tập val.
    r_w2 = float(np.mean(w2_val / w0_val))
    gap_denom = r_w2 - oracle_val_mean_r

    k_max_actual = len(greedy_cols)
    p1_cost, p1_r = evaluate_portfolio_k(cost_val, r_val, greedy_cols, 1)
    k3_eff = min(3, k_max_actual)
    p3_cost, p3_r = evaluate_portfolio_k(cost_val, r_val, greedy_cols, k3_eff)
    k10_eff = min(10, k_max_actual)
    p10_cost, p10_r = evaluate_portfolio_k(cost_val, r_val, greedy_cols, k10_eff)
    pmax_cost, pmax_r = evaluate_portfolio_k(cost_val, r_val, greedy_cols, k_max_actual)

    val_methods_data = [
        ("W0", w0_val, 1),
        ("W2", w2_val, 1),
    ]
    if w4_val is not None:
        val_methods_data.append(("W4", w4_val, 1))
    val_methods_data.extend(
        [
            ("portfolio_k1", p1_cost, 1),
            (f"portfolio_k{k3_eff}", p3_cost, k3_eff),
            (f"portfolio_k{k10_eff}", p10_cost, k10_eff),
            (f"portfolio_k{k_max_actual}", pmax_cost, k_max_actual),
            ("per_class", per_class_res["val_cost"], 1),
            ("nn_transfer", transfer_res["nn_cost"], 1),
        ]
    )

    val_summary_rows = []
    for name, dists, cw_runs in val_methods_data:
        val_summary_rows.append(
            summarize_val_method(
                method_name=name,
                dists=dists,
                w0_dists=w0_val,
                w2_dists=w2_val,
                cw_runs=cw_runs,
                r_w2=r_w2,
                r_oracle=oracle_val_mean_r,
            )
        )

    # Thêm dòng random_transfer (trung bình qua 20 seed).
    rt = transfer_res["random"]
    rt_gap = float((r_w2 - rt["mean_R"]) / gap_denom * 100.0) if gap_denom > 0 else 0.0
    val_summary_rows.append(
        {
            "method": "random_transfer",
            "mean_R": rt["mean_R"],
            "median_imp_vs_w0_pct": rt["median_imp_vs_w0_pct"],
            "median_imp_vs_w2_pct": rt["median_imp_vs_w2_pct"],
            "wins_vs_w2": round(rt["mean_wins_vs_w2"], 1),
            "ties_vs_w2": round(rt["mean_ties_vs_w2"], 1),
            "losses_vs_w2": round(rt["mean_losses_vs_w2"], 1),
            "wtl_vs_w2": (
                f"{rt['mean_wins_vs_w2']:.1f}/{rt['mean_ties_vs_w2']:.1f}/{rt['mean_losses_vs_w2']:.1f}"
            ),
            "cw_runs_per_instance": 1,
            "gap_closed_pct": rt_gap,
        }
    )

    # Thêm selector top-1, selector top-3, và oracle W1-grid.
    for name, dists, cw_runs in (
        ("selector_top1", sel_top1_cost, 1),
        ("selector_top3", sel_top3_cost, min(3, selector_artifact["K"])),
        ("oracle_w1_grid", oracle_val_cost, params.shape[0]),
    ):
        val_summary_rows.append(
            summarize_val_method(
                method_name=name,
                dists=dists,
                w0_dists=w0_val,
                w2_dists=w2_val,
                cw_runs=cw_runs,
                r_w2=r_w2,
                r_oracle=oracle_val_mean_r,
            )
        )

    # 9. Ghi toàn bộ đầu ra trong out_dir.
    curve_path = os.path.join(out_dir, "curve.csv")
    _write_csv(
        curve_path,
        ["k", "train_mean_R", "val_mean_R"],
        [
            {
                "k": idx + 1,
                "train_mean_R": f"{train_curve[idx]:.8f}",
                "val_mean_R": f"{val_curve[idx]:.8f}",
            }
            for idx in range(len(greedy_cols))
        ],
    )

    selector_cv_path = os.path.join(out_dir, "selector_cv.csv")
    _write_csv(
        selector_cv_path,
        [
            "model",
            "K",
            "k_neighbors",
            "weights",
            "max_depth",
            "max_iter",
            "cv_mean_R_top1",
            "cv_std_fold_R_top1",
            "cv_mean_R_top3",
            "fit_seconds",
            "selected",
        ],
        [
            {
                "model": r["model"],
                "K": r["K"],
                "k_neighbors": "" if r["k_neighbors"] is None else r["k_neighbors"],
                "weights": "" if r["weights"] is None else r["weights"],
                "max_depth": "" if r["max_depth"] is None else r["max_depth"],
                "max_iter": "" if r["max_iter"] is None else r["max_iter"],
                "cv_mean_R_top1": f"{r['cv_mean_R_top1']:.8f}",
                "cv_std_fold_R_top1": f"{r['cv_std_fold_R_top1']:.8f}",
                "cv_mean_R_top3": f"{r['cv_mean_R_top3']:.8f}",
                "fit_seconds": f"{r['fit_seconds']:.3f}",
                "selected": "true" if r["selected"] else "false",
            }
            for r in cv_records
        ],
    )

    # Ghi val_rows.csv (mỗi instance val x mỗi phương pháp).
    per_instance_methods = list(val_methods_data) + [
        ("random_transfer", rt["per_instance_mean_cost"], 1),
        ("selector_top1", sel_top1_cost, 1),
        ("selector_top3", sel_top3_cost, min(3, selector_artifact["K"])),
        ("oracle_w1_grid", oracle_val_cost, params.shape[0]),
    ]
    val_row_records = []
    for inst_idx, inst_name in enumerate(val_instances):
        d_w0 = float(w0_val[inst_idx])
        d_w2 = float(w2_val[inst_idx])
        for m_name, dists_arr, cw_runs in per_instance_methods:
            d_m = float(dists_arr[inst_idx])
            r_m = d_m / d_w0
            imp_w0 = (d_w0 - d_m) / d_w0 * 100.0
            imp_w2 = (d_w2 - d_m) / d_w2 * 100.0
            val_row_records.append(
                {
                    "instance": inst_name,
                    "method": m_name,
                    "total_distance": f"{d_m:.4f}" if m_name == "random_transfer" else f"{int(round(d_m))}",
                    "w0_distance": str(int(round(d_w0))),
                    "w2_distance": str(int(round(d_w2))),
                    "R": f"{r_m:.8f}",
                    "imp_vs_w0_pct": f"{imp_w0:.6f}",
                    "imp_vs_w2_pct": f"{imp_w2:.6f}",
                    "cw_runs": str(int(cw_runs)),
                }
            )
    val_rows_path = os.path.join(out_dir, "val_rows.csv")
    _write_csv(
        val_rows_path,
        [
            "instance",
            "method",
            "total_distance",
            "w0_distance",
            "w2_distance",
            "R",
            "imp_vs_w0_pct",
            "imp_vs_w2_pct",
            "cw_runs",
        ],
        val_row_records,
    )

    # Lưu selector.pkl (đã huấn luyện trên toàn bộ train).
    selector_pkl_path = os.path.join(out_dir, "selector.pkl")
    with open(selector_pkl_path, "wb") as f:
        pickle.dump(selector_artifact, f, protocol=pickle.HIGHEST_PROTOCOL)

    # Lưu locked.json.
    git_commit = get_git_commit()
    generated_utc = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    locked_payload = {
        "git_commit": git_commit,
        "generated_utc": generated_utc,
        "splits_used": list(ALLOWED_SPLITS),
        "n_train": len(train_instances),
        "n_val": len(val_instances),
        "num_grid_configs": int(params.shape[0]),
        "w0_col_idx": int(w0_col),
        "greedy_order": _config_entries(params, greedy_cols),
        "portfolio_k3": _config_entries(params, greedy_cols[:k3_eff]),
        "portfolio_k10": _config_entries(params, greedy_cols[:k10_eff]),
        "selector": {
            "model": selector_artifact["model_type"],
            "hyperparameters": selector_artifact["hyperparameters"],
            "K": selector_artifact["K"],
            "portfolio_col_indices": selector_artifact["portfolio_col_indices"],
            "portfolio_params": [
                [round(float(a), 6), round(float(b), 6), round(float(c), 6)]
                for a, b, c in selector_artifact["portfolio_params"]
            ],
            "feature_names": selector_artifact["feature_names"],
            "standardization": {
                "mean": [float(v) for v in selector_artifact["scaler_mean"].tolist()],
                "std": [float(v) for v in selector_artifact["scaler_std"].tolist()],
            },
            "cv_folds": int(n_splits),
            "cv_seed": int(cv_seed),
            "cv_mean_R_top1": float(best_spec["cv_mean_R_top1"]),
            "cv_std_fold_R_top1": float(best_spec["cv_std_fold_R_top1"]),
            "cv_mean_R_top3": float(best_spec["cv_mean_R_top3"]),
        },
        "predictability": {
            "per_class": {
                "r_tercile_q1": per_class_res["q1"],
                "r_tercile_q2": per_class_res["q2"],
                "num_classes": per_class_res["num_train_classes"],
                "val_mean_R": float(np.mean(per_class_res["val_r"])),
            },
            "nn_transfer": {
                "val_mean_R": float(np.mean(transfer_res["nn_r"])),
            },
            "random_transfer": {
                "n_seeds": rt["n_seeds"],
                "val_mean_R": rt["mean_R"],
                "val_std_mean_R": rt["std_mean_R"],
            },
            "robustness": robustness_res,
        },
        "sanity_checks": {
            "portfolio_k1_val_mean_R": float(val_curve[0]),
            "portfolio_k1_equals_1_exact": bool(val_curve[0] == 1.0),
            "train_oracle_mean_R": train_oracle_mean_r,
            "train_all_configs_equals_oracle": bool(train_all_equals_oracle),
            "val_oracle_mean_R": oracle_val_mean_r,
            "val_oracle_rounded_4": round(oracle_val_mean_r, 4),
        },
        "val_metrics": val_summary_rows,
        "cpu_policy": cpu_policy,
    }
    locked_path = os.path.join(out_dir, "locked.json")
    with open(locked_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(locked_payload, f, indent=2, ensure_ascii=False)
        f.write("\n")

    # Lưu summary.md (tiếng Việt, chỉ dữ liệu tập kiểm định).
    summary_md = render_summary_markdown(
        locked_payload=locked_payload,
        train_curve=train_curve,
        val_curve=val_curve,
        cv_records=cv_records,
    )
    summary_path = os.path.join(out_dir, "summary.md")
    with open(summary_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(summary_md)

    return {
        "locked": locked_payload,
        "cv_records": cv_records,
        "val_summary_rows": val_summary_rows,
        "train_curve": train_curve,
        "val_curve": val_curve,
        "paths": {
            "curve": curve_path,
            "selector_cv": selector_cv_path,
            "val_rows": val_rows_path,
            "locked": locked_path,
            "selector_pkl": selector_pkl_path,
            "summary": summary_path,
        },
    }


def render_summary_markdown(locked_payload, train_curve, val_curve, cv_records):
    """Tạo báo cáo ngắn tiếng Việt trong thư mục đầu ra (chỉ tập train/val)."""
    sel = locked_payload["selector"]
    rob = locked_payload["predictability"]["robustness"]
    rt = locked_payload["predictability"]["random_transfer"]
    san = locked_payload["sanity_checks"]

    lines = [
        "# Tóm tắt danh mục tĩnh và bộ chọn cấu hình theo instance (chỉ tập kiểm định)",
        "",
        "> Ghi chú: thăm dò sau Cổng 1, chỉ tập kiểm định, quy mô thu nhỏ "
        f"(train={locked_payload['n_train']}, val={locked_payload['n_val']}).",
        "",
        "## Bảng kết quả trên tập kiểm định (`val`)",
        "",
        "| phương pháp | mean R | cải thiện TV vs W0 (%) | cải thiện TV vs W2 (%) | W/T/L vs W2 | số lượt CW/instance | phần khoảng cách W2→oracle khép được (%) |",
        "|---|---:|---:|---:|:---:|---:|---:|",
    ]
    for row in locked_payload["val_metrics"]:
        lines.append(
            f"| {row['method']} | {row['mean_R']:.4f} | {row['median_imp_vs_w0_pct']:+.3f} | "
            f"{row['median_imp_vs_w2_pct']:+.3f} | {row['wtl_vs_w2']} | "
            f"{row['cw_runs_per_instance']} | {row['gap_closed_pct']:+.1f}% |"
        )

    lines.extend(
        [
            "",
            "## Đường cong danh mục tĩnh theo k",
            "",
            "| k | train mean R | val mean R |",
            "|---:|---:|---:|",
        ]
    )
    for k in (1, 2, 3, 5, 10, 20, 50, 128):
        if k <= len(val_curve):
            lines.append(f"| {k} | {train_curve[k - 1]:.6f} | {val_curve[k - 1]:.6f} |")

    lines.extend(
        [
            "",
            "## Bộ chọn theo instance được chọn từ 5-fold CV trên train",
            "",
            f"- Mô hình: `{sel['model']}`",
            f"- Siêu tham số: `{json.dumps(sel['hyperparameters'], ensure_ascii=False)}`",
            f"- Kích thước danh mục ứng viên: `K = {sel['K']}`",
            f"- 5-fold CV mean R (top-1): `{sel['cv_mean_R_top1']:.6f}` (± `{sel['cv_std_fold_R_top1']:.6f}`)",
            f"- 5-fold CV mean R (top-3): `{sel['cv_mean_R_top3']:.6f}`",
            f"- Tổng số ứng viên CV đã khảo sát: `{len(cv_records)}`",
            "",
            "## Phân tích khả năng dự đoán (train → val)",
            "",
            f"- Theo lớp (27 lớp depot × khách × tam phân vị r với q1={locked_payload['predictability']['per_class']['r_tercile_q1']:.4f}, q2={locked_payload['predictability']['per_class']['r_tercile_q2']:.4f}): val mean R = `{locked_payload['predictability']['per_class']['val_mean_R']:.6f}`",
            f"- Chuyển giao láng giềng gần nhất (NN transfer): val mean R = `{locked_payload['predictability']['nn_transfer']['val_mean_R']:.6f}`",
            f"- Chuyển giao ngẫu nhiên (trung bình {rt['n_seeds']} hạt giống): val mean R = `{rt['val_mean_R']:.6f}` (± `{rt['val_std_mean_R']:.6f}`)",
            f"- Độ bền vững quanh oracle (±0,1 trên lưới, trung bình {rob['mean_num_neighbors']:.1f} láng giềng): oracle mean R = `{rob['oracle_mean_R']:.6f}` so với láng giềng mean R = `{rob['neighbor_mean_R']:.6f}` (tăng trung bình `+{rob['mean_degradation_R']:.6f}`, tức `+{rob['mean_degradation_pct_of_oracle']:.3f}%` so với oracle).",
            "",
            "## Kiểm tra sanity",
            "",
            f"- Danh mục k=1 trên val: mean R = `{san['portfolio_k1_val_mean_R']:.6f}` (chính xác 1.0: `{san['portfolio_k1_equals_1_exact']}`)",
            f"- Toàn bộ {locked_payload['num_grid_configs']} cấu hình trên train bằng oracle: `{san['train_all_configs_equals_oracle']}` (train oracle mean R = `{san['train_oracle_mean_R']:.6f}`)",
            f"- Val oracle mean R = `{san['val_oracle_mean_R']:.6f}` (làm tròn 4 chữ số: `{san['val_oracle_rounded_4']:.4f}`)",
            f"- Commit: `{locked_payload['git_commit']}`",
            f"- Thời điểm (UTC): `{locked_payload['generated_utc']}`",
            "",
        ]
    )
    return "\n".join(lines)


def build_arg_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh."""
    parser = argparse.ArgumentParser(
        description="Danh mục tĩnh k cấu hình và bộ chọn cấu hình theo instance trên ma trận lưới W1 (train/val)."
    )
    parser.add_argument("--matrix", required=True, help="Đường dẫn tệp matrix.npz.")
    parser.add_argument(
        "--instances",
        required=True,
        help="Thư mục gốc chứa các thư mục con train/ và val/ gồm tệp .vrp.",
    )
    parser.add_argument("--manifest", required=True, help="Đường dẫn tệp manifest.csv.")
    parser.add_argument(
        "--eval-runs",
        required=True,
        help="Đường dẫn tệp runs.csv chứa kết quả W2 (và tùy chọn W4) trên tập val.",
    )
    parser.add_argument(
        "--w4-runs",
        default=None,
        help="Tùy chọn: đường dẫn runs.csv bổ sung chứa kết quả W4 trên tập val.",
    )
    parser.add_argument("--out", required=True, help="Thư mục ghi kết quả đầu ra.")
    parser.add_argument(
        "--jobs",
        type=int,
        default=MAX_JOBS,
        help=f"Số luồng tối đa cho sklearn/CV (1..{MAX_JOBS}, mặc định {MAX_JOBS}).",
    )
    parser.add_argument(
        "--affinity",
        default=hex(DEFAULT_AFFINITY),
        help=f"Mặt nạ CPU ghim tiến trình (mặc định {hex(DEFAULT_AFFINITY)}).",
    )
    parser.add_argument(
        "--no-pin",
        action="store_true",
        help="Tắt ghim CPU/độ ưu tiên (chỉ dùng cho gỡ lỗi).",
    )
    return parser


def main(argv=None):
    """Điểm vào dòng lệnh."""
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.jobs < 1 or args.jobs > MAX_JOBS:
        parser.error(f"--jobs phải nằm trong [1, {MAX_JOBS}], nhận {args.jobs}")

    cpu_policy = None
    if not args.no_pin:
        mask = parse_affinity(args.affinity)
        cpu_policy = ev.pin_and_verify_current_process(mask=mask)
        print(
            f"[CPU] PID={cpu_policy['pid']} affinity={cpu_policy['affinity_mask']} "
            f"priority={cpu_policy['priority_class']} verified={cpu_policy['verified']}",
            flush=True,
        )

    def _log(msg):
        print(f"[portfolio] {msg}", flush=True)

    run_pipeline(
        matrix_path=args.matrix,
        instances_dir=args.instances,
        manifest_path=args.manifest,
        eval_runs_path=args.eval_runs,
        out_dir=args.out,
        w4_runs_path=args.w4_runs,
        jobs=args.jobs,
        cpu_policy=cpu_policy,
        log_fn=_log,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
