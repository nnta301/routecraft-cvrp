#!/usr/bin/env python3
"""Chạy cw-grid trên các bộ instance PA1 và ghép ma trận chi phí N × 8.820."""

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

CSV_HEADER = "lambda,mu,nu,total_distance,num_routes"
MANIFEST_COLUMNS = ["split", "instance", "customers", "status"]

DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_SPLITS = ("train", "val", "test")
DEFAULT_AFFINITY = 0x540
MAX_JOBS = 3
DEFAULT_TIMEOUT = 120.0
DEFAULT_EXPECTED_CONFIGS = 8820
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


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


def read_vrp_customers(vrp_path):
    """Đọc số khách hàng (DIMENSION - 1) từ phần đầu tệp .vrp; trả về None nếu không tìm thấy."""
    try:
        with open(vrp_path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                stripped = line.strip()
                if not stripped:
                    continue
                upper = stripped.upper()
                if upper.startswith("DIMENSION"):
                    parts = stripped.split(":", 1)
                    if len(parts) == 2:
                        dim = int(parts[1].strip())
                        return max(0, dim - 1)
                if upper.startswith("NODE_COORD_SECTION"):
                    break
    except (OSError, ValueError):
        return None
    return None


def is_grid_csv_complete(csv_path, expected_configs=DEFAULT_EXPECTED_CONFIGS):
    """Kiểm tra tệp CSV lưới đã tồn tại, đúng dòng tiêu đề và đủ expected_configs + 1 dòng."""
    if not os.path.isfile(csv_path):
        return False
    expected_lines = int(expected_configs) + 1
    try:
        with open(csv_path, "r", encoding="utf-8") as f:
            first_line = f.readline()
            if first_line.rstrip("\r\n") != CSV_HEADER:
                return False
            count = 1
            for _ in f:
                count += 1
                if count > expected_lines:
                    return False
            return count == expected_lines
    except OSError:
        return False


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
            raise RuntimeError(
                f"Kiểm chứng sched_getaffinity thất bại: {actual} != {cpus}"
            )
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


def _pin_and_verify_worker(proc, expected_mask):
    """Đảm bảo tiến trình worker chạy đúng affinity mask và mức ưu tiên BelowNormal."""
    if os.name != "nt" or expected_mask is None:
        return None
    import ctypes

    handle = int(proc._handle)
    k32 = ctypes.windll.kernel32
    k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
    k32.SetProcessAffinityMask.restype = ctypes.c_int
    k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.SetPriorityClass.restype = ctypes.c_int

    actual_mask, actual_prio = _windows_get_affinity_and_priority(handle)
    if actual_mask != expected_mask:
        if not k32.SetProcessAffinityMask(
            ctypes.c_void_p(handle), ctypes.c_size_t(expected_mask)
        ):
            raise RuntimeError(
                f"Worker PID {proc.pid} có affinity {hex(actual_mask)} != {hex(expected_mask)} "
                "và không đặt lại được."
            )
    if actual_prio != BELOW_NORMAL_PRIORITY_CLASS:
        if not k32.SetPriorityClass(
            ctypes.c_void_p(handle), BELOW_NORMAL_PRIORITY_CLASS
        ):
            raise RuntimeError(
                f"Worker PID {proc.pid} có độ ưu tiên {hex(actual_prio)} != BelowNormal "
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


def run_grid_instance(
    exe,
    vrp_path,
    csv_path,
    timeout=DEFAULT_TIMEOUT,
    expected_mask=None,
    verify_state=None,
    expected_configs=DEFAULT_EXPECTED_CONFIGS,
    extra_args=None,
):
    """Chạy cw-grid cho một instance, ghi ra tệp tạm rồi đổi tên nguyên tử sang csv_path."""
    parent_dir = os.path.dirname(os.path.abspath(csv_path))
    os.makedirs(parent_dir, exist_ok=True)
    tmp_path = f"{csv_path}.tmp.{os.getpid()}.{threading.get_ident()}"

    cmd = [
        exe,
        "solve",
        "--input",
        vrp_path,
        "--method",
        "cw-grid",
        "--grid-out",
        tmp_path,
        "--format",
        "json",
    ]
    if extra_args:
        cmd.extend(extra_args)

    popen_kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt" and expected_mask is not None:
        popen_kwargs["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS

    def _cleanup_tmp():
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    try:
        proc = subprocess.Popen(cmd, **popen_kwargs)
    except OSError as exc:
        _cleanup_tmp()
        return {"status": "error", "message": str(exc)}

    try:
        if expected_mask is not None and os.name == "nt":
            info = _pin_and_verify_worker(proc, expected_mask)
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
        _cleanup_tmp()
        return {"status": "timeout", "message": f"Quá thời gian {timeout}s"}
    except Exception as exc:  # noqa: BLE001
        proc.kill()
        proc.communicate()
        _cleanup_tmp()
        return {"status": "error", "message": str(exc)}

    if proc.returncode != 0:
        _cleanup_tmp()
        return {
            "status": "error",
            "message": f"Mã thoát {proc.returncode}: {stderr.strip()[:200]}",
        }

    try:
        data = json.loads(stdout)
        feasible = bool(data.get("feasible"))
    except (ValueError, TypeError) as exc:
        _cleanup_tmp()
        return {"status": "error", "message": f"JSON không hợp lệ: {exc}"}

    if not feasible:
        _cleanup_tmp()
        return {"status": "infeasible", "message": "Nghiệm tốt nhất không khả thi"}

    if not is_grid_csv_complete(tmp_path, expected_configs=expected_configs):
        _cleanup_tmp()
        return {
            "status": "error",
            "message": f"Tệp CSV lưới không đủ {expected_configs + 1} dòng hoặc sai tiêu đề",
        }

    try:
        os.replace(tmp_path, csv_path)
    except OSError as exc:
        _cleanup_tmp()
        return {"status": "error", "message": f"Không thể đổi tên tệp tạm: {exc}"}

    return {"status": "ok"}


def parse_grid_csv(csv_path, expected_configs=DEFAULT_EXPECTED_CONFIGS):
    """Đọc tệp CSV lưới thành (params[M,3] float64, cost[M] int64, routes[M] int16)."""
    params = np.empty((expected_configs, 3), dtype=np.float64)
    cost = np.empty(expected_configs, dtype=np.int64)
    routes = np.empty(expected_configs, dtype=np.int16)

    with open(csv_path, "r", encoding="utf-8") as f:
        header = f.readline().rstrip("\r\n")
        if header != CSV_HEADER:
            raise ValueError(
                f"Tiêu đề CSV không hợp lệ trong {csv_path}: '{header}'"
            )
        idx = 0
        for line in f:
            stripped = line.strip()
            if not stripped:
                continue
            if idx >= expected_configs:
                raise ValueError(
                    f"Tệp {csv_path} có nhiều hơn {expected_configs} cấu hình"
                )
            parts = stripped.split(",")
            if len(parts) != 5:
                raise ValueError(
                    f"Dòng {idx + 2} trong {csv_path} không có đúng 5 cột"
                )
            lam = float(parts[0])
            mu = float(parts[1])
            nu = float(parts[2])
            if not (math.isfinite(lam) and math.isfinite(mu) and math.isfinite(nu)):
                raise ValueError(
                    f"Tham số không hữu hạn tại dòng {idx + 2} trong {csv_path}"
                )
            dist_val = int(parts[3])
            routes_val = int(parts[4])
            if dist_val <= 0 or routes_val <= 0 or routes_val > 32767:
                raise ValueError(
                    f"Giá trị cost/routes không hợp lệ tại dòng {idx + 2} trong {csv_path}: "
                    f"({dist_val}, {routes_val})"
                )
            params[idx, 0] = lam
            params[idx, 1] = mu
            params[idx, 2] = nu
            cost[idx] = dist_val
            routes[idx] = routes_val
            idx += 1

    if idx != expected_configs:
        raise ValueError(
            f"Tệp {csv_path} chỉ có {idx} cấu hình, mong đợi {expected_configs}"
        )
    return params, cost, routes


def assemble_matrix(
    items,
    out_dir,
    expected_configs=DEFAULT_EXPECTED_CONFIGS,
):
    """Ghép toàn bộ CSV theo danh sách items=(split, instance_name, vrp_path) thành matrix.npz."""
    n = len(items)
    if n == 0:
        raise ValueError("Danh sách instance rỗng, không thể tạo ma trận.")

    instances = []
    splits = []
    ref_params = None
    cost_mat = np.empty((n, expected_configs), dtype=np.int64)
    routes_mat = np.empty((n, expected_configs), dtype=np.int16)

    for row_idx, (split, inst_name, _vrp_path) in enumerate(items):
        csv_path = os.path.join(out_dir, split, f"{inst_name}.csv")
        if not os.path.isfile(csv_path):
            raise FileNotFoundError(f"Thiếu tệp CSV lưới: {csv_path}")
        cur_params, cur_cost, cur_routes = parse_grid_csv(
            csv_path, expected_configs=expected_configs
        )
        if ref_params is None:
            ref_params = cur_params
        elif not np.array_equal(cur_params, ref_params):
            raise ValueError(
                f"Lưới tham số trong {csv_path} không khớp tệp CSV đầu tiên."
            )
        instances.append(inst_name)
        splits.append(split)
        cost_mat[row_idx] = cur_cost
        routes_mat[row_idx] = cur_routes

    npz_path = os.path.join(out_dir, "matrix.npz")
    tmp_npz = os.path.join(out_dir, f"matrix.tmp.{os.getpid()}.npz")
    try:
        np.savez_compressed(
            tmp_npz,
            instances=np.asarray(instances, dtype=str),
            splits=np.asarray(splits, dtype=str),
            params=ref_params,
            cost=cost_mat,
            routes=routes_mat,
        )
        os.replace(tmp_npz, npz_path)
    except Exception:
        if os.path.exists(tmp_npz):
            try:
                os.remove(tmp_npz)
            except OSError:
                pass
        raise
    return npz_path


def write_manifest(manifest_path, rows):
    """Ghi manifest.csv với các cột split,instance,customers,status (kết thúc dòng LF)."""
    tmp_path = f"{manifest_path}.tmp.{os.getpid()}"
    try:
        with open(tmp_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=MANIFEST_COLUMNS, lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        os.replace(tmp_path, manifest_path)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def run_grid_matrix(
    instances_by_split,
    out_dir,
    run_fn,
    jobs=MAX_JOBS,
    expected_configs=DEFAULT_EXPECTED_CONFIGS,
    progress_every=25,
    log_fn=None,
):
    """Chạy (có hỗ trợ resume) trên toàn bộ instance, ghi manifest.csv và matrix.npz."""
    os.makedirs(out_dir, exist_ok=True)
    items = []
    for split, inst_list in instances_by_split.items():
        for inst_name, vrp_path in inst_list:
            items.append((split, inst_name, vrp_path))

    status_by_key = {}
    customers_by_key = {}
    tasks = []
    skipped = 0

    for split, inst_name, vrp_path in items:
        key = (split, inst_name)
        customers = read_vrp_customers(vrp_path)
        customers_by_key[key] = "" if customers is None else str(customers)
        csv_path = os.path.join(out_dir, split, f"{inst_name}.csv")
        if is_grid_csv_complete(csv_path, expected_configs=expected_configs):
            skipped += 1
            status_by_key[key] = "ok"
        else:
            tasks.append((split, inst_name, vrp_path, csv_path))

    if log_fn:
        log_fn(
            f"Kế hoạch chạy: tổng={len(items)}, bỏ qua (đã đủ dòng)={skipped}, "
            f"cần chạy={len(tasks)}, jobs={jobs}"
        )

    ok = 0
    failed = 0
    t0 = time.monotonic()

    if tasks:
        executor = ThreadPoolExecutor(max_workers=jobs)
        try:
            fut_map = {
                executor.submit(run_fn, vrp_path, csv_path, split, inst_name): (
                    split,
                    inst_name,
                )
                for split, inst_name, vrp_path, csv_path in tasks
            }
            done_count = 0
            for fut in as_completed(fut_map):
                split, inst_name = fut_map[fut]
                try:
                    res = fut.result()
                except Exception as exc:  # noqa: BLE001
                    res = {"status": "error", "message": str(exc)}
                status = res.get("status", "error")
                status_by_key[(split, inst_name)] = status
                done_count += 1
                if status == "ok":
                    ok += 1
                else:
                    failed += 1
                    print(
                        f"Lỗi [{status}]: {split}/{inst_name} {res.get('message', '')}",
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
                        f"(ok={ok}, lỗi={failed}, {rate:.2f} inst/s, ước tính còn {rem:.1f}s)"
                    )
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

    manifest_rows = [
        {
            "split": split,
            "instance": inst_name,
            "customers": customers_by_key[(split, inst_name)],
            "status": status_by_key.get((split, inst_name), "error"),
        }
        for split, inst_name, _vrp_path in items
    ]
    manifest_path = os.path.join(out_dir, "manifest.csv")
    write_manifest(manifest_path, manifest_rows)

    npz_path = None
    if failed == 0:
        npz_path = assemble_matrix(
            items, out_dir, expected_configs=expected_configs
        )

    return {
        "total": len(items),
        "ok": ok,
        "skipped": skipped,
        "failed": failed,
        "elapsed_s": time.monotonic() - t0,
        "manifest_path": manifest_path,
        "npz_path": npz_path,
    }


def verify_matrix(
    npz_path,
    runs_csv_path,
    instances_dir,
    exe,
    out_txt_path=None,
    random_samples=5,
    seed=2026,
    timeout=DEFAULT_TIMEOUT,
    expected_mask=None,
):
    """Kiểm chứng ma trận với runs.csv (W1-grid, W0) và chạy lại ngẫu nhiên --method cw."""
    with np.load(npz_path) as data:
        instances = data["instances"]
        splits = data["splits"]
        params = data["params"]
        cost = data["cost"]
        routes = data["routes"]

    row_index = {
        (str(sp), str(inst)): i for i, (sp, inst) in enumerate(zip(splits, instances))
    }

    # Đọc dòng cuối cùng có hiệu lực cho mỗi (split, instance, method) trong runs.csv.
    eval_latest = {}
    with open(runs_csv_path, "r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            if row.get("status") == "ok":
                eval_latest[(row["split"], row["instance"], row["method"])] = int(
                    float(row["total_distance"])
                )

    # 1. So sánh row min của cost với W1-grid trong runs.csv.
    w1_keys = sorted(k for k in eval_latest if k[2] == "W1-grid")
    w1_matched = 0
    w1_mismatches = []
    for sp, inst, _ in w1_keys:
        idx = row_index.get((sp, inst))
        if idx is None:
            w1_mismatches.append((sp, inst, "missing_in_matrix", eval_latest[(sp, inst, "W1-grid")]))
            continue
        mat_min = int(cost[idx].min())
        ref_val = eval_latest[(sp, inst, "W1-grid")]
        if mat_min == ref_val:
            w1_matched += 1
        else:
            w1_mismatches.append((sp, inst, mat_min, ref_val))

    # 2. Tìm cột gần (1, 0, 0) nhất và so sánh với W0 trong runs.csv.
    w0_target = np.array([1.0, 0.0, 0.0], dtype=np.float64)
    w0_col = int(np.argmin(np.sum((params - w0_target) ** 2, axis=1)))
    w0_col_params = params[w0_col]
    w0_keys = sorted(k for k in eval_latest if k[2] == "W0")
    w0_matched = 0
    w0_mismatches = []
    for sp, inst, _ in w0_keys:
        idx = row_index.get((sp, inst))
        if idx is None:
            w0_mismatches.append((sp, inst, "missing_in_matrix", eval_latest[(sp, inst, "W0")]))
            continue
        mat_val = int(cost[idx, w0_col])
        ref_val = eval_latest[(sp, inst, "W0")]
        if mat_val == ref_val:
            w0_matched += 1
        else:
            w0_mismatches.append((sp, inst, mat_val, ref_val))

    # 3. Chọn ngẫu nhiên random_samples cặp (instance, cấu hình) và chạy lại --method cw.
    rng = np.random.default_rng(seed)
    sample_rows = rng.choice(len(instances), size=random_samples, replace=False)
    sample_cols = rng.integers(0, params.shape[0], size=random_samples)
    sample_results = []
    sample_matched = 0
    popen_kwargs = {
        "stdout": subprocess.PIPE,
        "stderr": subprocess.PIPE,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
    }
    if os.name == "nt" and expected_mask is not None:
        popen_kwargs["creationflags"] = subprocess.BELOW_NORMAL_PRIORITY_CLASS

    for r_idx, c_idx in zip(sample_rows, sample_cols):
        sp = str(splits[int(r_idx)])
        inst = str(instances[int(r_idx)])
        vrp_path = os.path.join(instances_dir, sp, f"{inst}.vrp")
        lam, mu, nu = params[int(c_idx)]
        expected_dist = int(cost[int(r_idx), int(c_idx)])
        expected_routes = int(routes[int(r_idx), int(c_idx)])
        cmd = [
            exe,
            "solve",
            "--input",
            vrp_path,
            "--method",
            "cw",
            "--lambda",
            f"{lam:.17g}",
            "--mu",
            f"{mu:.17g}",
            "--nu",
            f"{nu:.17g}",
            "--format",
            "json",
        ]
        proc = subprocess.Popen(cmd, **popen_kwargs)
        if expected_mask is not None and os.name == "nt":
            _pin_and_verify_worker(proc, expected_mask)
        stdout, stderr = proc.communicate(timeout=timeout)
        if proc.returncode != 0:
            raise RuntimeError(
                f"Chạy lại --method cw thất bại cho {sp}/{inst}: {stderr.strip()}"
            )
        parsed = json.loads(stdout)
        actual_dist = int(parsed["total_distance"])
        actual_routes = int(parsed["num_routes"])
        ok = bool(parsed.get("feasible")) and actual_dist == expected_dist and actual_routes == expected_routes
        if ok:
            sample_matched += 1
        sample_results.append(
            {
                "split": sp,
                "instance": inst,
                "col": int(c_idx),
                "params": (float(lam), float(mu), float(nu)),
                "matrix_dist": expected_dist,
                "cw_dist": actual_dist,
                "matrix_routes": expected_routes,
                "cw_routes": actual_routes,
                "match": ok,
            }
        )

    all_ok = (
        len(w1_keys) > 0
        and w1_matched == len(w1_keys)
        and len(w0_keys) > 0
        and w0_matched == len(w0_keys)
        and sample_matched == random_samples
    )

    lines = [
        f"matrix: {npz_path}",
        f"shape: cost={tuple(cost.shape)} ({cost.dtype}), routes={tuple(routes.shape)} ({routes.dtype}), params={tuple(params.shape)} ({params.dtype})",
        f"check_1_w1_grid_min: {w1_matched}/{len(w1_keys)} matched",
        f"check_2_w0_param_col: col={w0_col}, params=({w0_col_params[0]:.17g}, {w0_col_params[1]:.17g}, {w0_col_params[2]:.17g}), {w0_matched}/{len(w0_keys)} matched",
        f"check_3_random_cw_rerun: {sample_matched}/{random_samples} matched (seed={seed})",
    ]
    for s in sample_results:
        lam, mu, nu = s["params"]
        lines.append(
            f"  - {s['split']}/{s['instance']} col={s['col']} "
            f"(lambda={lam:.17g}, mu={mu:.17g}, nu={nu:.17g}): "
            f"matrix=({s['matrix_dist']}, {s['matrix_routes']}r) vs "
            f"cw=({s['cw_dist']}, {s['cw_routes']}r) -> {'OK' if s['match'] else 'MISMATCH'}"
        )
    if w1_mismatches:
        lines.append(f"w1_mismatches_sample: {w1_mismatches[:5]}")
    if w0_mismatches:
        lines.append(f"w0_mismatches_sample: {w0_mismatches[:5]}")
    lines.append(f"overall: {'PASS' if all_ok else 'FAIL'}")

    report = "\n".join(lines) + "\n"
    if out_txt_path:
        with open(out_txt_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
    return {
        "all_ok": all_ok,
        "w1_matched": w1_matched,
        "w1_total": len(w1_keys),
        "w0_matched": w0_matched,
        "w0_total": len(w0_keys),
        "w0_col": w0_col,
        "sample_matched": sample_matched,
        "sample_total": random_samples,
        "report": report,
    }


def build_parser():
    """Tạo bộ phân tích tham số dòng lệnh."""
    ap = argparse.ArgumentParser(
        description="Chạy cw-grid trên tập instance PA1 và ghép ma trận chi phí."
    )
    ap.add_argument(
        "--instances",
        required=True,
        help="Thư mục gốc chứa các thư mục con train/, val/, test/.",
    )
    ap.add_argument(
        "--out",
        required=True,
        help="Thư mục đầu ra cho các tệp CSV lưới, manifest.csv và matrix.npz.",
    )
    ap.add_argument(
        "--splits",
        nargs="+",
        default=list(DEFAULT_SPLITS),
        help=f"Danh sách split cần chạy (mặc định: {' '.join(DEFAULT_SPLITS)}).",
    )
    ap.add_argument(
        "--exe",
        default=DEFAULT_EXE,
        help=f"Đường dẫn tới routecraft(.exe) (mặc định: {DEFAULT_EXE}).",
    )
    ap.add_argument(
        "--jobs",
        type=int,
        default=MAX_JOBS,
        help=f"Số worker song song tối đa (kẹp trong 1..{MAX_JOBS}, mặc định: {MAX_JOBS}).",
    )
    ap.add_argument(
        "--affinity",
        default=hex(DEFAULT_AFFINITY),
        help=f"Mask affinity CPU (mặc định: {hex(DEFAULT_AFFINITY)}).",
    )
    ap.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT,
        help=f"Giới hạn giây cho mỗi instance (mặc định: {DEFAULT_TIMEOUT}).",
    )
    ap.add_argument(
        "--expected-configs",
        type=int,
        default=DEFAULT_EXPECTED_CONFIGS,
        help=f"Số cấu hình lưới mong đợi (mặc định: {DEFAULT_EXPECTED_CONFIGS}).",
    )
    ap.add_argument(
        "--verify-eval",
        default=None,
        help="Đường dẫn runs.csv (tùy chọn) để chạy kiểm chứng và ghi verify.txt sau khi ghép ma trận.",
    )
    ap.add_argument(
        "--no-pin",
        action="store_true",
        help="Tắt ghim CPU (chỉ dùng cho kiểm thử).",
    )
    return ap


def main(argv=None):
    """Điểm vào chính cho CLI tạo ma trận chi phí lưới W1."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    exe = args.exe
    if os.name == "nt" and not os.path.isfile(exe) and not exe.lower().endswith(".exe"):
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

    def solver_fn(vrp_path, csv_path, _split, _inst_name):
        return run_grid_instance(
            exe=exe,
            vrp_path=vrp_path,
            csv_path=csv_path,
            timeout=args.timeout,
            expected_mask=verify_mask,
            verify_state=verify_state,
            expected_configs=args.expected_configs,
        )

    stats = run_grid_matrix(
        instances_by_split=instances_by_split,
        out_dir=args.out,
        run_fn=solver_fn,
        jobs=jobs,
        expected_configs=args.expected_configs,
        log_fn=log,
    )

    if verify_state is not None:
        log(
            f"Kiểm chứng worker: verified={verify_state['verified_workers']}, "
            f"sample_pid={verify_state['sample_pid']}, "
            f"mask={verify_state['sample_mask']}, "
            f"priority={verify_state['sample_priority']}."
        )

    log(
        f"Hoàn tất: tổng={stats['total']}, chạy mới ok={stats['ok']}, "
        f"bỏ qua={stats['skipped']}, lỗi={stats['failed']}, "
        f"thời gian={stats['elapsed_s']:.1f}s. "
        f"manifest={stats['manifest_path']}, matrix={stats['npz_path']}"
    )

    if stats["failed"] != 0:
        return 1

    if args.verify_eval:
        verify_path = os.path.join(args.out, "verify.txt")
        vres = verify_matrix(
            npz_path=stats["npz_path"],
            runs_csv_path=args.verify_eval,
            instances_dir=args.instances,
            exe=exe,
            out_txt_path=verify_path,
            expected_mask=verify_mask,
        )
        log(f"Kiểm chứng xong -> {verify_path} (all_ok={vres['all_ok']})")
        if not vres["all_ok"]:
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
