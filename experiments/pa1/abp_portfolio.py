#!/usr/bin/env python3
"""Đánh giá danh mục tham số đã khóa (k = 3, k = 10) cùng W0, W2 trên 73 instance CVRPLIB A/B/P (ngoài miền, chỉ mô tả) và thống kê cơ cấu danh mục trên tập test."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
import datetime
import glob
import json
import math
import os
import subprocess
import sys
import threading
import time

import numpy as np

# Hỗ trợ nhập các mô-đun trong experiments/ và experiments/pa1/ khi chạy trực tiếp hoặc qua unittest.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_EXP_DIR = os.path.dirname(_THIS_DIR)
for _p in (_THIS_DIR, _EXP_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import evaluate as ev  # noqa: E402
import run_benchmark as rb  # noqa: E402

DEFAULT_INSTANCES_GLOB = "data/benchmarks/cvrplib/*/*.vrp"
DEFAULT_BKS_CSV = "data/benchmarks/cvrplib/bks.csv"
DEFAULT_BASELINE_CSV = "experiments/results/baseline-nn-cw.csv"
DEFAULT_W1_GRID_CSV = "experiments/results/w1-grid.csv"
DEFAULT_PORTFOLIO_LOCKED = "C:/Users/ADMIN/Documents/routecraft-cvrp-ag2/runtime-output/pa1/portfolio/locked.json"
DEFAULT_MATRIX_NPZ = "C:/Users/ADMIN/Documents/routecraft-cvrp-ag2/runtime-output/pa1/grid/matrix.npz"
DEFAULT_W2_LOCKED = "runtime-output/pa1/w2_kappa/locked.json"
DEFAULT_EXE = "build/Release/bin/Release/routecraft.exe"
DEFAULT_WORK_DIR = "runtime-output/pa1/abp"
DEFAULT_RESULTS_CSV = "experiments/results/pa1-abp-portfolio.csv"
DEFAULT_RESULTS_MD = "experiments/results/pa1-abp-portfolio.md"
DEFAULT_FIGURES_META = "runtime-output/pa1/figures/summary.json"

DEFAULT_AFFINITY = 0x015
DEFAULT_JOBS = 3
MAX_JOBS = 3
DEFAULT_TIMEOUT = 120.0
W2_DEFAULT_PARAMS = (1.169, 0.165, 1.141)

SET_ORDER = ("A", "B", "P")
METHOD_ORDER = ("W0", "W2", "portfolio_k3", "portfolio_k10", "W1-grid")
METHOD_LABELS = {
    "W0": "W0",
    "W2": "W2",
    "portfolio_k3": "portfolio k = 3",
    "portfolio_k10": "portfolio k = 10",
    "W1-grid": "W1-grid (oracle)",
}

RAW_RUN_COLUMNS = [
    "set",
    "instance",
    "config_id",
    "rank",
    "col_idx",
    "lambda",
    "mu",
    "nu",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

OUTPUT_CSV_COLUMNS = [
    "instance",
    "set",
    "customers",
    "k",
    "bks",
    "method",
    "total_distance",
    "num_routes",
    "gap_pct",
    "vehicles_minus_k",
    "selected_rank",
    "selected_col_idx",
    "status",
]


def get_git_commit_sha(cwd=None):
    """Lấy mã băm commit Git hiện tại (40 ký tự); trả về 'unknown' nếu lỗi."""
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


def format_param_cli(val):
    """Định dạng tham số dấu phẩy động bảo toàn chính xác IEEE-754 cho CLI."""
    fval = float(val)
    if fval == 0.0:
        return "0"
    return f"{fval:.17g}"


def compute_gap_pct(total_distance, bks):
    """Tính gap (%) so với BKS: (D - BKS) / BKS * 100."""
    d = float(total_distance)
    b = float(bks)
    if not (math.isfinite(d) and d > 0.0):
        raise ValueError(f"Quãng đường không hợp lệ: {total_distance}")
    if not (math.isfinite(b) and b > 0.0):
        raise ValueError(f"BKS không hợp lệ: {bks}")
    return (d - b) / b * 100.0


def compute_delta_pct(distance_a, distance_b):
    """Tính chênh lệch tương đối (%) của A so với B: (D_A - D_B) / D_B * 100."""
    da = float(distance_a)
    db = float(distance_b)
    if not (math.isfinite(da) and da > 0.0):
        raise ValueError(f"Quãng đường A không hợp lệ: {distance_a}")
    if not (math.isfinite(db) and db > 0.0):
        raise ValueError(f"Quãng đường B không hợp lệ: {distance_b}")
    return (da - db) / db * 100.0


def select_best_of_k(candidates):
    """Chọn ứng viên tốt nhất: quãng đường nhỏ nhất, hòa chọn ít tuyến hơn, rồi đứng trước trong thứ tự danh mục."""
    if not candidates:
        raise ValueError("Danh sách ứng viên best-of-k không được rỗng.")
    best = min(
        candidates,
        key=lambda c: (
            float(c["total_distance"]),
            int(c["num_routes"]),
            int(c["rank_idx"]),
        ),
    )
    return dict(best)


def count_portfolio_composition(cost_matrix, portfolio_configs, routes_matrix=None, tie_break_routes=False):
    """Đếm số instance mỗi cấu hình trong danh mục đạt best-of-k (mặc định phá hòa: đứng trước theo thứ tự)."""
    costs = np.asarray(cost_matrix, dtype=np.float64)
    if costs.ndim != 2:
        raise ValueError(f"cost_matrix phải là mảng 2 chiều, nhận shape={costs.shape}")
    n_inst, k_size = costs.shape
    if k_size != len(portfolio_configs):
        raise ValueError(
            f"Số cột cost_matrix ({k_size}) không khớp số cấu hình danh mục ({len(portfolio_configs)})."
        )
    if n_inst == 0:
        raise ValueError("cost_matrix không có hàng instance nào.")

    routes = None
    if tie_break_routes:
        if routes_matrix is None:
            raise ValueError("Cần routes_matrix khi bật tie_break_routes=True.")
        routes = np.asarray(routes_matrix, dtype=np.int64)
        if routes.shape != costs.shape:
            raise ValueError(f"Shape routes_matrix {routes.shape} != cost_matrix {costs.shape}")

    counts = [0] * k_size
    winners = []
    for i in range(n_inst):
        if tie_break_routes:
            best_j = min(range(k_size), key=lambda j: (float(costs[i, j]), int(routes[i, j]), j))
        else:
            best_j = min(range(k_size), key=lambda j: (float(costs[i, j]), j))
        counts[best_j] += 1
        winners.append(best_j)

    rows = []
    for j, cfg in enumerate(portfolio_configs):
        cnt = counts[j]
        rows.append(
            {
                "rank": int(cfg["rank"]),
                "col_idx": int(cfg["col_idx"]),
                "lambda": float(cfg["lambda"]),
                "mu": float(cfg["mu"]),
                "nu": float(cfg["nu"]),
                "win_count": int(cnt),
                "win_pct": cnt / n_inst * 100.0,
            }
        )
    return rows, winners


def load_locked_portfolio_exact(locked_json_path, matrix_npz_path):
    """Đọc danh mục k=3, k=10 đã khóa và lấy đúng tọa độ float64 từ matrix.npz để tránh lệch 1-ULP."""
    if not os.path.isfile(locked_json_path):
        raise FileNotFoundError(f"Không tìm thấy locked.json của danh mục: {locked_json_path}")
    if not os.path.isfile(matrix_npz_path):
        raise FileNotFoundError(f"Không tìm thấy matrix.npz: {matrix_npz_path}")

    with open(locked_json_path, "r", encoding="utf-8") as f:
        locked = json.load(f)

    k3 = list(locked["portfolio_k3"])
    k10 = list(locked["portfolio_k10"])
    greedy = list(locked.get("greedy_order", []))
    if len(k3) != 3 or len(k10) != 10:
        raise ValueError(f"Kích thước danh mục khóa không hợp lệ: k3={len(k3)}, k10={len(k10)}")
    if k3 != k10[:3]:
        raise ValueError("portfolio_k3 không phải tiền tố 3 phần tử đầu của portfolio_k10.")
    if greedy and greedy[:10] != k10:
        raise ValueError("portfolio_k10 không khớp 10 phần tử đầu của greedy_order.")

    with np.load(matrix_npz_path, allow_pickle=False) as data:
        params = np.asarray(data["params"], dtype=np.float64).copy()

    exact_configs = []
    for idx, cfg in enumerate(k10):
        col_idx = int(cfg["col_idx"])
        rank = int(cfg["rank"])
        if rank != idx + 1:
            raise ValueError(f"Thứ tự rank không liên tiếp tại vị trí {idx}: rank={rank}")
        exact_vec = params[col_idx]
        locked_vec = np.array([float(cfg["lambda"]), float(cfg["mu"]), float(cfg["nu"])], dtype=np.float64)
        if not np.allclose(exact_vec, locked_vec, atol=1e-9):
            raise ValueError(
                f"Tọa độ matrix.npz tại col={col_idx} lệch locked.json: "
                f"matrix={exact_vec.tolist()} vs locked={locked_vec.tolist()}"
            )
        exact_configs.append(
            {
                "rank": rank,
                "rank_idx": idx,
                "config_id": f"port_r{rank:02d}",
                "col_idx": col_idx,
                "lambda": float(cfg["lambda"]),
                "mu": float(cfg["mu"]),
                "nu": float(cfg["nu"]),
                "exact_lambda": float(exact_vec[0]),
                "exact_mu": float(exact_vec[1]),
                "exact_nu": float(exact_vec[2]),
            }
        )

    # Xác minh cấu hình đầu tiên là W0 = (1, 0, 0).
    c0 = exact_configs[0]
    if not (
        math.isclose(c0["exact_lambda"], 1.0, abs_tol=1e-12)
        and math.isclose(c0["exact_mu"], 0.0, abs_tol=1e-12)
        and math.isclose(c0["exact_nu"], 0.0, abs_tol=1e-12)
    ):
        raise ValueError(f"Cấu hình đầu danh mục không phải W0=(1,0,0): {c0}")

    return exact_configs, locked


def load_w2_params(w2_locked_path):
    """Đọc tham số W2 từ w2_kappa/locked.json nếu có; nếu không dùng bộ chuẩn (1.169, 0.165, 1.141)."""
    if w2_locked_path and os.path.isfile(w2_locked_path):
        with open(w2_locked_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        p = data.get("w2_parameters", {})
        if all(k in p for k in ("lambda", "mu", "nu")):
            return (float(p["lambda"]), float(p["mu"]), float(p["nu"])), w2_locked_path
    return W2_DEFAULT_PARAMS, "default"


def load_abp_instances(instances_glob, bks_csv):
    """Liệt kê toàn bộ 73 instance CVRPLIB A/B/P kèm siêu dữ liệu từ bks.csv."""
    bks = rb.read_bks(bks_csv)
    paths = sorted(glob.glob(instances_glob))
    if not paths:
        raise FileNotFoundError(f"Không tìm thấy tệp .vrp nào khớp: {instances_glob}")
    items = []
    for path in paths:
        name, set_name, customers, k, bks_val = rb.instance_info(path, bks)
        if set_name not in SET_ORDER:
            continue
        if bks_val is None or customers is None or k is None:
            raise ValueError(f"Thiếu thông tin BKS/customers/k cho {set_name}/{name}")
        items.append(
            {
                "instance": name,
                "set": set_name,
                "customers": int(customers),
                "k": int(k),
                "bks": float(bks_val),
                "vrp_path": path,
            }
        )
    items.sort(key=lambda r: (SET_ORDER.index(r["set"]), r["instance"]))
    return items


def read_csv_rows(path):
    """Đọc toàn bộ dòng CSV; trả về rỗng nếu tệp chưa tồn tại."""
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def append_csv_row(path, fieldnames, row, lock=None):
    """Ghi nối và flush ngay một dòng vào tệp CSV với kết thúc dòng LF."""
    def _write():
        need_header = (not os.path.isfile(path)) or (os.path.getsize(path) == 0)
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="\n") as f:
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


def is_raw_row_ok(row):
    """Kiểm tra dòng chạy thô có status=ok và số liệu dương hữu hạn."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        return math.isfinite(dist) and dist > 0.0 and routes > 0
    except (KeyError, TypeError, ValueError):
        return False


def run_abp_solves(
    instances,
    portfolio_configs,
    w2_params,
    runs_csv,
    exe,
    jobs,
    timeout,
    expected_mask,
    verify_state,
    solver_fn=ev.run_solver,
):
    """Chạy toàn bộ 10 cấu hình danh mục + W2 trên 73 instance A/B/P (hỗ trợ resume)."""
    existing = {}
    for row in read_csv_rows(runs_csv):
        existing[(row["instance"], row["config_id"])] = row

    all_configs = []
    for cfg in portfolio_configs:
        all_configs.append(
            {
                "config_id": cfg["config_id"],
                "rank": cfg["rank"],
                "col_idx": cfg["col_idx"],
                "lambda": cfg["exact_lambda"],
                "mu": cfg["exact_mu"],
                "nu": cfg["exact_nu"],
            }
        )
    all_configs.append(
        {
            "config_id": "w2",
            "rank": "",
            "col_idx": "",
            "lambda": float(w2_params[0]),
            "mu": float(w2_params[1]),
            "nu": float(w2_params[2]),
        }
    )

    pending = []
    skipped = 0
    for inst in instances:
        for cfg in all_configs:
            key = (inst["instance"], cfg["config_id"])
            if is_raw_row_ok(existing.get(key)):
                skipped += 1
            else:
                pending.append((inst, cfg))

    print(
        f"[abp] tổng={len(instances) * len(all_configs)}, bỏ qua (đã ok)={skipped}, "
        f"cần chạy={len(pending)}, jobs={jobs}",
        flush=True,
    )

    if pending:
        csv_lock = threading.Lock()
        failures = []
        ok_count = 0
        t0 = time.monotonic()

        def _do_one(inst, cfg):
            args = [
                "--method",
                "cw",
                "--lambda",
                format_param_cli(cfg["lambda"]),
                "--mu",
                format_param_cli(cfg["mu"]),
                "--nu",
                format_param_cli(cfg["nu"]),
            ]
            res = solver_fn(
                exe,
                inst["vrp_path"],
                args,
                timeout=timeout,
                expected_mask=expected_mask,
                verify_state=verify_state,
            )
            status = res.get("status", "error")
            row = {
                "set": inst["set"],
                "instance": inst["instance"],
                "config_id": cfg["config_id"],
                "rank": str(cfg["rank"]),
                "col_idx": str(cfg["col_idx"]),
                "lambda": format_param_cli(cfg["lambda"]),
                "mu": format_param_cli(cfg["mu"]),
                "nu": format_param_cli(cfg["nu"]),
                "total_distance": "" if res.get("total_distance") is None else ev._format_number(res["total_distance"]),
                "num_routes": "" if res.get("num_routes") is None else str(int(res["num_routes"])),
                "construct_ms": "" if res.get("construct_ms") is None else ev._format_ms(res["construct_ms"]),
                "status": status,
            }
            append_csv_row(runs_csv, RAW_RUN_COLUMNS, row, lock=csv_lock)
            with csv_lock:
                existing[(inst["instance"], cfg["config_id"])] = row
            return inst["instance"], cfg["config_id"], status, res.get("message", "")

        with ThreadPoolExecutor(max_workers=jobs) as pool:
            futs = [pool.submit(_do_one, inst, cfg) for inst, cfg in pending]
            done_n = 0
            for fut in as_completed(futs):
                inst_name, cid, st, msg = fut.result()
                done_n += 1
                if st == "ok":
                    ok_count += 1
                else:
                    failures.append((inst_name, cid, st, msg))
                if done_n % 200 == 0 or done_n == len(pending):
                    dt = max(time.monotonic() - t0, 1e-6)
                    print(
                        f"[abp] tiến độ {done_n}/{len(pending)} (ok={ok_count}, lỗi={len(failures)}, "
                        f"{done_n / dt:.1f} solves/s)",
                        flush=True,
                    )

        if failures:
            sample = "; ".join(f"{a}/{b}: {c} {d}" for a, b, c, d in failures[:5])
            raise RuntimeError(f"Có {len(failures)} lượt giải A/B/P thất bại. Ví dụ: {sample}")

    return existing, {"executed": len(pending), "skipped": skipped, "total": len(instances) * len(all_configs)}


def load_reference_abp_method(csv_path, config_name, expected_instances):
    """Đọc kết quả tham chiếu (baseline-nn-cw.csv hoặc w1-grid.csv) cho một config."""
    if not os.path.isfile(csv_path):
        raise FileNotFoundError(f"Không tìm thấy tệp tham chiếu: {csv_path}")
    eff = rb.effective_rows(rb.read_rows(csv_path))
    out = {}
    missing = []
    for inst in expected_instances:
        row = eff.get((inst["set"], inst["instance"], config_name))
        if not row or row.get("status") != "ok":
            missing.append(inst["instance"])
            continue
        out[inst["instance"]] = {
            "total_distance": float(row["total_distance"]),
            "num_routes": int(row["num_routes"]),
            "gap_pct": float(row["gap_pct"]),
            "bks": float(row["bks"]),
            "status": row["status"],
        }
    if missing:
        raise ValueError(f"Thiếu {len(missing)} instance cho {config_name} trong {csv_path}: {missing[:5]}")
    return out


def verify_w0_matches_baseline(method_results_w0, baseline_w0, instances):
    """Kiểm chứng W0 vừa chạy khớp tuyệt đối 73/73 với baseline-nn-cw.csv."""
    mismatches = []
    for inst in instances:
        name = inst["instance"]
        got = method_results_w0[name]
        ref = baseline_w0[name]
        got_d = int(round(float(got["total_distance"])))
        ref_d = int(round(float(ref["total_distance"])))
        got_r = int(got["num_routes"])
        ref_r = int(ref["num_routes"])
        got_gap4 = round(float(got["gap_pct"]), 4)
        ref_gap4 = round(float(ref["gap_pct"]), 4)
        if got_d != ref_d or got_r != ref_r or abs(got_gap4 - ref_gap4) > 1e-9:
            mismatches.append(
                {
                    "instance": name,
                    "got": {"distance": got_d, "routes": got_r, "gap_pct": got_gap4},
                    "baseline": {"distance": ref_d, "routes": ref_r, "gap_pct": ref_gap4},
                }
            )
    return {
        "checked": len(instances),
        "exact_matches": len(instances) - len(mismatches),
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
    }


def build_abp_method_table(instances, raw_runs, portfolio_configs, w1_grid_ref):
    """Tổng hợp kết quả từng instance × phương pháp (W0, W2, portfolio_k3, portfolio_k10, W1-grid)."""
    by_method = {m: {} for m in METHOD_ORDER}
    csv_rows = []

    for inst in instances:
        name = inst["instance"]
        bks = inst["bks"]
        k_ref = inst["k"]

        port_cands = []
        for cfg in portfolio_configs:
            r = raw_runs[(name, cfg["config_id"])]
            if not is_raw_row_ok(r):
                raise RuntimeError(f"Thiếu hoặc lỗi dòng {name}/{cfg['config_id']}")
            port_cands.append(
                {
                    "rank": cfg["rank"],
                    "rank_idx": cfg["rank_idx"],
                    "col_idx": cfg["col_idx"],
                    "total_distance": float(r["total_distance"]),
                    "num_routes": int(r["num_routes"]),
                }
            )

        w0_cand = port_cands[0]
        w2_raw = raw_runs[(name, "w2")]
        if not is_raw_row_ok(w2_raw):
            raise RuntimeError(f"Thiếu hoặc lỗi dòng {name}/w2")
        p3_best = select_best_of_k(port_cands[:3])
        p10_best = select_best_of_k(port_cands)
        w1_rec = w1_grid_ref[name]

        entries = {
            "W0": {
                "total_distance": w0_cand["total_distance"],
                "num_routes": w0_cand["num_routes"],
                "selected_rank": 1,
                "selected_col_idx": w0_cand["col_idx"],
                "status": "ok",
            },
            "W2": {
                "total_distance": float(w2_raw["total_distance"]),
                "num_routes": int(w2_raw["num_routes"]),
                "selected_rank": "",
                "selected_col_idx": "",
                "status": "ok",
            },
            "portfolio_k3": {
                "total_distance": p3_best["total_distance"],
                "num_routes": p3_best["num_routes"],
                "selected_rank": p3_best["rank"],
                "selected_col_idx": p3_best["col_idx"],
                "status": "ok",
            },
            "portfolio_k10": {
                "total_distance": p10_best["total_distance"],
                "num_routes": p10_best["num_routes"],
                "selected_rank": p10_best["rank"],
                "selected_col_idx": p10_best["col_idx"],
                "status": "ok",
            },
            "W1-grid": {
                "total_distance": float(w1_rec["total_distance"]),
                "num_routes": int(w1_rec["num_routes"]),
                "selected_rank": "",
                "selected_col_idx": "",
                "status": "ok",
            },
        }

        for method in METHOD_ORDER:
            e = entries[method]
            gap_pct = compute_gap_pct(e["total_distance"], bks)
            rec = {
                "instance": name,
                "set": inst["set"],
                "customers": inst["customers"],
                "k": k_ref,
                "bks": bks,
                "method": method,
                "total_distance": e["total_distance"],
                "num_routes": e["num_routes"],
                "gap_pct": gap_pct,
                "vehicles_minus_k": e["num_routes"] - k_ref,
                "selected_rank": e["selected_rank"],
                "selected_col_idx": e["selected_col_idx"],
                "status": e["status"],
            }
            by_method[method][name] = rec
            csv_rows.append(
                {
                    "instance": name,
                    "set": inst["set"],
                    "customers": str(inst["customers"]),
                    "k": str(k_ref),
                    "bks": ev._format_number(bks),
                    "method": method,
                    "total_distance": ev._format_number(e["total_distance"]),
                    "num_routes": str(e["num_routes"]),
                    "gap_pct": f"{gap_pct:.4f}",
                    "vehicles_minus_k": str(e["num_routes"] - k_ref),
                    "selected_rank": str(e["selected_rank"]),
                    "selected_col_idx": str(e["selected_col_idx"]),
                    "status": e["status"],
                }
            )

    return by_method, csv_rows


def summarize_abp_metrics(instances, by_method):
    """Tính bảng tổng hợp theo từng set (A, B, P) và tổng (73), cùng so sánh cặp W/T/L và trung vị Δ."""
    scopes = [(s, [inst for inst in instances if inst["set"] == s]) for s in SET_ORDER]
    scopes.append(("total", list(instances)))

    summary_rows = []
    for scope_name, scope_insts in scopes:
        names = [r["instance"] for r in scope_insts]
        for method in METHOD_ORDER:
            recs = [by_method[method][n] for n in names]
            gaps = np.array([r["gap_pct"] for r in recs], dtype=np.float64)
            routes = np.array([r["num_routes"] for r in recs], dtype=np.float64)
            vmk = np.array([r["vehicles_minus_k"] for r in recs], dtype=np.float64)
            summary_rows.append(
                {
                    "scope": scope_name,
                    "method": method,
                    "n": len(recs),
                    "ok": sum(1 for r in recs if r["status"] == "ok"),
                    "mean_gap_pct": float(np.mean(gaps)),
                    "median_gap_pct": float(np.median(gaps)),
                    "mean_routes": float(np.mean(routes)),
                    "mean_vehicles_minus_k": float(np.mean(vmk)),
                }
            )

    paired_specs = (
        ("portfolio_k10", "W2"),
        ("portfolio_k10", "W0"),
        ("portfolio_k3", "W2"),
        ("portfolio_k3", "W0"),
        ("W2", "W0"),
    )
    paired_rows = []
    for method_a, method_b in paired_specs:
        for scope_name, scope_insts in scopes:
            names = [r["instance"] for r in scope_insts]
            deltas = []
            wins = ties = losses = 0
            for n in names:
                da = float(by_method[method_a][n]["total_distance"])
                db = float(by_method[method_b][n]["total_distance"])
                deltas.append(compute_delta_pct(da, db))
                if da < db:
                    wins += 1
                elif da == db:
                    ties += 1
                else:
                    losses += 1
            arr = np.asarray(deltas, dtype=np.float64)
            paired_rows.append(
                {
                    "method_a": method_a,
                    "method_b": method_b,
                    "scope": scope_name,
                    "n": len(names),
                    "wins": wins,
                    "ties": ties,
                    "losses": losses,
                    "wtl": f"{wins}/{ties}/{losses}",
                    "median_delta_pct": float(np.median(arr)),
                    "mean_delta_pct": float(np.mean(arr)),
                }
            )

    return summary_rows, paired_rows


def compute_test_composition(matrix_npz_path, portfolio_configs):
    """Tính cơ cấu thắng cuộc của 10 cấu hình danh mục trên các hàng test của matrix.npz."""
    with np.load(matrix_npz_path, allow_pickle=False) as data:
        splits = np.asarray(data["splits"], dtype=str)
        test_mask = splits == "test"
        if not np.any(test_mask):
            raise ValueError(f"Không có hàng split='test' trong {matrix_npz_path}")
        cols = [int(cfg["col_idx"]) for cfg in portfolio_configs]
        cost_10 = np.asarray(data["cost"], dtype=np.int64)[test_mask][:, cols]
        routes_10 = np.asarray(data["routes"], dtype=np.int16)[test_mask][:, cols]

    rows_order, winners_order = count_portfolio_composition(
        cost_10, portfolio_configs, routes_matrix=routes_10, tie_break_routes=False
    )
    rows_routes, winners_routes = count_portfolio_composition(
        cost_10, portfolio_configs, routes_matrix=routes_10, tie_break_routes=True
    )
    tie_break_diffs = sum(1 for a, b in zip(winners_order, winners_routes) if a != b)
    return {
        "n_test": int(cost_10.shape[0]),
        "rows": rows_order,
        "tie_break_diffs_vs_routes": int(tie_break_diffs),
    }


def write_results_csv(path, rows):
    """Ghi tệp CSV kết quả A/B/P với kết thúc dòng LF."""
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=OUTPUT_CSV_COLUMNS, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def render_markdown_report(summary_data, figures_meta=None):
    """Tạo báo cáo Markdown tiếng Việt cho A/B/P, cơ cấu danh mục trên test và liên kết hình minh họa."""
    by_scope_method = {(r["scope"], r["method"]): r for r in summary_data["abp_summary"]}
    paired_map = {(r["method_a"], r["method_b"], r["scope"]): r for r in summary_data["abp_paired"]}

    tot_w0 = by_scope_method[("total", "W0")]
    tot_w2 = by_scope_method[("total", "W2")]
    tot_k3 = by_scope_method[("total", "portfolio_k3")]
    tot_k10 = by_scope_method[("total", "portfolio_k10")]
    tot_w1 = by_scope_method[("total", "W1-grid")]

    p10_w2 = paired_map[("portfolio_k10", "W2", "total")]
    p10_w0 = paired_map[("portfolio_k10", "W0", "total")]

    lines = [
        "# Danh mục tham số đã khóa trên CVRPLIB A, B, P (mô tả) và hình minh họa PA1",
        "",
        "> **Phạm vi và diễn giải:** Kết quả trên 73 instance CVRPLIB (set A, B, P) là **ngoài miền, chỉ mô tả; danh mục chọn trên train sinh, không chỉnh trên A/B/P; không phải tiêu chí chính của giao thức**. BKS của CVRPLIB A, B, P là nghiệm tối ưu khi cố định đúng `k` xe; đề tài không giới hạn số xe nên trường hợp dùng ít xe hơn (`m < k`) có thể cho `D < BKS` (gap âm) mà vẫn hợp lệ.",
        "",
        "## Tóm tắt",
        "",
        (
            f"Trên toàn bộ 73 instance CVRPLIB A, B, P (đều hợp lệ `73/73` và khớp `W0` với `baseline-nn-cw.csv` "
            f"`{summary_data['w0_verification']['exact_matches']}/73`), danh mục tham số đã khóa trên tập `train` sinh "
            f"giảm gap trung bình so với BKS từ `{tot_w0['mean_gap_pct']:.2f}%` (`W0`, trung vị `{tot_w0['median_gap_pct']:.2f}%`) "
            f"và `{tot_w2['mean_gap_pct']:.2f}%` (`W2`, trung vị `{tot_w2['median_gap_pct']:.2f}%`) xuống còn "
            f"`{tot_k3['mean_gap_pct']:.2f}%` (`portfolio k = 3`, trung vị `{tot_k3['median_gap_pct']:.2f}%`) và "
            f"`{tot_k10['mean_gap_pct']:.2f}%` (`portfolio k = 10`, trung vị `{tot_k10['median_gap_pct']:.2f}%`), "
            f"so với cận trên oracle `W1-grid` là `{tot_w1['mean_gap_pct']:.2f}%` (trung vị `{tot_w1['median_gap_pct']:.2f}%`). "
            f"Theo từng instance trên tổng 73 bài, `portfolio k = 10` đạt W/T/L `{p10_w2['wtl']}` so với `W2` "
            f"(trung vị Δ `{p10_w2['median_delta_pct']:+.2f}%`) và `{p10_w0['wtl']}` so với `W0` "
            f"(trung vị Δ `{p10_w0['median_delta_pct']:+.2f}%`, không thua bài nào vì `W0` là cấu hình đầu danh mục)."
        ),
        "",
        "## Bảng kết quả trên CVRPLIB A, B, P (ngoài miền, chỉ mô tả)",
        "",
        "| tập | phương pháp | n | ok | gap TB (%) | gap trung vị (%) | số tuyến TB | m − k TB |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]

    for scope_name, label in (("A", "A"), ("B", "B"), ("P", "P"), ("total", "**tổng**")):
        is_total = scope_name == "total"
        for method in METHOD_ORDER:
            r = by_scope_method[(scope_name, method)]
            mlabel = METHOD_LABELS[method]
            if is_total:
                lines.append(
                    f"| {label} | **{mlabel}** | **{r['n']}** | **{r['ok']}** | "
                    f"**{r['mean_gap_pct']:.2f}** | **{r['median_gap_pct']:.2f}** | "
                    f"**{r['mean_routes']:.2f}** | **{r['mean_vehicles_minus_k']:+.2f}** |"
                )
            else:
                lines.append(
                    f"| {label} | {mlabel} | {r['n']} | {r['ok']} | "
                    f"{r['mean_gap_pct']:.2f} | {r['median_gap_pct']:.2f} | "
                    f"{r['mean_routes']:.2f} | {r['mean_vehicles_minus_k']:+.2f} |"
                )

    lines.extend(
        [
            "",
            "Ghi chú: số liệu `W1-grid (oracle)` sao chép nguyên trạng từ [`w1-grid.csv`](w1-grid.csv) (`config=cw-grid`). Quy tắc chọn `best-of-k` cho danh mục: quãng đường nhỏ nhất, hòa chọn ít tuyến hơn, rồi cấu hình đứng trước trong danh mục. Mọi bộ tham số danh mục được đọc theo đúng tọa độ `float64` của `matrix.npz` để tránh sai khác 1-ULP.",
            "",
            "### So sánh theo cặp trên A, B, P",
            "",
            "`Δ (%) = (D_A − D_B) / D_B × 100%` (âm là A ngắn hơn B); `W / T / L` đếm thắng / hòa / thua theo tổng quãng đường.",
            "",
            "| cặp (A vs B) | tập | n | W / T / L | trung vị Δ (%) | trung bình Δ (%) |",
            "|---|---|---:|:---:|---:|---:|",
        ]
    )

    for ma, mb in (("portfolio_k10", "W2"), ("portfolio_k10", "W0"), ("portfolio_k3", "W2"), ("portfolio_k3", "W0")):
        for scope_name, label in (("A", "A"), ("B", "B"), ("P", "P"), ("total", "**tổng**")):
            p = paired_map[(ma, mb, scope_name)]
            pair_lbl = f"{METHOD_LABELS[ma]} vs {METHOD_LABELS[mb]}"
            if scope_name == "total":
                lines.append(
                    f"| **{pair_lbl}** | {label} | **{p['n']}** | **{p['wtl']}** | "
                    f"**{p['median_delta_pct']:+.2f}** | **{p['mean_delta_pct']:+.2f}** |"
                )
            else:
                lines.append(
                    f"| {pair_lbl} | {label} | {p['n']} | {p['wtl']} | "
                    f"{p['median_delta_pct']:+.2f} | {p['mean_delta_pct']:+.2f} |"
                )

    comp = summary_data["test_composition"]
    lines.extend(
        [
            "",
            f"## Cơ cấu đóng góp của danh mục k = 10 trên tập `test` (n = {comp['n_test']}, mô tả)",
            "",
            "Đếm số instance trong `matrix.npz` (các hàng `split = test`, chỉ mô tả; 10 cấu hình đã khóa từ `train`) mà từng cấu hình `(λ, μ, ν)` đạt `best-of-10` (hòa chọn cấu hình đứng trước trong thứ tự danh mục).",
            "",
            "| thứ tự (rank) | col_idx | λ | μ | ν | số instance tốt nhất | tỷ lệ (%) |",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )

    for row in comp["rows"]:
        lines.append(
            f"| {row['rank']} | {row['col_idx']} | {row['lambda']:.1f} | {row['mu']:.1f} | {row['nu']:.1f} | "
            f"{row['win_count']} | {row['win_pct']:.1f}% |"
        )

    lines.append("")
    if comp["tie_break_diffs_vs_routes"] == 0:
        lines.append(
            "Kiểm tra độ nhạy phá hòa: dùng `(quãng đường, thứ tự)` và `(quãng đường, số tuyến, thứ tự)` cho kết quả trùng nhau trên cả `200/200` instance `test`."
        )
    else:
        lines.append(
            f"Kiểm tra độ nhạy phá hòa: có `{comp['tie_break_diffs_vs_routes']}` instance `test` đổi cấu hình thắng khi thêm bước phá hòa theo số tuyến trước thứ tự."
        )

    lines.extend(
        [
            "",
            "## Hình minh họa",
            "",
            "- **Độ chính xác cạnh so với chi phí ghép (chẩn đoán trên `val`, n = 100):** "
            "[`figures/pa1-precision.png`](figures/pa1-precision.png) ([SVG](figures/pa1-precision.svg)). "
            "Minh họa đường nhiễu `freq + noise` theo `σ ∈ {0; 0,1; 0,2; 0,3}` cùng các mốc `best_edges`, `W0`, `w4_best`, `s0_unif`, `neg_dist`, `p_only` và đường tham chiếu `D / D_W0 = 1,0`.",
        ]
    )

    if figures_meta and figures_meta.get("instance_figure"):
        im = figures_meta["instance_figure"]
        p10_cfg = im["portfolio_k10_config"]
        lines.append(
            f"- **Minh họa tuyến trên một instance `test` (`{im['instance']}`, `n = {im['customers']}`, "
            f"`depot_mode = {im['depot_mode']}`, `customer_mode = {im['customer_mode']}`):** "
            "[`figures/pa1-instance.png`](figures/pa1-instance.png) ([SVG](figures/pa1-instance.svg)). "
            f"Chọn tự động theo hiệu lớn nhất `D_W4 − D_port10 = {im['delta_w4_minus_port10']:.0f}` trong nhóm "
            f"`n ≤ 60` và (`depot_mode = E` hoặc `customer_mode = C`): "
            f"`W0` (`D = {im['methods']['W0']['total_distance']:.0f}`, `{im['methods']['W0']['num_routes']}` tuyến), "
            f"`W2` (`D = {im['methods']['W2']['total_distance']:.0f}`, `{im['methods']['W2']['num_routes']}` tuyến), "
            f"`W4` (`D = {im['methods']['W4']['total_distance']:.0f}`, `{im['methods']['W4']['num_routes']}` tuyến), "
            f"`portfolio k = 10` (`D = {im['methods']['portfolio_k10']['total_distance']:.0f}`, "
            f"`{im['methods']['portfolio_k10']['num_routes']}` tuyến; cấu hình thắng rank `{p10_cfg['rank']}`, "
            f"`λ = {p10_cfg['lambda']:.1f}, μ = {p10_cfg['mu']:.1f}, ν = {p10_cfg['nu']:.1f}`)."
        )
    else:
        lines.append(
            "- **Minh họa tuyến trên một instance `test` (2 × 2: `W0`, `W2`, `W4`, `portfolio k = 10`):** "
            "[`figures/pa1-instance.png`](figures/pa1-instance.png) ([SVG](figures/pa1-instance.svg))."
        )

    cpu = summary_data["cpu_policy"]
    wv = summary_data["worker_verification"]
    w0v = summary_data["w0_verification"]
    lines.extend(
        [
            "",
            "## Kiểm chứng và cách tái lập",
            "",
            f"- **Đối chiếu `W0` với `baseline-nn-cw.csv`:** khớp tuyệt đối `{w0v['exact_matches']}/{w0v['checked']}` instance (quãng đường, số tuyến và `gap_pct`).",
            f"- **Số lượt giải A/B/P:** `{summary_data['solve_stats']['total']}` lượt (`73 × 11`: 10 cấu hình danh mục + `W2`), toàn bộ `ok` và qua bộ kiểm chứng độc lập của CLI.",
            f"- **Tham số `W2`:** `λ = {summary_data['w2_params'][0]}, μ = {summary_data['w2_params'][1]}, ν = {summary_data['w2_params'][2]}`.",
            f"- **Dữ liệu chi tiết (365 dòng = 73 instance × 5 phương pháp):** [`pa1-abp-portfolio.csv`](pa1-abp-portfolio.csv).",
            f"- **Commit nền:** `{summary_data['git_commit'][:7]}` (`{summary_data['git_commit']}`).",
            f"- **Ngày chạy:** `{summary_data['timestamp_utc'][:10]}` (UTC: `{summary_data['timestamp_utc']}`).",
            (
                f"- **Môi trường & CPU:** bản build Release (`build/Release/bin/Release/routecraft.exe`), "
                f"ghim CPU mask `{cpu['affinity_mask']}` và ưu tiên `{cpu['priority_class']}` "
                f"(xác minh tiến trình chính và `{wv['verified_workers']}` lượt worker)."
            ),
            "",
            "Build Release:",
            "",
            "```",
            "cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON",
            "cmake --build build/Release",
            "```",
            "",
            "Chạy đánh giá A/B/P và vẽ hình minh họa:",
            "",
            "```",
            "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --jobs 3 --affinity 0x15",
            "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/figures.py --affinity 0x15",
            "C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --write-md-only --affinity 0x15",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--instances", default=DEFAULT_INSTANCES_GLOB)
    ap.add_argument("--bks", default=DEFAULT_BKS_CSV)
    ap.add_argument("--baseline-csv", default=DEFAULT_BASELINE_CSV)
    ap.add_argument("--w1-grid-csv", default=DEFAULT_W1_GRID_CSV)
    ap.add_argument("--portfolio-locked", default=DEFAULT_PORTFOLIO_LOCKED)
    ap.add_argument("--matrix", default=DEFAULT_MATRIX_NPZ)
    ap.add_argument("--w2-locked", default=DEFAULT_W2_LOCKED)
    ap.add_argument("--exe", default=DEFAULT_EXE)
    ap.add_argument("--work-dir", default=DEFAULT_WORK_DIR)
    ap.add_argument("--out-csv", default=DEFAULT_RESULTS_CSV)
    ap.add_argument("--out-md", default=DEFAULT_RESULTS_MD)
    ap.add_argument("--figures-meta", default=DEFAULT_FIGURES_META)
    ap.add_argument("--jobs", type=int, default=DEFAULT_JOBS)
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    ap.add_argument("--affinity", default=hex(DEFAULT_AFFINITY))
    ap.add_argument("--write-md-only", action="store_true")
    args = ap.parse_args(argv)

    for s in (sys.stdout, sys.stderr):
        s.reconfigure(errors="replace")

    mask = int(str(args.affinity), 0)
    cpu_policy = ev.pin_and_verify_current_process(mask=mask)

    summary_json_path = os.path.join(args.work_dir, "summary.json")
    figures_meta = None
    if args.figures_meta and os.path.isfile(args.figures_meta):
        with open(args.figures_meta, "r", encoding="utf-8") as f:
            figures_meta = json.load(f)

    if args.write_md_only:
        if not os.path.isfile(summary_json_path):
            raise FileNotFoundError(f"Chưa có {summary_json_path} để xuất Markdown.")
        with open(summary_json_path, "r", encoding="utf-8") as f:
            summary_data = json.load(f)
        md_text = render_markdown_report(summary_data, figures_meta=figures_meta)
        os.makedirs(os.path.dirname(os.path.abspath(args.out_md)), exist_ok=True)
        with open(args.out_md, "w", encoding="utf-8", newline="\n") as f:
            f.write(md_text)
        print(f"Đã cập nhật {args.out_md}", flush=True)
        return 0

    exe = args.exe
    if os.name == "nt" and not exe.lower().endswith(".exe"):
        exe += ".exe"
    exe = os.path.abspath(exe)
    if not os.path.isfile(exe):
        raise FileNotFoundError(f"Không tìm thấy bộ giải Release: {exe}")

    jobs = max(1, min(int(args.jobs), MAX_JOBS))
    instances = load_abp_instances(args.instances, args.bks)
    if len(instances) != 73:
        raise ValueError(f"Mong đợi 73 instance A/B/P, nhưng đọc được {len(instances)}.")

    portfolio_configs, _ = load_locked_portfolio_exact(args.portfolio_locked, args.matrix)
    w2_params, w2_source = load_w2_params(args.w2_locked)

    runs_csv = os.path.join(args.work_dir, "runs.csv")
    verify_state = {
        "lock": threading.Lock(),
        "verified_workers": 0,
        "sample_pid": None,
        "sample_mask": None,
        "sample_priority": None,
    }
    raw_runs, solve_stats = run_abp_solves(
        instances=instances,
        portfolio_configs=portfolio_configs,
        w2_params=w2_params,
        runs_csv=runs_csv,
        exe=exe,
        jobs=jobs,
        timeout=args.timeout,
        expected_mask=mask,
        verify_state=verify_state,
    )

    baseline_w0 = load_reference_abp_method(args.baseline_csv, "cw-w0", instances)
    w1_grid_ref = load_reference_abp_method(args.w1_grid_csv, "cw-grid", instances)

    by_method, csv_rows = build_abp_method_table(instances, raw_runs, portfolio_configs, w1_grid_ref)
    w0_ver = verify_w0_matches_baseline(by_method["W0"], baseline_w0, instances)
    if w0_ver["mismatch_count"] > 0:
        raise RuntimeError(
            f"W0 lệch baseline-nn-cw.csv trên {w0_ver['mismatch_count']} instance: {w0_ver['mismatches'][:3]}"
        )

    abp_summary, abp_paired = summarize_abp_metrics(instances, by_method)
    test_composition = compute_test_composition(args.matrix, portfolio_configs)

    write_results_csv(args.out_csv, csv_rows)

    summary_data = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "git_commit": get_git_commit_sha(),
        "w2_params": list(w2_params),
        "w2_source": w2_source,
        "portfolio_k10": [
            {
                "rank": c["rank"],
                "col_idx": c["col_idx"],
                "lambda": c["lambda"],
                "mu": c["mu"],
                "nu": c["nu"],
                "exact_lambda": c["exact_lambda"],
                "exact_mu": c["exact_mu"],
                "exact_nu": c["exact_nu"],
            }
            for c in portfolio_configs
        ],
        "solve_stats": solve_stats,
        "w0_verification": w0_ver,
        "abp_summary": abp_summary,
        "abp_paired": abp_paired,
        "test_composition": test_composition,
        "cpu_policy": cpu_policy,
        "worker_verification": {
            "verified_workers": verify_state["verified_workers"],
            "sample_pid": verify_state["sample_pid"],
            "sample_mask": verify_state["sample_mask"],
            "sample_priority": verify_state["sample_priority"],
        },
    }
    os.makedirs(args.work_dir, exist_ok=True)
    with open(summary_json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary_data, f, indent=2, ensure_ascii=False)
        f.write("\n")

    md_text = render_markdown_report(summary_data, figures_meta=figures_meta)
    os.makedirs(os.path.dirname(os.path.abspath(args.out_md)), exist_ok=True)
    with open(args.out_md, "w", encoding="utf-8", newline="\n") as f:
        f.write(md_text)

    print(
        f"Hoàn tất A/B/P: 73/73 ok, W0 khớp baseline {w0_ver['exact_matches']}/73, "
        f"workers verified={verify_state['verified_workers']}.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
