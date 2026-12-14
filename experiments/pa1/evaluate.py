#!/usr/bin/env python3
"""Đánh giá các biến thể Clarke–Wright (W0, W1-grid, W2, W4) trên tập val/test sinh."""

import argparse
import csv
import datetime
import json
import math
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
from scipy.stats import wilcoxon

CSV_COLUMNS = [
    "split",
    "instance",
    "method",
    "total_distance",
    "num_routes",
    "construct_ms",
    "status",
]

METHOD_ORDER = ("W0", "W1-grid", "W2", "W4")
BASE_METHODS = ("W0", "W1-grid", "W2")
ORACLE_METHODS = frozenset({"W1-grid"})
W2_PARAMS = (1.169, 0.165, 1.141)

PAIRED_COMPARISONS = (
    ("W2", "W0"),
    ("W4", "W2"),
    ("W4", "W0"),
    ("W4", "W1-grid"),
)

DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_SPLITS = ("val", "test")
DEFAULT_AFFINITY = 0x540
MAX_JOBS = 3
DEFAULT_TIMEOUT = 120.0
BOOTSTRAP_RESAMPLES = 2000
BOOTSTRAP_SEED = 0
GATE1_THRESHOLD_PCT = 0.3
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


def build_method_args(method, split, instance_name, w4_scores_dir=None):
    """Tạo danh sách tham số CLI của solver cho một phương pháp và instance."""
    if method == "W0":
        return ["--method", "cw"]
    if method == "W1-grid":
        return ["--method", "cw-grid"]
    if method == "W2":
        lam, mu, nu = W2_PARAMS
        return [
            "--method",
            "cw",
            "--lambda",
            f"{lam:.3f}",
            "--mu",
            f"{mu:.3f}",
            "--nu",
            f"{nu:.3f}",
        ]
    if method == "W4":
        if not w4_scores_dir:
            raise ValueError("Cần cung cấp --w4-scores khi chạy phương pháp W4.")
        score_path = os.path.join(w4_scores_dir, split, f"{instance_name}.csv")
        return ["--method", "cw-scores", "--scores", score_path]
    raise ValueError(f"Phương pháp không được hỗ trợ: {method}")


def list_split_instances(instances_dir, split):
    """Liệt kê (instance_name, vrp_path) theo thứ tự tên tăng dần trong <instances_dir>/<split>."""
    split_dir = os.path.join(instances_dir, split)
    if not os.path.isdir(split_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục split: {split_dir}")
    names = sorted(
        fname for fname in os.listdir(split_dir) if fname.lower().endswith(".vrp")
    )
    if not names:
        raise ValueError(f"Không có tệp .vrp nào trong {split_dir}")
    return [
        (os.path.splitext(fname)[0], os.path.join(split_dir, fname))
        for fname in names
    ]


def read_runs_csv(csv_path):
    """Đọc toàn bộ dòng hiện có của runs.csv; trả về danh sách rỗng nếu chưa tồn tại."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_runs(rows):
    """Lấy dòng cuối cùng có hiệu lực cho mỗi khóa (split, instance, method)."""
    eff = {}
    for row in rows:
        key = (row["split"], row["instance"], row["method"])
        eff[key] = row
    return eff


def is_run_ok(row):
    """Kiểm tra dòng chạy có trạng thái ok và các trường số hợp lệ hay không."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        if not (math.isfinite(dist) and dist > 0 and routes > 0):
            return False
        cms = row.get("construct_ms", "")
        if cms != "" and cms is not None:
            cms_val = float(cms)
            if not math.isfinite(cms_val) or cms_val < 0:
                return False
        return True
    except (KeyError, TypeError, ValueError):
        return False


def read_reference_csv(ref_path):
    """Đọc tệp tổng hợp tham chiếu PyVRP (chấp nhận thiếu tệp hoặc chưa đủ dòng)."""
    meta = {
        "path": ref_path,
        "exists": False,
        "total_rows": 0,
        "ok_rows": 0,
    }
    if not ref_path or not os.path.isfile(ref_path):
        return {}, meta

    meta["exists"] = True
    latest = {}
    with open(ref_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            meta["total_rows"] += 1
            inst = (row.get("instance") or "").strip()
            split = (row.get("split") or "").strip()
            if not inst:
                continue
            latest[(split, inst)] = row

    ref_map = {}
    for (split, inst), row in latest.items():
        status = row.get("status")
        if status is not None and status.strip() != "ok":
            continue
        try:
            best_cost = float(row["best_cost"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(best_cost) or best_cost <= 0:
            continue
        num_routes_best = None
        raw_routes = row.get("num_routes_best")
        if raw_routes is not None and str(raw_routes).strip() != "":
            try:
                val = int(float(raw_routes))
                if val > 0:
                    num_routes_best = val
            except ValueError:
                num_routes_best = None
        ref_map[(split, inst)] = {
            "best_cost": best_cost,
            "num_routes_best": num_routes_best,
        }

    meta["ok_rows"] = len(ref_map)
    return ref_map, meta


def _lookup_reference(ref_map, split, instance_name):
    """Tra cứu bản ghi tham chiếu theo (split, instance), dự phòng theo instance."""
    rec = ref_map.get((split, instance_name))
    if rec is not None:
        return rec
    return ref_map.get(("", instance_name))


def compute_gap_pct(distance, reference_cost):
    """Tính gap (%) so với chi phí tham chiếu PyVRP: (D - ref) / ref * 100."""
    d = float(distance)
    ref = float(reference_cost)
    if not (math.isfinite(d) and d > 0):
        raise ValueError(f"Khoảng cách không hợp lệ: {distance}")
    if not (math.isfinite(ref) and ref > 0):
        raise ValueError(f"Chi phí tham chiếu không hợp lệ: {reference_cost}")
    return (d - ref) / ref * 100.0


def compute_delta_pct(distance_a, distance_b):
    """Tính chênh lệch tương đối (%) của A so với B: (D_A - D_B) / D_B * 100."""
    da = float(distance_a)
    db = float(distance_b)
    if not (math.isfinite(da) and da > 0):
        raise ValueError(f"Khoảng cách D_A không hợp lệ: {distance_a}")
    if not (math.isfinite(db) and db > 0):
        raise ValueError(f"Khoảng cách D_B không hợp lệ: {distance_b}")
    return (da - db) / db * 100.0


def bootstrap_median_ci(
    values,
    n_resamples=BOOTSTRAP_RESAMPLES,
    seed=BOOTSTRAP_SEED,
    confidence=0.95,
):
    """Tính khoảng tin cậy bootstrap (mặc định 95%) cho trung vị với seed cố định."""
    arr = np.asarray(values, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("Cần mảng 1 chiều không rỗng để tính bootstrap CI.")
    if n_resamples <= 0:
        raise ValueError(f"n_resamples phải dương: {n_resamples}")
    if not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence phải nằm trong (0, 1): {confidence}")

    rng = np.random.default_rng(seed)
    indices = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    medians = np.median(arr[indices], axis=1)
    alpha = (1.0 - confidence) / 2.0
    low, high = np.percentile(medians, [alpha * 100.0, (1.0 - alpha) * 100.0])
    return float(low), float(high)


def wilcoxon_one_sided_less(deltas):
    """Kiểm định Wilcoxon signed-rank một phía (A ngắn hơn B, tức Δ < 0), bỏ hiệu bằng 0."""
    arr = np.asarray(deltas, dtype=np.float64)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("Cần mảng Δ 1 chiều không rỗng cho kiểm định Wilcoxon.")
    nonzero = arr[arr != 0.0]
    if nonzero.size == 0:
        return {"n_nonzero": 0, "statistic": None, "p_value": 1.0}
    res = wilcoxon(nonzero, zero_method="wilcox", alternative="less")
    return {
        "n_nonzero": int(nonzero.size),
        "statistic": float(res.statistic),
        "p_value": float(res.pvalue),
    }


def holm_adjust(p_values):
    """Hiệu chỉnh Holm-Bonferroni theo bước giảm dần cho danh sách p-value."""
    indexed = []
    for idx, p in enumerate(p_values):
        if p is None:
            continue
        pf = float(p)
        if not math.isfinite(pf) or pf < 0.0 or pf > 1.0:
            raise ValueError(f"p-value không hợp lệ ở vị trí {idx}: {p}")
        indexed.append((idx, pf))

    adjusted = [None] * len(p_values)
    m = len(indexed)
    if m == 0:
        return adjusted

    # Sắp p-value tăng dần (hòa giữ nguyên thứ tự gốc), áp dụng (m - rank) * p và lấy max tích lũy.
    indexed.sort(key=lambda item: (item[1], item[0]))
    running_max = 0.0
    for rank, (orig_idx, pval) in enumerate(indexed):
        scaled = (m - rank) * pval
        if scaled > running_max:
            running_max = scaled
        adjusted[orig_idx] = min(1.0, running_max)
    return adjusted


def compute_paired_comparison(
    method_a,
    method_b,
    dist_a_map,
    dist_b_map,
    n_resamples=BOOTSTRAP_RESAMPLES,
    seed=BOOTSTRAP_SEED,
):
    """Tính toàn bộ chỉ số so sánh theo cặp A vs B trên tập instance chung."""
    common = sorted(set(dist_a_map) & set(dist_b_map))
    if not common:
        return None

    deltas = []
    wins = ties = losses = 0
    for inst in common:
        da = float(dist_a_map[inst])
        db = float(dist_b_map[inst])
        deltas.append(compute_delta_pct(da, db))
        if da < db:
            wins += 1
        elif da == db:
            ties += 1
        else:
            losses += 1

    arr = np.asarray(deltas, dtype=np.float64)
    median_delta = float(np.median(arr))
    mean_delta = float(np.mean(arr))
    ci_low, ci_high = bootstrap_median_ci(arr, n_resamples=n_resamples, seed=seed)
    w_res = wilcoxon_one_sided_less(arr)
    non_ties = wins + losses

    return {
        "label": f"{method_a} vs {method_b}",
        "method_a": method_a,
        "method_b": method_b,
        "n": len(common),
        "median_delta_pct": median_delta,
        "mean_delta_pct": mean_delta,
        "bootstrap_ci95_low_pct": ci_low,
        "bootstrap_ci95_high_pct": ci_high,
        "bootstrap_resamples": n_resamples,
        "bootstrap_seed": seed,
        "wins": wins,
        "ties": ties,
        "losses": losses,
        "win_rate_non_tie": (wins / non_ties) if non_ties > 0 else None,
        "wilcoxon_n_nonzero": w_res["n_nonzero"],
        "wilcoxon_statistic": w_res["statistic"],
        "p_raw": w_res["p_value"],
        "p_holm": None,
    }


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
    if not k32.GetProcessAffinityMask(
        ctypes.c_void_p(handle), ctypes.byref(proc_mask), ctypes.byref(sys_mask)
    ):
        raise RuntimeError(
            f"GetProcessAffinityMask thất bại (error={ctypes.get_last_error()})."
        )
    prio = int(k32.GetPriorityClass(ctypes.c_void_p(handle)))
    if prio == 0:
        raise RuntimeError(
            f"GetPriorityClass thất bại (error={ctypes.get_last_error()})."
        )
    return int(proc_mask.value), prio


def pin_and_verify_current_process(mask=DEFAULT_AFFINITY):
    """Ghim tiến trình hiện tại vào affinity mask và mức ưu tiên BelowNormal rồi kiểm chứng."""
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
            raise RuntimeError(
                f"Kiểm chứng affinity thất bại: mong đợi {hex(mask)}, nhận {hex(actual_mask)}."
            )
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
    """Đảm bảo tiến trình worker chạy đúng affinity mask và mức ưu tiên BelowNormal."""
    if os.name != "nt" or expected_mask is None:
        return None
    import ctypes

    handle = int(proc._handle)
    k32 = ctypes.windll.kernel32
    k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k32.SetProcessAffinityMask.restype = ctypes.c_int

    actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
    if actual_mask != expected_mask:
        if not k32.SetProcessAffinityMask(
            ctypes.c_void_p(handle), ctypes.c_size_t(expected_mask)
        ):
            raise RuntimeError(
                f"Worker PID {proc.pid} có affinity {hex(actual_mask)} != {hex(expected_mask)} "
                "và không đặt lại được."
            )
        actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
    if actual_mask != expected_mask:
        raise RuntimeError(
            f"Worker PID {proc.pid} sai affinity: {hex(actual_mask)} != {hex(expected_mask)}."
        )
    if actual_prio != BELOW_NORMAL_PRIORITY_CLASS:
        raise RuntimeError(
            f"Worker PID {proc.pid} sai độ ưu tiên: {hex(actual_prio)} != BelowNormal."
        )
    return (proc.pid, actual_mask, actual_prio)


def run_solver(
    exe,
    vrp_path,
    method_args,
    timeout=DEFAULT_TIMEOUT,
    expected_mask=None,
    verify_state=None,
):
    """Chạy routecraft một lần và trích xuất total_distance, num_routes, construct_ms."""
    if "--scores" in method_args:
        scores_idx = method_args.index("--scores") + 1
        if scores_idx < len(method_args) and not os.path.isfile(method_args[scores_idx]):
            return {
                "status": "error",
                "message": f"Không tìm thấy tệp điểm W4: {method_args[scores_idx]}",
            }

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
        return {
            "status": "error",
            "message": f"Mã thoát {proc.returncode}: {stderr.strip()[:200]}",
        }

    try:
        data = json.loads(stdout)
        feasible = bool(data.get("feasible"))
        total_distance = float(data["total_distance"])
        num_routes = int(data["num_routes"])
        timings = data.get("timings_ms", {})
        construct_ms = float(timings["construct"]) if "construct" in timings else None
    except (ValueError, KeyError, TypeError) as exc:
        return {"status": "error", "message": f"JSON không hợp lệ: {exc}"}

    if not feasible:
        return {
            "status": "infeasible",
            "total_distance": total_distance,
            "num_routes": num_routes,
            "construct_ms": construct_ms,
            "message": "Nghiệm không khả thi",
        }
    if not math.isfinite(total_distance) or total_distance <= 0:
        return {
            "status": "error",
            "message": f"total_distance không hợp lệ: {total_distance}",
        }

    return {
        "status": "ok",
        "total_distance": total_distance,
        "num_routes": num_routes,
        "construct_ms": construct_ms,
    }


def _format_number(value):
    """Định dạng số gọn cho CSV (số nguyên nếu chẵn, ngược lại số thực)."""
    if value is None or value == "":
        return ""
    fval = float(value)
    if fval.is_integer():
        return str(int(fval))
    return f"{fval:.6f}".rstrip("0").rstrip(".")


def _format_ms(value):
    """Định dạng construct_ms cho CSV."""
    if value is None or value == "":
        return ""
    return f"{float(value):.3f}"


def run_evaluations(
    instances_by_split,
    methods,
    out_dir,
    run_fn,
    w4_scores_dir=None,
    jobs=MAX_JOBS,
    progress_every=50,
    log_fn=None,
):
    """Chạy các cặp (split, instance, method) chưa ok, ghi và flush ngay từng dòng vào runs.csv."""
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, "runs.csv")
    existing = effective_runs(read_runs_csv(csv_path))

    tasks = []
    skipped = 0
    for split, inst_list in instances_by_split.items():
        for inst_name, vrp_path in inst_list:
            for method in methods:
                key = (split, inst_name, method)
                if is_run_ok(existing.get(key)):
                    skipped += 1
                else:
                    method_args = build_method_args(
                        method, split, inst_name, w4_scores_dir=w4_scores_dir
                    )
                    tasks.append((split, inst_name, vrp_path, method, method_args))

    total_planned = len(tasks) + skipped
    if log_fn:
        log_fn(
            f"Kế hoạch chạy: tổng={total_planned}, bỏ qua (đã ok)={skipped}, "
            f"cần chạy={len(tasks)}, jobs={jobs}"
        )

    ok = failed = 0
    if not tasks:
        return existing, {"ok": 0, "failed": 0, "skipped": skipped, "csv_path": csv_path}

    need_header = not os.path.isfile(csv_path) or os.path.getsize(csv_path) == 0
    t0 = time.monotonic()

    with open(csv_path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator="\n")
        if need_header:
            writer.writeheader()
            f.flush()

        executor = ThreadPoolExecutor(max_workers=jobs)
        try:
            fut_map = {
                executor.submit(run_fn, vrp_path, method_args, split, inst_name, method): (
                    split,
                    inst_name,
                    method,
                )
                for split, inst_name, vrp_path, method, method_args in tasks
            }
            done_count = 0
            for fut in as_completed(fut_map):
                split, inst_name, method = fut_map[fut]
                try:
                    res = fut.result()
                except Exception as exc:  # noqa: BLE001
                    res = {"status": "error", "message": str(exc)}

                status = res.get("status", "error")
                row = {
                    "split": split,
                    "instance": inst_name,
                    "method": method,
                    "total_distance": _format_number(res.get("total_distance")),
                    "num_routes": (
                        "" if res.get("num_routes") is None else str(int(res["num_routes"]))
                    ),
                    "construct_ms": _format_ms(res.get("construct_ms")),
                    "status": status,
                }
                writer.writerow(row)
                f.flush()
                existing[(split, inst_name, method)] = row

                done_count += 1
                if status == "ok":
                    ok += 1
                else:
                    failed += 1
                    print(
                        f"Lỗi [{status}]: {split}/{inst_name} [{method}] {res.get('message', '')}",
                        file=sys.stderr,
                    )

                if log_fn and progress_every > 0 and (
                    done_count % progress_every == 0 or done_count == len(tasks)
                ):
                    elapsed = max(time.monotonic() - t0, 1e-6)
                    rate = done_count / elapsed
                    rem = (len(tasks) - done_count) / rate if rate > 0 else 0.0
                    log_fn(
                        f"Tiến độ {done_count}/{len(tasks)} "
                        f"(ok={ok}, lỗi={failed}, {rate:.2f} solves/s, ước tính còn {rem:.1f}s)"
                    )
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

    return existing, {"ok": ok, "failed": failed, "skipped": skipped, "csv_path": csv_path}


def build_summary(
    splits,
    instances_by_split,
    effective_map,
    ref_map,
    ref_meta,
    requested_methods,
    cpu_policy=None,
    verify_state=None,
    run_stats=None,
    bootstrap_resamples=BOOTSTRAP_RESAMPLES,
    bootstrap_seed=BOOTSTRAP_SEED,
):
    """Tổng hợp bảng chỉ số theo từng split, so sánh cặp, Holm p-value và cổng 1 trên val."""
    worker_verification = None
    if verify_state is not None:
        with verify_state["lock"]:
            worker_verification = {
                "verified_worker_solves": verify_state["verified_workers"],
                "sample_worker_pid": verify_state["sample_pid"],
                "sample_worker_mask": verify_state["sample_mask"],
                "sample_worker_priority": verify_state["sample_priority"],
            }

    splits_summary = {}
    for split in splits:
        inst_names = [name for name, _ in instances_by_split[split]]
        n_total = len(inst_names)

        # Thu thập các phương pháp có mặt (được yêu cầu hoặc đã có dòng ok trong runs.csv).
        present_methods = []
        for method in METHOD_ORDER:
            has_ok = any(
                is_run_ok(effective_map.get((split, inst, method)))
                for inst in inst_names
            )
            if method in requested_methods or has_ok:
                present_methods.append(method)

        # Đọc bản đồ khoảng cách, số tuyến, thời gian xây dựng cho mỗi phương pháp.
        dist_by_method = {}
        routes_by_method = {}
        ms_by_method = {}
        for method in present_methods:
            d_map = {}
            r_map = {}
            t_list = []
            for inst in inst_names:
                row = effective_map.get((split, inst, method))
                if not is_run_ok(row):
                    continue
                d_map[inst] = float(row["total_distance"])
                r_map[inst] = int(row["num_routes"])
                cms = row.get("construct_ms", "")
                if cms != "" and cms is not None:
                    t_list.append(float(cms))
            dist_by_method[method] = d_map
            routes_by_method[method] = r_map
            ms_by_method[method] = t_list

        ref_available = sum(
            1 for inst in inst_names if _lookup_reference(ref_map, split, inst) is not None
        )
        w0_dist = dist_by_method.get("W0", {})

        method_rows = []
        for method in present_methods:
            d_map = dist_by_method[method]
            r_map = routes_by_method[method]
            t_list = ms_by_method[method]

            gaps = []
            route_diffs = []
            ratios_w0 = []
            for inst in sorted(d_map):
                ref_rec = _lookup_reference(ref_map, split, inst)
                if ref_rec is not None:
                    gaps.append(compute_gap_pct(d_map[inst], ref_rec["best_cost"]))
                    if ref_rec["num_routes_best"] is not None:
                        route_diffs.append(r_map[inst] - ref_rec["num_routes_best"])
                if inst in w0_dist and w0_dist[inst] > 0:
                    ratios_w0.append(d_map[inst] / w0_dist[inst])

            method_rows.append(
                {
                    "method": method,
                    "is_oracle": method in ORACLE_METHODS,
                    "n": len(d_map),
                    "n_total": n_total,
                    "n_ref": len(gaps),
                    "mean_gap_pct": float(np.mean(gaps)) if gaps else None,
                    "median_gap_pct": float(np.median(gaps)) if gaps else None,
                    "mean_ratio_to_w0": float(np.mean(ratios_w0)) if ratios_w0 else None,
                    "mean_routes": float(np.mean(list(r_map.values()))) if r_map else None,
                    "mean_routes_minus_ref": (
                        float(np.mean(route_diffs)) if route_diffs else None
                    ),
                    "median_construct_ms": float(np.median(t_list)) if t_list else None,
                }
            )

        # So sánh cặp và hiệu chỉnh Holm trong phạm vi split này.
        comparisons = []
        for method_a, method_b in PAIRED_COMPARISONS:
            if method_a not in dist_by_method or method_b not in dist_by_method:
                continue
            comp = compute_paired_comparison(
                method_a,
                method_b,
                dist_by_method[method_a],
                dist_by_method[method_b],
                n_resamples=bootstrap_resamples,
                seed=bootstrap_seed,
            )
            if comp is not None:
                comparisons.append(comp)

        holm_ps = holm_adjust([c["p_raw"] for c in comparisons])
        for comp, p_holm in zip(comparisons, holm_ps):
            comp["p_holm"] = p_holm

        split_entry = {
            "split": split,
            "n_instances": n_total,
            "reference_available": ref_available,
            "reference_complete": ref_available == n_total and n_total > 0,
            "methods": method_rows,
            "paired_comparisons": comparisons,
        }

        # Cổng 1 chỉ áp dụng trên tập kiểm định val.
        if split == "val":
            w4_vs_w2 = next(
                (c for c in comparisons if c["method_a"] == "W4" and c["method_b"] == "W2"),
                None,
            )
            if w4_vs_w2 is not None:
                imp_pct = -w4_vs_w2["median_delta_pct"]
                split_entry["gate1"] = {
                    "available": True,
                    "median_improvement_pct": imp_pct,
                    "threshold_pct": GATE1_THRESHOLD_PCT,
                    "passed": bool(imp_pct >= GATE1_THRESHOLD_PCT),
                }
            else:
                split_entry["gate1"] = {
                    "available": False,
                    "median_improvement_pct": None,
                    "threshold_pct": GATE1_THRESHOLD_PCT,
                    "passed": None,
                }

        splits_summary[split] = split_entry

    return {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(
            timespec="seconds"
        ),
        "note": (
            "Scaled-down preliminary run (500/100/200 generated instances); "
            "reference = best of 3 PyVRP seeds with short time limits."
        ),
        "w2_parameters": {
            "lambda": W2_PARAMS[0],
            "mu": W2_PARAMS[1],
            "nu": W2_PARAMS[2],
        },
        "bootstrap": {
            "resamples": bootstrap_resamples,
            "seed": bootstrap_seed,
            "confidence": 0.95,
        },
        "reference": ref_meta,
        "cpu_policy": cpu_policy,
        "worker_verification": worker_verification,
        "run_stats": run_stats,
        "splits": splits_summary,
    }


def _fmt_float(val, digits=3, signed=False):
    """Định dạng số thực cho bảng Markdown; trả về N/A khi thiếu."""
    if val is None:
        return "N/A"
    fmt = f"{{:{'+' if signed else ''}.{digits}f}}"
    return fmt.format(val)


def _fmt_p(val):
    """Định dạng p-value gọn và rõ nghĩa."""
    if val is None:
        return "N/A"
    if val < 1e-4:
        return f"{val:.2e}"
    return f"{val:.4f}"


def render_summary_markdown(summary):
    """Kết xuất báo cáo Markdown đầy đủ từ dict summary."""
    lines = [
        "# Clarke–Wright Evaluation on Generated PA1 Instances",
        "",
        f"> **Note:** {summary['note']}",
        "> **Oracle note:** `W1-grid` selects the best parameter triple per instance across the default 8,820-point grid and is a **per-instance oracle** (upper bound, not a deployable single-pass heuristic).",
        "",
        f"- Generated UTC: `{summary['timestamp_utc']}`",
        (
            f"- W2 parameters: `lambda={summary['w2_parameters']['lambda']:.3f}`, "
            f"`mu={summary['w2_parameters']['mu']:.3f}`, "
            f"`nu={summary['w2_parameters']['nu']:.3f}`"
        ),
    ]
    ref_meta = summary.get("reference") or {}
    if ref_meta.get("path"):
        status_str = "found" if ref_meta.get("exists") else "missing"
        lines.append(
            f"- PyVRP reference CSV: `{ref_meta['path']}` ({status_str}, {ref_meta.get('ok_rows', 0)} ok rows total)"
        )
    else:
        lines.append("- PyVRP reference CSV: not provided")

    for split_name, sp in summary["splits"].items():
        n_total = sp["n_instances"]
        n_ref = sp["reference_available"]
        lines.extend(["", f"## Split: `{split_name}` (n={n_total})", ""])
        if n_ref == 0:
            lines.append(
                f"_PyVRP reference unavailable (0/{n_total} instances); gaps and route deltas are marked N/A (rerun with the complete reference file to fill them)._"
            )
        elif n_ref < n_total:
            lines.append(
                f"_PyVRP reference incomplete ({n_ref}/{n_total} instances); gaps and route deltas are computed only on instances with a reference (rerun with the complete reference file to fill all)._"
            )
        else:
            lines.append(f"_PyVRP reference complete ({n_ref}/{n_total} instances)._")

        lines.extend(
            [
                "",
                "### Per-method summary",
                "",
                "| Method | n | Ref n | Mean gap vs PyVRP (%) | Median gap vs PyVRP (%) | Mean D / D_W0 | Mean routes − PyVRP | Median construct_ms |",
                "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            ]
        )
        for row in sp["methods"]:
            display_name = (
                f"{row['method']} (per-instance oracle)"
                if row["is_oracle"]
                else row["method"]
            )
            lines.append(
                "| "
                + " | ".join(
                    [
                        display_name,
                        str(row["n"]),
                        str(row["n_ref"]),
                        _fmt_float(row["mean_gap_pct"], 3),
                        _fmt_float(row["median_gap_pct"], 3),
                        _fmt_float(row["mean_ratio_to_w0"], 4),
                        _fmt_float(row["mean_routes_minus_ref"], 3, signed=True),
                        _fmt_float(row["median_construct_ms"], 3),
                    ]
                )
                + " |"
            )

        lines.extend(["", "### Paired comparisons", ""])
        comparisons = sp["paired_comparisons"]
        if comparisons:
            lines.extend(
                [
                    "| Comparison (A vs B) | n | Median Δ (%) | Mean Δ (%) | Bootstrap 95% CI of median (%) | W / T / L | Wilcoxon p (1-sided) | Holm p |",
                    "| --- | ---: | ---: | ---: | ---: | :---: | ---: | ---: |",
                ]
            )
            for comp in comparisons:
                ci_str = (
                    f"[{_fmt_float(comp['bootstrap_ci95_low_pct'], 3, signed=True)}, "
                    f"{_fmt_float(comp['bootstrap_ci95_high_pct'], 3, signed=True)}]"
                )
                wtl = f"{comp['wins']} / {comp['ties']} / {comp['losses']}"
                lines.append(
                    "| "
                    + " | ".join(
                        [
                            comp["label"],
                            str(comp["n"]),
                            _fmt_float(comp["median_delta_pct"], 3, signed=True),
                            _fmt_float(comp["mean_delta_pct"], 3, signed=True),
                            ci_str,
                            wtl,
                            _fmt_p(comp["p_raw"]),
                            _fmt_p(comp["p_holm"]),
                        ]
                    )
                    + " |"
                )
            lines.extend(
                [
                    "",
                    (
                        "_Δ = (D_A − D_B) / D_B × 100% (negative = A shorter than B); "
                        "W/T/L counts wins (D_A < D_B), ties (D_A = D_B), losses (D_A > D_B); "
                        f"bootstrap 95% CI of median uses {summary['bootstrap']['resamples']} resamples (seed {summary['bootstrap']['seed']}); "
                        "one-sided Wilcoxon signed-rank tests A shorter than B with zero differences dropped, Holm-adjusted across comparisons in this split._"
                    ),
                ]
            )
        else:
            lines.append("_No paired comparisons available for this split._")

        if split_name == "val" and "gate1" in sp:
            g1 = sp["gate1"]
            lines.append("")
            if g1["available"]:
                verdict = "PASS" if g1["passed"] else "FAIL"
                lines.append(
                    f"**Gate 1 (val):** median improvement of W4 over W2 = "
                    f"{g1['median_improvement_pct']:.3f}% (threshold {g1['threshold_pct']:.1f}%) — **{verdict}**."
                )
            else:
                lines.append(
                    f"**Gate 1 (val):** median improvement of W4 over W2 = "
                    f"N/A (threshold {g1['threshold_pct']:.1f}%; W4 not evaluated yet)."
                )

    lines.append("")
    return "\n".join(lines)


def write_summary_files(out_dir, summary):
    """Ghi summary.md và summary.json vào out_dir với kết thúc dòng LF."""
    os.makedirs(out_dir, exist_ok=True)
    md_path = os.path.join(out_dir, "summary.md")
    json_path = os.path.join(out_dir, "summary.json")

    md_text = render_summary_markdown(summary)
    with open(md_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(md_text)
    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return md_path, json_path


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--instances",
        required=True,
        help="Thư mục gốc chứa các thư mục con theo split (vd: val/, test/)",
    )
    ap.add_argument(
        "--reference",
        default=None,
        help="Đường dẫn tới summary.csv tham chiếu PyVRP (chấp nhận thiếu hoặc chưa đủ)",
    )
    ap.add_argument(
        "--out",
        required=True,
        help="Thư mục đầu ra cho runs.csv, summary.md và summary.json",
    )
    ap.add_argument(
        "--splits",
        nargs="+",
        default=list(DEFAULT_SPLITS),
        help="Danh sách split cần đánh giá (mặc định: val test)",
    )
    ap.add_argument(
        "--w4-scores",
        default=None,
        help="Thư mục chứa điểm cạnh W4 theo dạng <w4-dir>/<split>/<instance>.csv",
    )
    ap.add_argument(
        "--jobs",
        type=int,
        default=MAX_JOBS,
        help=f"Số worker song song tối đa (kẹp trong 1..{MAX_JOBS}, mặc định: {MAX_JOBS})",
    )
    ap.add_argument(
        "--affinity",
        default=hex(DEFAULT_AFFINITY),
        help=f"Mask affinity CPU (mặc định: {hex(DEFAULT_AFFINITY)})",
    )
    ap.add_argument(
        "--exe",
        default=DEFAULT_EXE,
        help=f"Đường dẫn tới routecraft(.exe) (mặc định: {DEFAULT_EXE})",
    )
    ap.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Giới hạn giây cho mỗi lần giải (mặc định: {DEFAULT_TIMEOUT})",
    )
    ap.add_argument(
        "--no-pin",
        action="store_true",
        help="Tắt ghim CPU (chỉ dùng cho kiểm thử)",
    )
    return ap


def main(argv=None):
    """Điểm vào chính cho CLI đánh giá biến thể Clarke–Wright."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    exe = args.exe
    if os.name == "nt" and not exe.lower().endswith(".exe"):
        exe += ".exe"
    exe = os.path.abspath(exe)
    if not os.path.isfile(exe):
        print(f"Lỗi: Không tìm thấy solver exe: {exe}", file=sys.stderr)
        return 2

    jobs = max(1, min(args.jobs, MAX_JOBS))
    try:
        cpu_mask = int(str(args.affinity), 0)
    except ValueError:
        print(f"Lỗi: --affinity không hợp lệ: {args.affinity}", file=sys.stderr)
        return 2
    if cpu_mask <= 0:
        print(f"Lỗi: --affinity phải dương: {args.affinity}", file=sys.stderr)
        return 2

    def log(msg):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}] {msg}", flush=True)

    cpu_policy = None
    verify_mask = None
    verify_state = None
    if not args.no_pin:
        try:
            cpu_policy = pin_and_verify_current_process(cpu_mask)
            verify_mask = cpu_mask
            verify_state = {
                "lock": threading.Lock(),
                "verified_workers": 0,
                "sample_pid": None,
                "sample_mask": None,
                "sample_priority": None,
            }
            log(
                f"Đã ghim và kiểm chứng PID={cpu_policy['pid']}: "
                f"mask={cpu_policy['affinity_mask']}, priority={cpu_policy['priority_class']}."
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Lỗi ghim CPU: {exc}", file=sys.stderr)
            return 1

    try:
        instances_by_split = {
            split: list_split_instances(args.instances, split)
            for split in args.splits
        }
    except Exception as exc:  # noqa: BLE001
        print(f"Lỗi đọc danh sách instance: {exc}", file=sys.stderr)
        return 2

    methods = list(BASE_METHODS)
    if args.w4_scores:
        methods.append("W4")

    def solver_fn(vrp_path, method_args, _split, _inst_name, _method):
        return run_solver(
            exe=exe,
            vrp_path=vrp_path,
            method_args=method_args,
            timeout=args.timeout,
            expected_mask=verify_mask,
            verify_state=verify_state,
        )

    effective, run_stats = run_evaluations(
        instances_by_split=instances_by_split,
        methods=methods,
        out_dir=args.out,
        run_fn=solver_fn,
        w4_scores_dir=args.w4_scores,
        jobs=jobs,
        log_fn=log,
    )

    ref_map, ref_meta = read_reference_csv(args.reference)
    summary = build_summary(
        splits=args.splits,
        instances_by_split=instances_by_split,
        effective_map=effective,
        ref_map=ref_map,
        ref_meta=ref_meta,
        requested_methods=methods,
        cpu_policy=cpu_policy,
        verify_state=verify_state,
        run_stats=run_stats,
    )
    md_path, json_path = write_summary_files(args.out, summary)
    log(
        f"Hoàn tất: ok={run_stats['ok']}, lỗi={run_stats['failed']}, "
        f"bỏ qua={run_stats['skipped']}. Đã ghi {md_path} và {json_path}."
    )
    return 0 if run_stats["failed"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
