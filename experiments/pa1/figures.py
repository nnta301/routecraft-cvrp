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
import evaluate as ev  # noqa: E402
import features as feat  # noqa: E402

DEFAULT_FIG1_CSV = "runtime-output/pa1/diag/fig1_points.csv"
DEFAULT_FINAL_TEST_CSV = "experiments/results/pa1-final-test.csv"
DEFAULT_MANIFEST_CSV = "runtime-output/pa1/instances/manifest.csv"
DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_W4_SCORES_DIR = "runtime-output/pa1/w4/scores/test"
DEFAULT_PORTFOLIO_LOCKED = abp.DEFAULT_PORTFOLIO_LOCKED
DEFAULT_MATRIX_NPZ = abp.DEFAULT_MATRIX_NPZ
DEFAULT_W2_LOCKED = abp.DEFAULT_W2_LOCKED
DEFAULT_EXE = abp.DEFAULT_EXE
DEFAULT_OUT_DIR = "experiments/results/figures"
DEFAULT_META_OUT = "runtime-output/pa1/figures/summary.json"
DEFAULT_AFFINITY = 0x015
DEFAULT_DPI = 150
MAX_PNG_BYTES = 500 * 1024

FREQ_CHAIN = (
    ("freq_sigma_0", "σ = 0"),
    ("freq_sigma_0.1", "σ = 0,1"),
    ("freq_sigma_0.2", "σ = 0,2"),
    ("freq_sigma_0.3", "σ = 0,3"),
)


def configure_matplotlib_style():
    """Cấu hình kiểu chữ và giao diện matplotlib sạch, hỗ trợ đầy đủ tiếng Việt."""
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.fontsize": 9,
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


def plot_precision_figure(fig1_csv, out_png, out_svg, dpi=DEFAULT_DPI):
    """Vẽ biểu đồ D/D_W0 theo precision@(n - m) từ dữ liệu chẩn đoán tập val."""
    configure_matplotlib_style()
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

    fig, ax = plt.subplots(figsize=(8.4, 5.4), dpi=dpi)

    # Đường tham chiếu ngang D/D_W0 = 1.0.
    ax.axhline(
        1.0,
        color="#6b7280",
        linestyle="--",
        linewidth=1.2,
        zorder=1,
        label="Mốc tham chiếu W0 (D / D_W0 = 1,0)",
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
        label="Nhãn thật freq + nhiễu Gaussian (theo σ)",
    )

    # Gắn nhãn từng mức sigma tránh chồng chéo (đặc biệt giữa sigma=0 và sigma=0.1).
    sigma_offsets = {
        "freq_sigma_0": (-24, -12, "right", "top"),
        "freq_sigma_0.1": (-28, 6, "right", "bottom"),
        "freq_sigma_0.2": (-18, 12, "right", "bottom"),
        "freq_sigma_0.3": (12, -2, "left", "center"),
    }
    for v, label_txt in FREQ_CHAIN:
        dx, dy, ha, va = sigma_offsets[v]
        ax.annotate(
            f"freq ({label_txt})",
            xy=(agg[v]["x_mean"], agg[v]["y_mean"]),
            xytext=(dx, dy),
            textcoords="offset points",
            fontsize=8.8,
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
        ("best_edges", "best_edges", "best_edges (nhãn tối ưu)", "#009E73", "*", 165, (14, 38), "right", "bottom", 6),
        ("w0", "W0", "W0 (s0 cổ điển)", "#111827", "s", 56, (-18, -24), "right", "top", 5),
        ("w4_best", "w4_best", "w4_best (s0/dbar + 0,1·p)", "#E69F00", "D", 66, (20, -24), "left", "top", 6),
        ("s0_unif", "s0_unif", "s0_unif (nhiễu đều, 10 seed)", "#9467bd", "^", 62, (14, 24), "left", "bottom", 7),
        ("neg_dist", "neg_dist", "neg_dist (−d_ij)", "#CC79A7", "v", 70, (-12, 14), "right", "bottom", 5),
        ("p_only", "p_only", "p_only (chỉ dùng xác suất p)", "#D55E00", "P", 84, (12, 10), "left", "bottom", 5),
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
            fontsize=8.3,
            color=color if color != "#E69F00" else "#9a6700",
            ha=ha,
            va=va,
            arrowprops={"arrowstyle": "-", "color": "#9ca3af", "lw": 0.75},
        )

    ax.set_xlim(0.18, 1.07)
    ax.set_ylim(0.91, 1.46)
    ax.set_xlabel("Độ chính xác cạnh trung bình precision@(n − m)")
    ax.set_ylabel("Tỷ số quãng đường trung bình D / D_W0 (nhỏ hơn là tốt hơn)")
    ax.set_title(
        "Chẩn đoán thứ tự ghép trên tập kiểm định (n = 100): D / D_W0 theo precision@(n − m)",
        pad=10,
    )
    ax.grid(True, linestyle=":", linewidth=0.7, color="#d1d5db", alpha=0.85)
    ax.legend(loc="upper left", frameon=True, framealpha=0.92, edgecolor="#e5e7eb", ncol=1)

    fig.tight_layout()
    for path in (out_png, out_svg):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    _save_svg_lf(fig, out_svg)
    plt.close(fig)

    png_size = os.path.getsize(out_png)
    if png_size == 0 or png_size >= MAX_PNG_BYTES:
        raise RuntimeError(f"Kích thước PNG bất thường ({png_size} byte): {out_png}")

    return {
        "png": out_png,
        "svg": out_svg,
        "png_bytes": png_size,
        "svg_bytes": os.path.getsize(out_svg),
        "points_summary": {k: {"x": agg[k]["x_mean"], "y": agg[k]["y_mean"]} for k in required},
    }


def pick_illustration_instance(final_test_csv, manifest_csv, max_customers=60):
    """Chọn một instance test có depot_mode='E' hoặc customer_mode='C', n <= max_customers với hiệu D_W4 - D_port10 lớn nhất."""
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

    candidates = []
    for inst, meta in manifest.items():
        if meta["customers"] > max_customers:
            continue
        if meta["depot_mode"] != "E" and meta["customer_mode"] != "C":
            continue
        m_map = scores.get(inst, {})
        if "W4" not in m_map or "portfolio_k10" not in m_map:
            continue
        diff = m_map["W4"]["total_distance"] - m_map["portfolio_k10"]["total_distance"]
        candidates.append(
            {
                "instance": inst,
                "delta_w4_minus_port10": float(diff),
                "customers": meta["customers"],
                "capacity": meta["capacity"],
                "depot_mode": meta["depot_mode"],
                "customer_mode": meta["customer_mode"],
                "demand_mode": meta["demand_mode"],
                "expected": {
                    m: m_map[m] for m in ("W0", "W2", "W4", "portfolio_k10") if m in m_map
                },
            }
        )

    if not candidates:
        raise ValueError("Không tìm thấy instance test nào thỏa mãn điều kiện chọn hình minh họa.")

    # Chọn hiệu D_W4 - D_port10 lớn nhất; phá hòa theo tên instance nhỏ hơn.
    candidates.sort(key=lambda c: (-c["delta_w4_minus_port10"], c["instance"]))
    return candidates[0], candidates[:5]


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
    dpi=DEFAULT_DPI,
):
    """Vẽ hình 2x2 tuyến đường (W0, W2, W4, portfolio k=10) trên cùng hệ tọa độ."""
    configure_matplotlib_style()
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
    panels = [
        ("W0", "W0 (Clarke–Wright gốc)"),
        ("W2", "W2 (tham số toàn cục)"),
        ("W4", "W4 (điểm cạnh học máy)"),
        (
            "portfolio_k10",
            f"Danh mục k = 10 (rank {p10_cfg['rank']}: "
            f"λ={p10_cfg['lambda']:.1f}, μ={p10_cfg['mu']:.1f}, ν={p10_cfg['nu']:.1f})",
        ),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(8.4, 9.2), dpi=dpi, sharex=True, sharey=True)
    axes_flat = axes.ravel()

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
        ax.set_title(
            f"{m_label}\nQuãng đường D = {dist:.0f} ({delta_w0:+.2f}% vs W0) | {n_routes} tuyến",
            fontsize=9.8,
            pad=6,
        )

    for ax in axes[1, :]:
        ax.set_xlabel("Tọa độ X")
    for ax in axes[:, 0]:
        ax.set_ylabel("Tọa độ Y")

    # Chú giải kho và khách hàng đặt ở góc dưới bên phải của hình đầu.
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
    fig.legend(
        handles=handles,
        loc="lower center",
        ncol=2,
        frameon=True,
        framealpha=0.95,
        edgecolor="#e5e7eb",
        bbox_to_anchor=(0.5, 0.01),
    )

    depot_desc = {"C": "tâm (C)", "E": "lệch góc (E)", "R": "ngẫu nhiên (R)"}.get(
        instance_meta["depot_mode"], instance_meta["depot_mode"]
    )
    cust_desc = {"C": "gom cụm (C)", "R": "ngẫu nhiên (R)", "RC": "hỗn hợp (RC)"}.get(
        instance_meta["customer_mode"], instance_meta["customer_mode"]
    )
    fig.suptitle(
        f"Minh họa tuyến trên {instance_meta['instance']} "
        f"(n = {instance_meta['customers']}, Q = {vrp_instance.capacity}, "
        f"kho: {depot_desc}, khách: {cust_desc})",
        fontsize=11.5,
        y=0.985,
    )
    fig.tight_layout(rect=[0.0, 0.05, 1.0, 0.955])

    for path in (out_png, out_svg):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    fig.savefig(out_png, dpi=dpi)
    _save_svg_lf(fig, out_svg)
    plt.close(fig)

    png_size = os.path.getsize(out_png)
    if png_size == 0 or png_size >= MAX_PNG_BYTES:
        raise RuntimeError(f"Kích thước PNG bất thường ({png_size} byte): {out_png}")

    return {
        "png": out_png,
        "svg": out_svg,
        "png_bytes": png_size,
        "svg_bytes": os.path.getsize(out_svg),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fig1-csv", default=DEFAULT_FIG1_CSV)
    ap.add_argument("--final-test-csv", default=DEFAULT_FINAL_TEST_CSV)
    ap.add_argument("--manifest-csv", default=DEFAULT_MANIFEST_CSV)
    ap.add_argument("--instances-dir", default=DEFAULT_INSTANCES_DIR)
    ap.add_argument("--w4-scores-dir", default=DEFAULT_W4_SCORES_DIR)
    ap.add_argument("--portfolio-locked", default=DEFAULT_PORTFOLIO_LOCKED)
    ap.add_argument("--matrix", default=DEFAULT_MATRIX_NPZ)
    ap.add_argument("--w2-locked", default=DEFAULT_W2_LOCKED)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR)
    ap.add_argument("--meta-out", default=DEFAULT_META_OUT)
    ap.add_argument("--affinity", default=hex(DEFAULT_AFFINITY))
    ap.add_argument("--dpi", type=int, default=DEFAULT_DPI)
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

    # Hình 1: D/D_W0 theo precision@(n - m).
    prec_png = os.path.join(args.out_dir, "pa1-precision.png")
    prec_svg = os.path.join(args.out_dir, "pa1-precision.svg")
    prec_info = plot_precision_figure(args.fig1_csv, prec_png, prec_svg, dpi=args.dpi)
    print(
        f"Đã vẽ {prec_png} ({prec_info['png_bytes'] / 1024:.1f} KB) và {prec_svg}",
        flush=True,
    )

    # Hình 2: 2x2 tuyến đường trên một instance test tiêu biểu.
    chosen, top5 = pick_illustration_instance(args.final_test_csv, args.manifest_csv, max_customers=60)
    inst_name = chosen["instance"]
    vrp_path = os.path.join(args.instances_dir, "test", f"{inst_name}.vrp")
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
    inst_png = os.path.join(args.out_dir, "pa1-instance.png")
    inst_svg = os.path.join(args.out_dir, "pa1-instance.svg")
    inst_info = plot_instance_routes_figure(
        vrp_instance=vrp_instance,
        instance_meta=chosen,
        solutions=solutions,
        out_png=inst_png,
        out_svg=inst_svg,
        dpi=args.dpi,
    )
    print(
        f"Đã vẽ {inst_png} ({inst_info['png_bytes'] / 1024:.1f} KB) và {inst_svg} "
        f"[instance={inst_name}, n={chosen['customers']}, depot={chosen['depot_mode']}, "
        f"cust={chosen['customer_mode']}, D_W4 - D_port10={chosen['delta_w4_minus_port10']:.0f}]",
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
            "top5_candidates": [
                {
                    "instance": c["instance"],
                    "customers": c["customers"],
                    "depot_mode": c["depot_mode"],
                    "customer_mode": c["customer_mode"],
                    "delta_w4_minus_port10": c["delta_w4_minus_port10"],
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
