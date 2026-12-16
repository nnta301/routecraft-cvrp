#!/usr/bin/env python3
"""Tạo hình minh họa cho báo cáo PA1:
1) pa1-precision.{png,svg}: D/D_W0 theo precision@(n - m) từ kết quả chẩn đoán val.
2) pa1-instance.{png,svg}: minh họa 2x2 tuyến đường (W0, W2, W4, portfolio k=10) trên một instance test.
"""

import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

# Hỗ trợ nhập các mô-đun trong experiments/pa1/ khi chạy trực tiếp hoặc qua unittest.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if _THIS_DIR not in sys.path:
    sys.path.insert(0, _THIS_DIR)

import abp_portfolio as abp  # noqa: E402
import diagnose_w4 as dw4  # noqa: E402
import evaluate as ev  # noqa: E402
import features as feat  # noqa: E402
import train_w4 as tw4  # noqa: E402

DEFAULT_FIG1_CSV = "runtime-output/pa1/diag/fig1_points.csv"
DEFAULT_FINAL_TEST_CSV = "experiments/results/pa1-final-test.csv"
DEFAULT_MANIFEST_CSV = "runtime-output/pa1/instances/manifest.csv"
DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_LABELS_DIR = "runtime-output/pa1/labels"
DEFAULT_W4_DIR = "runtime-output/pa1/w4"
DEFAULT_W4_SCORES_DIR = "runtime-output/pa1/w4/scores/test"
DEFAULT_PORTFOLIO_LOCKED = abp.DEFAULT_PORTFOLIO_LOCKED
DEFAULT_MATRIX_NPZ = abp.DEFAULT_MATRIX_NPZ
DEFAULT_W2_LOCKED = abp.DEFAULT_W2_LOCKED
DEFAULT_EXE = abp.DEFAULT_EXE
DEFAULT_OUT_DIR = "experiments/results/figures"
DEFAULT_META_OUT = "runtime-output/pa1/figures/summary.json"
DEFAULT_AFFINITY = 0x015
DEFAULT_DPI = 150
DEFAULT_INSTANCE_DPI = 125
MAX_PNG_BYTES = 500 * 1024

FREQ_CHAIN = (
    ("freq_sigma_0", "σ = 0"),
    ("freq_sigma_0.1", "σ = 0,1"),
    ("freq_sigma_0.2", "σ = 0,2"),
    ("freq_sigma_0.3", "σ = 0,3"),
)


def configure_matplotlib_style(font_scale=1.0):
    """Cấu hình kiểu chữ và giao diện matplotlib sạch, hỗ trợ đầy đủ tiếng Việt."""
    scale = float(font_scale)
    if scale <= 0.0:
        raise ValueError(f"font_scale phải dương, nhận: {font_scale}")
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10 if scale == 1.0 else 10.0 * scale,
            "axes.titlesize": 11 if scale == 1.0 else 11.0 * scale,
            "axes.labelsize": 10.5 if scale == 1.0 else 10.5 * scale,
            "xtick.labelsize": 9.5 if scale == 1.0 else 9.5 * scale,
            "ytick.labelsize": 9.5 if scale == 1.0 else 9.5 * scale,
            "legend.fontsize": 9 if scale == 1.0 else 9.0 * scale,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "svg.fonttype": "none",
        }
    )


def load_fig1_points(csv_path):
    """Đọc fig1_points.csv và gom các seed theo tên biến thể."""
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Không tìm thấy fig1_points.csv: {csv_path}")
    grouped = {}
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            variant = (row["variant"] or "").strip()
            if not variant:
                continue
            pt = {
                "seed": int(row["seed"]),
                "precision": float(row["mean_precision_at_nm"]),
                "ratio": float(row["mean_d_over_d_w0"]),
            }
            grouped.setdefault(variant, []).append(pt)
    if not grouped:
        raise ValueError(f"Tệp fig1_points.csv rỗng: {csv_path}")
    return grouped


def aggregate_variant_points(grouped):
    """Tính tọa độ trung bình (x = precision@(n - m), y = D/D_W0) qua các seed cho từng biến thể."""
    agg = {}
    for variant, pts in grouped.items():
        xs = np.array([p["precision"] for p in pts], dtype=np.float64)
        ys = np.array([p["ratio"] for p in pts], dtype=np.float64)
        agg[variant] = {
            "n_seeds": len(pts),
            "x_mean": float(np.mean(xs)),
            "y_mean": float(np.mean(ys)),
            "xs": xs.tolist(),
            "ys": ys.tolist(),
        }
    return agg


def _save_svg_lf(fig, out_svg):
    """Lưu tệp SVG với kết thúc dòng LF trên mọi hệ điều hành."""
    fig.savefig(out_svg)
    with open(out_svg, "rb") as f:
        raw = f.read()
    lf_bytes = raw.replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    if lf_bytes != raw:
        with open(out_svg, "wb") as f:
            f.write(lf_bytes)


def plot_precision_figure(
    fig1_csv,
    out_png,
    out_svg,
    dpi=DEFAULT_DPI,
    font_scale=1.0,
    figsize=None,
    write_svg=True,
):
    """Vẽ biểu đồ D/D_W0 theo precision@(n - m) từ dữ liệu chẩn đoán tập val."""
    scale = float(font_scale)
    configure_matplotlib_style(font_scale=scale)
    grouped = load_fig1_points(fig1_csv)
    agg = aggregate_variant_points(grouped)

    required = [v for v, _ in FREQ_CHAIN] + [
        "best_edges",
        "w0",
        "w4_best",
        "s0_unif",
        "neg_dist",
        "p_only",
    ]
    missing = [v for v in required if v not in agg]
    if missing:
        raise ValueError(f"Thiếu biến thể bắt buộc trong {fig1_csv}: {missing}")

    fig_size = (8.4, 5.4) if figsize is None else (float(figsize[0]), float(figsize[1]))
    compact_slide = scale != 1.0 or fig_size != (8.4, 5.4)
    fig, ax = plt.subplots(figsize=fig_size, dpi=dpi)

    # Đường tham chiếu ngang D/D_W0 = 1.0.
    ax.axhline(
        1.0,
        color="#6b7280",
        linestyle="--",
        linewidth=1.2,
        zorder=1,
        label="Mốc W0 (D/D_W0 = 1,0)" if compact_slide else "Mốc tham chiếu W0 (D / D_W0 = 1,0)",
    )

    # Đường nối freq + nhiễu theo sigma tăng dần (kèm các điểm seed riêng mờ phía sau).
    chain_x = [agg[v]["x_mean"] for v, _ in FREQ_CHAIN]
    chain_y = [agg[v]["y_mean"] for v, _ in FREQ_CHAIN]
    for v, _ in FREQ_CHAIN:
        if agg[v]["n_seeds"] > 1:
            ax.scatter(
                agg[v]["xs"],
                agg[v]["ys"],
                color="#0072B2",
                alpha=0.30,
                s=22,
                zorder=2,
                edgecolors="none",
            )
    ax.plot(
        chain_x,
        chain_y,
        color="#0072B2",
        linewidth=2.0,
        marker="o",
        markersize=7.2,
        markeredgecolor="white",
        markeredgewidth=0.9,
        zorder=4,
        label="freq + nhiễu Gaussian (σ)" if compact_slide else "Nhãn thật freq + nhiễu Gaussian (theo σ)",
    )

    # Gắn nhãn từng mức sigma tránh chồng chéo (đặc biệt giữa sigma=0 và sigma=0.1).
    sigma_offsets = {
        "freq_sigma_0": (-24, -12, "right", "top"),
        "freq_sigma_0.1": (-28, 6, "right", "bottom"),
        "freq_sigma_0.2": (-18, 12, "right", "bottom"),
        "freq_sigma_0.3": (12, -2, "left", "center"),
    }
    if compact_slide:
        sigma_offsets = {
            "freq_sigma_0": (-22, -14, "right", "top"),
            "freq_sigma_0.1": (-24, 1, "right", "center"),
            "freq_sigma_0.2": (-18, 10, "right", "bottom"),
            "freq_sigma_0.3": (10, -2, "left", "center"),
        }
    for v, label_txt in FREQ_CHAIN:
        dx, dy, ha, va = sigma_offsets[v]
        ax.annotate(
            f"freq ({label_txt})",
            xy=(agg[v]["x_mean"], agg[v]["y_mean"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.8 if scale == 1.0 else 8.6 * scale,
            color="#005587",
            ha=ha,
            va=va,
            arrowprops={"arrowstyle": "-", "color": "#7aaed0", "lw": 0.8},
        )

    # Hiển thị các seed mờ của s0_unif.
    if agg["s0_unif"]["n_seeds"] > 1:
        ax.scatter(
            agg["s0_unif"]["xs"],
            agg["s0_unif"]["ys"],
            color="#9467bd",
            alpha=0.25,
            s=18,
            zorder=2,
            edgecolors="none",
        )

    # Các điểm mốc chính với ký hiệu và màu phân biệt rõ (bảng màu thân thiện mù màu).
    marker_specs = [
        ("best_edges", "best_edges", "best_edges (cạnh của nghiệm PyVRP tốt nhất)", "#009E73", "*", 165, (14, 38), "right", "bottom", 6),
        ("w0", "W0", "W0 (s0 cổ điển)", "#111827", "s", 56, (-18, -24), "right", "top", 5),
        ("w4_best", "w4_best", "w4_best (s0/dbar + 0,1·p)", "#E69F00", "D", 66, (20, -24), "left", "top", 6),
        ("s0_unif", "s0_unif", "s0_unif (nhiễu đều, 10 seed)", "#9467bd", "^", 62, (14, 24), "left", "bottom", 7),
        ("neg_dist", "neg_dist", "neg_dist (−d_ij)", "#CC79A7", "v", 70, (-12, 14), "right", "bottom", 5),
        ("p_only", "p_only", "p_only (chỉ dùng xác suất p)", "#D55E00", "P", 84, (12, 10), "left", "bottom", 5),
    ]
    if compact_slide:
        marker_specs = [
            ("best_edges", "best_edges", "best_edges (PyVRP tốt nhất)", "#009E73", "*", 175, (14, 52), "right", "bottom", 6),
            ("w0", "W0", "W0 (s0 cổ điển)", "#111827", "s", 60, (-2, -18), "center", "top", 5),
            ("w4_best", "w4_best", "w4_best (s0/dbar + 0,1·p)", "#E69F00", "D", 70, (28, -18), "left", "top", 6),
            ("s0_unif", "s0_unif", "s0_unif (nhiễu đều, 10 seed)", "#9467bd", "^", 66, (6, 20), "left", "bottom", 7),
            ("neg_dist", "neg_dist", "neg_dist (−d_ij)", "#CC79A7", "v", 74, (6, -16), "center", "top", 5),
            ("p_only", "p_only", "p_only (chỉ xác suất p)", "#D55E00", "P", 88, (10, -2), "left", "center", 5),
        ]
    for key, short_name, label_txt, color, marker, size, offset, ha, va, zord in marker_specs:
        x = agg[key]["x_mean"]
        y = agg[key]["y_mean"]
        ax.scatter(
            [x],
            [y],
            color=color,
            marker=marker,
            s=size,
            edgecolors="white",
            linewidths=0.8,
            zorder=zord,
            label=label_txt,
        )
        ax.annotate(
            f"{short_name}\n({x:.2f}; {y:.3f})",
            xy=(x, y),
            xytext=offset,
            textcoords="offset points",
            fontsize=8.3 if scale == 1.0 else 8.1 * scale,
            color=color if color != "#E69F00" else "#9a6700",
            ha=ha,
            va=va,
            arrowprops={"arrowstyle": "-", "color": "#9ca3af", "lw": 0.75},
        )

    ax.set_xlim(0.18 if not compact_slide else 0.16, 1.07 if not compact_slide else 1.09)
    ax.set_ylim(0.91 if not compact_slide else 0.87, 1.46 if not compact_slide else 1.56)
    ax.set_xlabel("Độ chính xác cạnh trung bình precision@(n − m)")
    if compact_slide:
        ax.set_ylabel("Tỷ số quãng đường TB D / D_W0\n(nhỏ hơn là tốt hơn)")
        ax.set_title(
            "Chẩn đoán thứ tự ghép trên tập kiểm định (n = 100):\nD / D_W0 theo precision@(n − m)",
            pad=8,
        )
    else:
        ax.set_ylabel("Tỷ số quãng đường trung bình D / D_W0 (nhỏ hơn là tốt hơn)")
        ax.set_title(
            "Chẩn đoán thứ tự ghép trên tập kiểm định (n = 100): D / D_W0 theo precision@(n − m)",
            pad=10,
        )
    ax.grid(True, linestyle=":", linewidth=0.7, color="#d1d5db", alpha=0.85)
    legend_kwargs = {"loc": "upper left", "frameon": True, "framealpha": 0.92, "edgecolor": "#e5e7eb", "ncol": 1}
    if compact_slide:
        legend_kwargs["fontsize"] = 7.6 * scale
        legend_kwargs["labelspacing"] = 0.25
        legend_kwargs["handletextpad"] = 0.4
        legend_kwargs["borderpad"] = 0.3
    ax.legend(**legend_kwargs)

    fig.tight_layout()
    save_paths = [out_png] + ([out_svg] if write_svg and out_svg else [])
    for path in save_paths:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    if write_svg and out_svg:
        _save_svg_lf(fig, out_svg)
    plt.close(fig)

    png_size = os.path.getsize(out_png)
    if png_size == 0 or png_size >= MAX_PNG_BYTES:
        raise RuntimeError(f"Kích thước PNG bất thường ({png_size} byte): {out_png}")

    return {
        "png": out_png,
        "svg": out_svg if (write_svg and out_svg) else None,
        "png_bytes": png_size,
        "svg_bytes": os.path.getsize(out_svg) if (write_svg and out_svg) else 0,
        "points_summary": {k: {"x": agg[k]["x_mean"], "y": agg[k]["y_mean"]} for k in required},
    }


def _instance_sort_key(rec):
    """Khóa sắp xếp phá hòa theo chỉ số instance nhỏ hơn (tất định)."""
    if "instance_index" in rec and rec["instance_index"] is not None:
        return (0, int(rec["instance_index"]), str(rec["instance"]))
    name = str(rec["instance"])
    m = re.search(r"(\d+)", name)
    if m:
        return (0, int(m.group(1)), name)
    return (1, 0, name)


def select_illustration_instance(records, max_customers=60):
    """Chọn tất định một instance test tiêu biểu theo quy tắc gần trung vị (D_W4 - D_port10)/D_W0.

    Quy tắc:
    1) Tính trung vị của (D_W4 - D_port10) / D_W0 trên toàn bộ các instance test có D_W4 > D_port10.
    2) Lọc các ứng viên thỏa đồng thời:
       - n <= max_customers;
       - cấu hình tốt nhất của portfolio k = 10 không phải W0 = (1, 0, 0);
       - D_W4 > D_port10 và D_W2 > D_port10.
    3) Chọn ứng viên có |(D_W4 - D_port10)/D_W0 - median| nhỏ nhất; hòa chọn chỉ số instance nhỏ hơn.
    """
    ratios_w4_gt_port10 = []
    for rec in records:
        d_w0 = float(rec["d_w0"])
        d_w4 = float(rec["d_w4"])
        d_port10 = float(rec["d_port10"])
        if not (math.isfinite(d_w0) and d_w0 > 0.0):
            raise ValueError(f"D_W0 không hợp lệ cho {rec.get('instance')}: {d_w0}")
        if d_w4 > d_port10:
            ratios_w4_gt_port10.append((d_w4 - d_port10) / d_w0)

    if not ratios_w4_gt_port10:
        raise ValueError("Không có instance test nào thỏa D_W4 > D_port10 để tính trung vị.")

    median_ratio = float(np.median(ratios_w4_gt_port10))

    candidates = []
    for rec in records:
        n_cust = int(rec["customers"])
        d_w0 = float(rec["d_w0"])
        d_w2 = float(rec["d_w2"])
        d_w4 = float(rec["d_w4"])
        d_port10 = float(rec["d_port10"])
        port10_is_w0 = bool(rec["port10_is_w0"])

        if n_cust > max_customers:
            continue
        if port10_is_w0:
            continue
        if not (d_w4 > d_port10 and d_w2 > d_port10):
            continue

        rel_diff = (d_w4 - d_port10) / d_w0
        abs_diff_to_median = abs(rel_diff - median_ratio)
        cand = dict(rec)
        cand["delta_w4_minus_port10"] = float(d_w4 - d_port10)
        cand["rel_diff_w4_vs_port10"] = float(rel_diff)
        cand["abs_diff_to_median"] = float(abs_diff_to_median)
        candidates.append(cand)

    if not candidates:
        raise ValueError("Không tìm thấy instance test nào thỏa mãn điều kiện chọn hình minh họa.")

    # Làm tròn đến 12 chữ số thập phân để tránh nhiễu 1-ULP phá hòa sai khi khoảng cách tới trung vị bằng nhau.
    candidates.sort(key=lambda c: (round(c["abs_diff_to_median"], 12), _instance_sort_key(c)))
    stats = {
        "median_rel_diff_w4_vs_port10": median_ratio,
        "num_w4_gt_port10": len(ratios_w4_gt_port10),
        "num_eligible": len(candidates),
    }
    return candidates[0], candidates[:5], stats


def _load_test_port10_winner_is_w0(portfolio_locked, matrix_npz):
    """Xác định cho từng instance test xem cấu hình thắng của portfolio k = 10 có phải W0 = (1, 0, 0) hay không."""
    portfolio_configs, _ = abp.load_locked_portfolio_exact(portfolio_locked, matrix_npz)
    cols = [int(cfg["col_idx"]) for cfg in portfolio_configs]
    with np.load(matrix_npz, allow_pickle=False) as data:
        splits = np.asarray(data["splits"], dtype=str)
        test_mask = splits == "test"
        if not np.any(test_mask):
            raise ValueError(f"Không có hàng split='test' trong {matrix_npz}")
        test_instances = [str(x) for x in data["instances"][test_mask]]
        cost_10 = np.asarray(data["cost"], dtype=np.int64)[test_mask][:, cols]
        routes_10 = np.asarray(data["routes"], dtype=np.int16)[test_mask][:, cols]

    _, winners = abp.count_portfolio_composition(
        cost_10, portfolio_configs, routes_matrix=routes_10, tie_break_routes=True
    )
    # load_locked_portfolio_exact đã xác minh rank 1 (chỉ số 0) là W0 = (1, 0, 0).
    return {
        inst: {
            "port10_is_w0": (int(win_idx) == 0),
            "port10_rank": int(portfolio_configs[win_idx]["rank"]),
        }
        for inst, win_idx in zip(test_instances, winners)
    }


def pick_illustration_instance(
    final_test_csv,
    manifest_csv,
    portfolio_locked=DEFAULT_PORTFOLIO_LOCKED,
    matrix_npz=DEFAULT_MATRIX_NPZ,
    max_customers=60,
):
    """Đọc dữ liệu test và chọn instance minh họa theo quy tắc trung vị (D_W4 - D_port10) / D_W0."""
    if not os.path.isfile(final_test_csv):
        raise FileNotFoundError(f"Không tìm thấy pa1-final-test.csv: {final_test_csv}")
    if not os.path.isfile(manifest_csv):
        raise FileNotFoundError(f"Không tìm thấy manifest.csv: {manifest_csv}")

    manifest = {}
    with open(manifest_csv, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if (row.get("split") or "").strip() != "test":
                continue
            inst = (row.get("instance") or "").strip()
            manifest[inst] = {
                "customers": int(row["customers"]),
                "capacity": int(row["capacity"]),
                "depot_mode": (row["depot_mode"] or "").strip(),
                "customer_mode": (row["customer_mode"] or "").strip(),
                "demand_mode": (row["demand_mode"] or "").strip(),
            }

    scores = {}
    with open(final_test_csv, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            inst = (row["instance"] or "").strip()
            method = (row["method"] or "").strip()
            scores.setdefault(inst, {})[method] = {
                "total_distance": float(row["total_distance"]),
                "num_routes": int(row["num_routes"]),
            }

    winner_info = None
    if portfolio_locked is not None and matrix_npz is not None:
        winner_info = _load_test_port10_winner_is_w0(portfolio_locked, matrix_npz)

    records = []
    for inst in sorted(manifest):
        meta = manifest[inst]
        m_map = scores.get(inst, {})
        if any(m not in m_map for m in ("W0", "W2", "W4", "portfolio_k10")):
            continue
        d_w0 = m_map["W0"]["total_distance"]
        d_w2 = m_map["W2"]["total_distance"]
        d_w4 = m_map["W4"]["total_distance"]
        d_port10 = m_map["portfolio_k10"]["total_distance"]
        if winner_info is not None:
            if inst not in winner_info:
                raise KeyError(f"Thiếu instance {inst} trong matrix.npz.")
            port10_is_w0 = winner_info[inst]["port10_is_w0"]
        else:
            port10_is_w0 = not (d_port10 < d_w0)

        records.append(
            {
                "instance": inst,
                "customers": meta["customers"],
                "capacity": meta["capacity"],
                "depot_mode": meta["depot_mode"],
                "customer_mode": meta["customer_mode"],
                "demand_mode": meta["demand_mode"],
                "d_w0": d_w0,
                "d_w2": d_w2,
                "d_w4": d_w4,
                "d_port10": d_port10,
                "port10_is_w0": port10_is_w0,
                "expected": {m: m_map[m] for m in ("W0", "W2", "W4", "portfolio_k10")},
            }
        )

    return select_illustration_instance(records, max_customers=max_customers)


def find_w4_false_positive_edges(pairs, p_scores, best_routes):
    """Tìm các cạnh khách-khách trong top-(n - m) theo xác suất p của W4 nhưng không thuộc nghiệm PyVRP tốt nhất."""
    best_edges_list = dw4.extract_route_customer_edges(best_routes)
    best_edges_set = set(best_edges_list)
    if len(best_edges_set) != len(best_edges_list):
        raise ValueError("Trùng cạnh khách-khách trong best_routes của nhãn PyVRP.")
    k = len(best_edges_set)
    pairs_arr = np.asarray(pairs, dtype=np.int64)
    if k == 0 or pairs_arr.shape[0] == 0:
        return [], k
    order = dw4.sort_candidate_indices(pairs_arr, p_scores)
    top_idx = order[: min(k, len(order))]
    fp_edges = []
    for idx in top_idx:
        a, b = int(pairs_arr[idx, 0]), int(pairs_arr[idx, 1])
        edge = (a, b) if a < b else (b, a)
        if edge not in best_edges_set:
            fp_edges.append(edge)
    return fp_edges, k


def compute_w4_false_positive_edges(vrp_instance, label_path, w4_dir):
    """Dự đoán xác suất p từ mô hình W4 (dùng diagnose_w4 và train_w4) và trích cạnh dương tính giả top-(n - m)."""
    if not os.path.isfile(label_path):
        raise FileNotFoundError(f"Không tìm thấy tệp nhãn PyVRP: {label_path}")
    with open(label_path, "r", encoding="utf-8") as f:
        label_data = json.load(f)
    if "best_routes" not in label_data:
        raise ValueError(f"Tệp nhãn thiếu trường best_routes: {label_path}")

    model, model_type = dw4.load_w4_model_and_type(w4_dir)
    inst_feat = feat.extract_instance_features(vrp_instance)
    raw_p = tw4.predict_raw_score(model, model_type, inst_feat["X"])
    p_clipped = tw4.clip_edge_probability(raw_p)
    return find_w4_false_positive_edges(inst_feat["pairs"], p_clipped, label_data["best_routes"])


def run_solver_full_json(exe, vrp_path, method_args, expected_mask=DEFAULT_AFFINITY, timeout=60.0):
    """Chạy routecraft và trả về toàn bộ JSON nghiệm (bao gồm danh sách tuyến), có ghim CPU và kiểm chứng."""
    cmd = [exe, "solve", "--input", vrp_path, "--format", "json"] + list(method_args)
    popen_kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt" and expected_mask is not None:
        popen_kwargs["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS

    proc = subprocess.Popen(cmd, **popen_kwargs)
    try:
        if expected_mask is not None and os.name == "nt":
            ev._verify_worker_process(proc, expected_mask)
        stdout, stderr = proc.communicate(timeout=timeout)
    except Exception:
        proc.kill()
        proc.communicate()
        raise

    if proc.returncode != 0:
        raise RuntimeError(f"Solver trả mã {proc.returncode}: {stderr.strip()[:200]}")
    data = json.loads(stdout)
    if not data.get("feasible"):
        raise RuntimeError(f"Nghiệm không khả thi cho {vrp_path} với {method_args}")
    return data


def solve_instance_four_methods(
    exe,
    vrp_path,
    w4_score_path,
    w2_params,
    portfolio_configs,
    expected_mask=DEFAULT_AFFINITY,
):
    """Giải một instance test theo W0, W2, W4 và portfolio k = 10 để lấy các tuyến vẽ hình."""
    if not os.path.isfile(vrp_path):
        raise FileNotFoundError(f"Không tìm thấy tệp .vrp: {vrp_path}")
    if not os.path.isfile(w4_score_path):
        raise FileNotFoundError(f"Không tìm thấy tệp điểm W4: {w4_score_path}")

    w0_sol = run_solver_full_json(exe, vrp_path, ["--method", "cw"], expected_mask=expected_mask)
    w2_args = [
        "--method",
        "cw",
        "--lambda",
        abp.format_param_cli(w2_params[0]),
        "--mu",
        abp.format_param_cli(w2_params[1]),
        "--nu",
        abp.format_param_cli(w2_params[2]),
    ]
    w2_sol = run_solver_full_json(exe, vrp_path, w2_args, expected_mask=expected_mask)
    w4_sol = run_solver_full_json(
        exe,
        vrp_path,
        ["--method", "cw-scores", "--scores", w4_score_path],
        expected_mask=expected_mask,
    )

    p10_cands = []
    for cfg in portfolio_configs:
        c_args = [
            "--method",
            "cw",
            "--lambda",
            abp.format_param_cli(cfg["exact_lambda"]),
            "--mu",
            abp.format_param_cli(cfg["exact_mu"]),
            "--nu",
            abp.format_param_cli(cfg["exact_nu"]),
        ]
        sol = run_solver_full_json(exe, vrp_path, c_args, expected_mask=expected_mask)
        p10_cands.append(
            {
                "rank": cfg["rank"],
                "rank_idx": cfg["rank_idx"],
                "col_idx": cfg["col_idx"],
                "lambda": cfg["lambda"],
                "mu": cfg["mu"],
                "nu": cfg["nu"],
                "total_distance": float(sol["total_distance"]),
                "num_routes": int(sol["num_routes"]),
                "solution": sol,
            }
        )
    best_p10 = abp.select_best_of_k(p10_cands)

    return {
        "W0": w0_sol,
        "W2": w2_sol,
        "W4": w4_sol,
        "portfolio_k10": best_p10["solution"],
        "portfolio_k10_config": {
            "rank": best_p10["rank"],
            "col_idx": best_p10["col_idx"],
            "lambda": best_p10["lambda"],
            "mu": best_p10["mu"],
            "nu": best_p10["nu"],
        },
    }


def plot_instance_routes_figure(
    vrp_instance,
    instance_meta,
    solutions,
    out_png,
    out_svg,
    dpi=DEFAULT_INSTANCE_DPI,
    w4_fp_edges=None,
    font_scale=1.0,
    figsize=None,
    panel_keys=None,
    write_svg=True,
):
    """Vẽ hình tuyến đường (mặc định 2x2: W0, W2, W4, portfolio k=10) trên cùng hệ tọa độ."""
    scale = float(font_scale)
    configure_matplotlib_style(font_scale=scale)
    coords = vrp_instance.coords
    depot = coords[0]
    customers = coords[1:]

    xmin, ymin = np.min(coords, axis=0)
    xmax, ymax = np.max(coords, axis=0)
    span_x = max(xmax - xmin, 1.0)
    span_y = max(ymax - ymin, 1.0)
    pad_x = 0.06 * span_x
    pad_y = 0.06 * span_y

    palette = [
        "#1f77b4",
        "#ff7f0e",
        "#2ca02c",
        "#d62728",
        "#9467bd",
        "#8c564b",
        "#e377c2",
        "#17becf",
        "#bcbd22",
        "#393b79",
        "#ad494a",
        "#637939",
    ]

    p10_cfg = solutions["portfolio_k10_config"]
    all_panels = [
        ("W0", "W0 (Clarke–Wright gốc)"),
        ("W2", "W2 (tham số toàn cục)"),
        ("W4", "W4 (điểm cạnh học máy)"),
        (
            "portfolio_k10",
            f"Danh mục k = 10 (rank {p10_cfg['rank']}: "
            f"λ={p10_cfg['lambda']:.1f}, μ={p10_cfg['mu']:.1f}, ν={p10_cfg['nu']:.1f})",
        ),
    ]
    panel_map = dict(all_panels)
    if panel_keys is None:
        panels = all_panels
    else:
        panels = []
        for k in panel_keys:
            if k not in panel_map:
                raise ValueError(f"Panel không hợp lệ: {k} (chỉ hỗ trợ {list(panel_map)})")
            panels.append((k, panel_map[k]))
        if not panels:
            raise ValueError("Danh sách panel không được rỗng.")

    n_panels = len(panels)
    is_default_layout = (panel_keys is None and scale == 1.0 and figsize is None)
    if n_panels == 4:
        nrows, ncols = 2, 2
        default_size = (8.4, 9.5)
    elif n_panels == 2:
        nrows, ncols = 1, 2
        default_size = (6.4, 4.3)
    elif n_panels == 1:
        nrows, ncols = 1, 1
        default_size = (4.6, 4.8)
    else:
        nrows, ncols = 1, n_panels
        default_size = (3.4 * n_panels, 4.3)

    fig_size = default_size if figsize is None else (float(figsize[0]), float(figsize[1]))
    fig, axes = plt.subplots(nrows, ncols, figsize=fig_size, dpi=dpi, sharex=True, sharey=True)
    axes_arr = np.atleast_2d(axes)
    axes_flat = axes_arr.ravel()

    w0_dist = float(solutions["W0"]["total_distance"])
    for ax, (m_key, m_label) in zip(axes_flat, panels):
        sol = solutions[m_key]
        routes = sol["routes"]
        dist = float(sol["total_distance"])
        n_routes = int(sol["num_routes"])
        delta_w0 = (dist - w0_dist) / w0_dist * 100.0

        # Vẽ từng tuyến đường bằng màu riêng biệt.
        for r_idx, route in enumerate(routes):
            color = palette[r_idx % len(palette)]
            pts = coords[route]
            ax.plot(
                pts[:, 0],
                pts[:, 1],
                color=color,
                linewidth=1.55,
                alpha=0.88,
                zorder=2,
            )
            cust_idx = [node for node in route if node != 0]
            if cust_idx:
                c_pts = coords[cust_idx]
                ax.scatter(
                    c_pts[:, 0],
                    c_pts[:, 1],
                    color=color,
                    s=26,
                    edgecolors="white",
                    linewidths=0.6,
                    zorder=4,
                )

        # Ở panel W4, đánh dấu các cạnh dương tính giả trong top-(n - m) theo p bằng nét đứt xám.
        if m_key == "W4" and w4_fp_edges:
            for a, b in w4_fp_edges:
                ax.plot(
                    [coords[a, 0], coords[b, 0]],
                    [coords[a, 1], coords[b, 1]],
                    color="#4b5563",
                    linestyle=(0, (4, 2.5)),
                    linewidth=1.8,
                    alpha=0.95,
                    zorder=3.5,
                )

        # Vẽ kho (depot) nổi bật ở lớp trên cùng.
        ax.scatter(
            [depot[0]],
            [depot[1]],
            color="#dc2626",
            marker="*",
            s=190,
            edgecolors="#111827",
            linewidths=0.9,
            zorder=6,
            label="Kho (depot)",
        )

        ax.set_xlim(xmin - pad_x, xmax + pad_x)
        ax.set_ylim(ymin - pad_y, ymax + pad_y)
        ax.set_aspect("equal", adjustable="box")
        ax.grid(True, linestyle=":", linewidth=0.6, color="#d1d5db", alpha=0.8)
        if is_default_layout:
            ax.set_title(
                f"{m_label}\nQuãng đường D = {dist:.0f} ({delta_w0:+.2f}% vs W0) | {n_routes} tuyến",
                fontsize=9.4,
                pad=6,
            )
        else:
            if m_key == "portfolio_k10":
                title_txt = (
                    f"Danh mục k = 10 (rank {p10_cfg['rank']})\n"
                    f"D = {dist:.0f} ({delta_w0:+.2f}% vs W0)\n"
                    f"λ={p10_cfg['lambda']:.1f}, μ={p10_cfg['mu']:.1f}, ν={p10_cfg['nu']:.1f} | {n_routes} tuyến"
                )
            else:
                title_txt = (
                    f"{m_label}\n"
                    f"D = {dist:.0f} ({delta_w0:+.2f}% vs W0)\n"
                    f"{n_routes} tuyến"
                )
            ax.set_title(
                title_txt,
                fontsize=8.6 * scale,
                pad=5,
            )

    for ax in axes_arr[-1, :]:
        ax.set_xlabel("Tọa độ X", labelpad=3 if not is_default_layout else 4)
    for ax in axes_arr[:, 0]:
        ax.set_ylabel("Tọa độ Y", labelpad=3 if not is_default_layout else 4)

    # Chú giải chung đặt phía dưới bố cục panel.
    show_w4_fp_legend = (w4_fp_edges is not None) and any(k == "W4" for k, _ in panels)
    handles = [
        plt.Line2D(
            [0],
            [0],
            marker="*",
            color="w",
            markerfacecolor="#dc2626",
            markeredgecolor="#111827",
            markersize=12,
            label="Kho (depot, chỉ số 0)",
        ),
        plt.Line2D(
            [0],
            [0],
            marker="o",
            color="w",
            markerfacecolor="#4b5563",
            markeredgecolor="white",
            markersize=7,
            label=f"Khách hàng (n = {len(customers)}, màu theo tuyến)",
        ),
    ]
    if show_w4_fp_legend:
        handles.append(
            plt.Line2D(
                [0],
                [0],
                color="#4b5563",
                linestyle=(0, (4, 2.5)),
                linewidth=1.8,
                label=f"Dương tính giả top-(n − m) theo p của W4 ({len(w4_fp_edges)} cạnh, panel W4)",
            )
        )
    if is_default_layout:
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=2,
            frameon=True,
            framealpha=0.95,
            edgecolor="#e5e7eb",
            bbox_to_anchor=(0.5, 0.008),
        )
    else:
        fig.legend(
            handles=handles,
            loc="lower center",
            ncol=1 if n_panels <= 2 else 2,
            frameon=True,
            framealpha=0.95,
            edgecolor="#e5e7eb",
            fontsize=8.3 * scale,
            labelspacing=0.25,
            borderpad=0.35,
            bbox_to_anchor=(0.5, 0.01),
        )

    depot_desc = {"C": "tâm (C)", "E": "lệch góc (E)", "R": "ngẫu nhiên (R)"}.get(
        instance_meta["depot_mode"], instance_meta["depot_mode"]
    )
    cust_desc = {"C": "gom cụm (C)", "R": "ngẫu nhiên (R)", "RC": "hỗn hợp (RC)"}.get(
        instance_meta["customer_mode"], instance_meta["customer_mode"]
    )
    if is_default_layout:
        fig.suptitle(
            f"Minh họa tuyến trên {instance_meta['instance']} "
            f"(n = {instance_meta['customers']}, Q = {vrp_instance.capacity}, "
            f"kho: {depot_desc}, khách: {cust_desc})",
            fontsize=11.0,
            y=0.985,
        )
        bottom_margin = 0.105 if show_w4_fp_legend else 0.075
        fig.subplots_adjust(
            left=0.09,
            right=0.98,
            top=0.91,
            bottom=bottom_margin,
            hspace=0.22,
            wspace=0.14,
        )
    else:
        fig.suptitle(
            f"{instance_meta['instance']} (n={instance_meta['customers']}, Q={vrp_instance.capacity}, "
            f"kho {instance_meta['depot_mode']}, khách {instance_meta['customer_mode']})",
            fontsize=9.6 * scale,
            y=0.975,
        )
        if nrows == 1:
            bottom_margin = 0.30 if show_w4_fp_legend else 0.22
            fig.subplots_adjust(
                left=0.14,
                right=0.97,
                top=0.75,
                bottom=bottom_margin,
                wspace=0.18,
            )
        else:
            bottom_margin = 0.12 if show_w4_fp_legend else 0.08
            fig.subplots_adjust(
                left=0.10,
                right=0.98,
                top=0.88,
                bottom=bottom_margin,
                hspace=0.28,
                wspace=0.14,
            )

    save_paths = [out_png] + ([out_svg] if write_svg and out_svg else [])
    for path in save_paths:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(out_png, dpi=dpi, pil_kwargs={"optimize": True, "compress_level": 9})
    if write_svg and out_svg:
        _save_svg_lf(fig, out_svg)
    plt.close(fig)

    png_size = os.path.getsize(out_png)
    if png_size == 0 or png_size >= MAX_PNG_BYTES:
        raise RuntimeError(f"Kích thước PNG bất thường ({png_size} byte): {out_png}")

    return {
        "png": out_png,
        "svg": out_svg if (write_svg and out_svg) else None,
        "png_bytes": png_size,
        "svg_bytes": os.path.getsize(out_svg) if (write_svg and out_svg) else 0,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fig1-csv", default=DEFAULT_FIG1_CSV)
    ap.add_argument("--final-test-csv", default=DEFAULT_FINAL_TEST_CSV)
    ap.add_argument("--manifest-csv", default=DEFAULT_MANIFEST_CSV)
    ap.add_argument("--instances-dir", default=DEFAULT_INSTANCES_DIR)
    ap.add_argument("--labels-dir", default=DEFAULT_LABELS_DIR)
    ap.add_argument("--w4-dir", default=DEFAULT_W4_DIR)
    ap.add_argument("--w4-scores-dir", default=DEFAULT_W4_SCORES_DIR)
    ap.add_argument("--portfolio-locked", default=DEFAULT_PORTFOLIO_LOCKED)
    ap.add_argument("--matrix", default=DEFAULT_MATRIX_NPZ)
    ap.add_argument("--w2-locked", default=DEFAULT_W2_LOCKED)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    ap.add_argument("--meta-out", default=DEFAULT_META_OUT)
    ap.add_argument("--affinity", default=hex(DEFAULT_AFFINITY))
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI)
    ap.add_argument("--instance-dpi", type=int, default=DEFAULT_INSTANCE_DPI)
    ap.add_argument("--font-scale", type=float, default=1.0)
    ap.add_argument("--precision-figsize", type=float, nargs=2, default=None, metavar=("W", "H"))
    ap.add_argument("--instance-figsize", type=float, nargs=2, default=None, metavar=("W", "H"))
    ap.add_argument("--instance-panels", default=None)
    ap.add_argument("--filename-suffix", default="")
    ap.add_argument("--no-svg", action="store_true")
    args = ap.parse_args(argv)

    for s in (sys.stdout, sys.stderr):
        s.reconfigure(errors="replace")

    mask = int(str(args.affinity), 0)
    cpu_policy = ev.pin_and_verify_current_process(mask=mask)

    exe = args.exe
    if os.name == "nt" and not exe.lower().endswith(".exe"):
        exe += ".exe"
    exe = os.path.abspath(exe)
    if not os.path.isfile(exe):
        raise FileNotFoundError(f"Không tìm thấy bộ giải Release: {exe}")

    suffix = args.filename_suffix or ""
    write_svg = not args.no_svg
    panel_keys = None
    if args.instance_panels:
        panel_keys = [p.strip() for p in args.instance_panels.split(",") if p.strip()]

    # Hình 1: D/D_W0 theo precision@(n - m).
    prec_png = os.path.join(args.out_dir, f"pa1-precision{suffix}.png")
    prec_svg = os.path.join(args.out_dir, f"pa1-precision{suffix}.svg") if write_svg else None
    prec_info = plot_precision_figure(
        args.fig1_csv,
        prec_png,
        prec_svg,
        dpi=args.dpi,
        font_scale=args.font_scale,
        figsize=tuple(args.precision_figsize) if args.precision_figsize else None,
        write_svg=write_svg,
    )
    print(
        f"Đã vẽ {prec_png} ({prec_info['png_bytes'] / 1024:.1f} KB)"
        + (f" và {prec_svg}" if prec_svg else ""),
        flush=True,
    )

    # Hình 2: 2x2 tuyến đường trên một instance test tiêu biểu.
    chosen, top5, selection_stats = pick_illustration_instance(
        args.final_test_csv,
        args.manifest_csv,
        portfolio_locked=args.portfolio_locked,
        matrix_npz=args.matrix,
        max_customers=60,
    )
    inst_name = chosen["instance"]
    vrp_path = os.path.join(args.instances_dir, "test", f"{inst_name}.vrp")
    label_path = os.path.join(args.labels_dir, "test", f"{inst_name}.json")
    w4_score_path = os.path.join(args.w4_scores_dir, f"{inst_name}.csv")
    portfolio_configs, _ = abp.load_locked_portfolio_exact(args.portfolio_locked, args.matrix)
    w2_params, _ = abp.load_w2_params(args.w2_locked)

    solutions = solve_instance_four_methods(
        exe=exe,
        vrp_path=vrp_path,
        w4_score_path=w4_score_path,
        w2_params=w2_params,
        portfolio_configs=portfolio_configs,
        expected_mask=mask,
    )

    # Kiểm chứng 4 nghiệm khớp pa1-final-test.csv.
    for m_key in ("W0", "W2", "W4", "portfolio_k10"):
        exp = chosen["expected"].get(m_key)
        if exp:
            got_d = float(solutions[m_key]["total_distance"])
            got_r = int(solutions[m_key]["num_routes"])
            if not (math.isclose(got_d, exp["total_distance"], abs_tol=1e-6) and got_r == exp["num_routes"]):
                raise RuntimeError(
                    f"Nghiệm {inst_name}/{m_key} lệch pa1-final-test.csv: "
                    f"nhận (D={got_d}, m={got_r}) vs kỳ vọng (D={exp['total_distance']}, m={exp['num_routes']})"
                )

    vrp_instance = feat.parse_vrp_file(vrp_path)
    w4_fp_edges, num_best_edges = compute_w4_false_positive_edges(
        vrp_instance=vrp_instance,
        label_path=label_path,
        w4_dir=args.w4_dir,
    )
    inst_png = os.path.join(args.out_dir, f"pa1-instance{suffix}.png")
    inst_svg = os.path.join(args.out_dir, f"pa1-instance{suffix}.svg") if write_svg else None
    inst_info = plot_instance_routes_figure(
        vrp_instance=vrp_instance,
        instance_meta=chosen,
        solutions=solutions,
        out_png=inst_png,
        out_svg=inst_svg,
        dpi=args.instance_dpi,
        w4_fp_edges=w4_fp_edges,
        font_scale=args.font_scale,
        figsize=tuple(args.instance_figsize) if args.instance_figsize else None,
        panel_keys=panel_keys,
        write_svg=write_svg,
    )
    print(
        f"Đã vẽ {inst_png} ({inst_info['png_bytes'] / 1024:.1f} KB)"
        + (f" và {inst_svg} " if inst_svg else " ")
        + f"[instance={inst_name}, n={chosen['customers']}, depot={chosen['depot_mode']}, "
        f"cust={chosen['customer_mode']}, (D_W4 - D_port10)/D_W0={chosen['rel_diff_w4_vs_port10']:.6f}, "
        f"median={selection_stats['median_rel_diff_w4_vs_port10']:.6f}, "
        f"w4_fp={len(w4_fp_edges)}/{num_best_edges}]",
        flush=True,
    )

    meta = {
        "cpu_policy": cpu_policy,
        "precision_figure": prec_info,
        "instance_figure": {
            "instance": inst_name,
            "customers": chosen["customers"],
            "capacity": vrp_instance.capacity,
            "depot_mode": chosen["depot_mode"],
            "customer_mode": chosen["customer_mode"],
            "demand_mode": chosen["demand_mode"],
            "delta_w4_minus_port10": chosen["delta_w4_minus_port10"],
            "rel_diff_w4_vs_port10": chosen["rel_diff_w4_vs_port10"],
            "abs_diff_to_median": chosen["abs_diff_to_median"],
            "selection_stats": selection_stats,
            "w4_fp_edge_count": len(w4_fp_edges),
            "pyvrp_best_edge_count": num_best_edges,
            "w4_fp_edges": [list(e) for e in w4_fp_edges],
            "top5_candidates": [
                {
                    "instance": c["instance"],
                    "customers": c["customers"],
                    "depot_mode": c["depot_mode"],
                    "customer_mode": c["customer_mode"],
                    "delta_w4_minus_port10": c["delta_w4_minus_port10"],
                    "rel_diff_w4_vs_port10": c["rel_diff_w4_vs_port10"],
                    "abs_diff_to_median": c["abs_diff_to_median"],
                }
                for c in top5
            ],
            "methods": {
                m_key: {
                    "total_distance": float(solutions[m_key]["total_distance"]),
                    "num_routes": int(solutions[m_key]["num_routes"]),
                }
                for m_key in ("W0", "W2", "W4", "portfolio_k10")
            },
            "portfolio_k10_config": solutions["portfolio_k10_config"],
            "files": inst_info,
        },
    }
    os.makedirs(os.path.dirname(os.path.abspath(args.meta_out)), exist_ok=True)
    with open(args.meta_out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
        f.write("\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
