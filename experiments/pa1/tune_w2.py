#!/usr/bin/env python3
"""Tinh chỉnh một bộ tham số toàn cục (lambda, mu, nu) cho Clarke-Wright W1 (W2)."""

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
from dataclasses import dataclass

import numpy as np

CSV_COLUMNS = [
    "stage",
    "triple_id",
    "lambda",
    "mu",
    "nu",
    "instance",
    "total_distance",
    "num_routes",
    "status",
]

DEFAULT_EXE = "build/Release/bin/Release/routecraft"
DEFAULT_INSTANCES_DIR = "runtime-output/pa1/instances"
DEFAULT_OUT_DIR = "runtime-output/pa1/w2"
DEFAULT_SEED = 2026
DEFAULT_STAGE1_CONFIGS = 400
DEFAULT_STAGE1_INSTANCES = 100
DEFAULT_STAGE2_TOP_K = 20
DEFAULT_TIMEOUT = 60.0

LAMBDA_BOUNDS = (0.1, 2.0)
MU_BOUNDS = (0.0, 2.0)
NU_BOUNDS = (0.0, 2.0)

W0_ID = "w0"
FIXED_REF_ID = "fixed_1_01_0"
LANE2_CPU_MASK = 0x540
MAX_JOBS = 3
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


@dataclass(frozen=True)
class Triple:
    """Một bộ tham số (lambda, mu, nu) cùng mã định danh duy nhất."""

    triple_id: str
    lam: float
    mu: float
    nu: float

    def as_tuple(self):
        return (self.lam, self.mu, self.nu)

    def to_dict(self):
        return {
            "triple_id": self.triple_id,
            "lambda": self.lam,
            "mu": self.mu,
            "nu": self.nu,
        }


def sample_stage1_triples(num_random=DEFAULT_STAGE1_CONFIGS, seed=DEFAULT_SEED):
    """Sinh danh sách bộ tham số vòng 1: 2 bộ cố định + num_random bộ ngẫu nhiên tất định."""
    if num_random < 0:
        raise ValueError(f"Số bộ tham số ngẫu nhiên phải không âm: {num_random}")

    fixed = [
        Triple(W0_ID, 1.0, 0.0, 0.0),
        Triple(FIXED_REF_ID, 1.0, 0.1, 0.0),
    ]
    seen = {t.as_tuple() for t in fixed}
    triples = list(fixed)

    rng = np.random.default_rng(seed)
    idx = 0
    while idx < num_random:
        lam = round(float(rng.uniform(*LAMBDA_BOUNDS)), 3)
        mu = round(float(rng.uniform(*MU_BOUNDS)), 3)
        nu = round(float(rng.uniform(*NU_BOUNDS)), 3)
        key = (lam, mu, nu)
        if key in seen:
            continue
        seen.add(key)
        triples.append(Triple(f"rand_{idx:03d}", lam, mu, nu))
        idx += 1

    return triples


def list_vrp_instances(split_dir, limit=None):
    """Liệt kê tệp .vrp trong thư mục split_dir theo thứ tự tên tăng dần."""
    if not os.path.isdir(split_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục instance: {split_dir}")
    names = sorted(
        fname for fname in os.listdir(split_dir) if fname.lower().endswith(".vrp")
    )
    paths = [os.path.join(split_dir, fname) for fname in names]
    if limit is not None:
        if limit <= 0:
            raise ValueError(f"Số lượng instance phải dương: {limit}")
        if len(paths) < limit:
            raise ValueError(
                f"Thư mục {split_dir} chỉ có {len(paths)} instance, không đủ {limit}"
            )
        paths = paths[:limit]
    if not paths:
        raise ValueError(f"Không có tệp .vrp nào trong {split_dir}")
    return paths


def instance_name_from_path(path):
    """Lấy tên instance (bỏ đuôi .vrp) từ đường dẫn."""
    return os.path.splitext(os.path.basename(path))[0]


def read_rows(csv_path):
    """Đọc toàn bộ dòng hiện có của runs.csv; trả về rỗng nếu chưa có tệp."""
    if not os.path.isfile(csv_path):
        return []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_rows(rows):
    """Dòng sau cùng của mỗi khóa (stage, triple_id, instance) là dòng có hiệu lực."""
    eff = {}
    for row in rows:
        key = (row["stage"], row["triple_id"], row["instance"])
        eff[key] = row
    return eff


def is_row_ok(row):
    """Kiểm tra dòng CSV có trạng thái ok và đủ trường số hợp lệ hay không."""
    if not row or row.get("status") != "ok":
        return False
    try:
        dist = float(row["total_distance"])
        routes = int(row["num_routes"])
        return math.isfinite(dist) and dist > 0 and routes > 0
    except (KeyError, TypeError, ValueError):
        return False


def _verify_resume_params(row, triple):
    """Đảm bảo bộ tham số đã lưu trong runs.csv khớp với bộ đang chạy lại."""
    try:
        saved = (float(row["lambda"]), float(row["mu"]), float(row["nu"]))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Dòng CSV không hợp lệ cho {triple.triple_id}: {row}") from exc
    if any(abs(a - b) > 1e-9 for a, b in zip(saved, triple.as_tuple())):
        raise ValueError(
            f"Tham số không khớp khi resume cho {triple.triple_id} "
            f"(CSV={saved}, hiện tại={triple.as_tuple()}). Hãy dùng --out khác."
        )


def compute_objective(distances_by_triple, triple_id, instance_names, w0_id=W0_ID):
    """Tính mục tiêu mean(D_t(I) / D_W0(I)) trên danh sách instance_names."""
    if not instance_names:
        raise ValueError("Danh sách instance rỗng khi tính mục tiêu.")
    if w0_id not in distances_by_triple:
        raise KeyError(f"Thiếu kết quả chuẩn {w0_id}.")
    if triple_id not in distances_by_triple:
        raise KeyError(f"Thiếu kết quả cho bộ {triple_id}.")

    w0_map = distances_by_triple[w0_id]
    t_map = distances_by_triple[triple_id]
    total_ratio = 0.0
    for name in instance_names:
        if name not in w0_map:
            raise KeyError(f"Thiếu khoảng cách {w0_id} cho instance {name}.")
        if name not in t_map:
            raise KeyError(f"Thiếu khoảng cách {triple_id} cho instance {name}.")
        d_w0 = float(w0_map[name])
        d_t = float(t_map[name])
        if not math.isfinite(d_w0) or d_w0 <= 0.0:
            raise ValueError(f"Khoảng cách {w0_id} không hợp lệ ở {name}: {d_w0}")
        if not math.isfinite(d_t) or d_t <= 0.0:
            raise ValueError(f"Khoảng cách {triple_id} không hợp lệ ở {name}: {d_t}")
        total_ratio += d_t / d_w0
    return total_ratio / len(instance_names)


def rank_triples(triples, distances_by_triple, instance_names, w0_id=W0_ID):
    """Xếp hạng các bộ tham số: mục tiêu nhỏ hơn tốt hơn; hòa chọn lambda, mu, nu nhỏ hơn."""
    scored = []
    for triple in triples:
        obj = compute_objective(distances_by_triple, triple.triple_id, instance_names, w0_id=w0_id)
        scored.append((triple, obj))
    scored.sort(key=lambda item: (item[1], item[0].lam, item[0].mu, item[0].nu))
    return scored


def compute_validation_metrics(chosen_distances, w0_distances, instance_names):
    """Tính mục tiêu và mức cải thiện trung vị theo từng instance trên tập validation."""
    if not instance_names:
        raise ValueError("Danh sách instance validation rỗng.")

    ratios = []
    improvements = []
    wins = ties = losses = 0
    for name in instance_names:
        d_w0 = float(w0_distances[name])
        d_c = float(chosen_distances[name])
        if not math.isfinite(d_w0) or d_w0 <= 0.0:
            raise ValueError(f"Khoảng cách W0 không hợp lệ trên validation ở {name}: {d_w0}")
        if not math.isfinite(d_c) or d_c <= 0.0:
            raise ValueError(f"Khoảng cách W2 không hợp lệ trên validation ở {name}: {d_c}")
        ratio = d_c / d_w0
        imp = (d_w0 - d_c) / d_w0
        ratios.append(ratio)
        improvements.append(imp)
        if d_c < d_w0:
            wins += 1
        elif d_c == d_w0:
            ties += 1
        else:
            losses += 1

    objective = float(sum(ratios) / len(ratios))
    median_improvement = float(np.median(improvements))
    mean_improvement = 1.0 - objective
    return {
        "num_instances": len(instance_names),
        "objective": objective,
        "w0_objective": 1.0,
        "median_improvement": median_improvement,
        "median_improvement_pct": median_improvement * 100.0,
        "mean_improvement": mean_improvement,
        "mean_improvement_pct": mean_improvement * 100.0,
        "wins_vs_w0": wins,
        "ties_vs_w0": ties,
        "losses_vs_w0": losses,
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
    if not k32.GetProcessAffinityMask(ctypes.c_void_p(handle), ctypes.byref(proc_mask), ctypes.byref(sys_mask)):
        raise RuntimeError(f"GetProcessAffinityMask thất bại (error={ctypes.get_last_error()}).")
    prio = int(k32.GetPriorityClass(ctypes.c_void_p(handle)))
    if prio == 0:
        raise RuntimeError(f"GetPriorityClass thất bại (error={ctypes.get_last_error()}).")
    return int(proc_mask.value), prio


def pin_and_verify_current_process(mask=LANE2_CPU_MASK):
    """Ghim tiến trình hiện tại vào mask CPU và mức ưu tiên BelowNormal rồi kiểm chứng lại."""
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
        if not k32.SetProcessAffinityMask(ctypes.c_void_p(handle), ctypes.c_size_t(expected_mask)):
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


def run_solver(exe, vrp_path, triple, timeout=DEFAULT_TIMEOUT, expected_mask=None, verify_state=None):
    """Chạy routecraft.exe một lần cho (vrp_path, triple) và kiểm tra tính khả thi."""
    cmd = [
        exe,
        "solve",
        "--input",
        vrp_path,
        "--method",
        "cw",
        "--lambda",
        f"{triple.lam:.3f}",
        "--mu",
        f"{triple.mu:.3f}",
        "--nu",
        f"{triple.nu:.3f}",
        "--format",
        "json",
    ]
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
        return {"status": "error", "message": f"Mã thoát {proc.returncode}: {stderr.strip()[:200]}"}

    try:
        data = json.loads(stdout)
        feasible = bool(data.get("feasible"))
        total_distance = float(data["total_distance"])
        num_routes = int(data["num_routes"])
    except (ValueError, KeyError, TypeError) as exc:
        return {"status": "error", "message": f"JSON không hợp lệ: {exc}"}

    if not feasible:
        return {
            "status": "infeasible",
            "total_distance": total_distance,
            "num_routes": num_routes,
            "message": "Nghiệm không khả thi",
        }
    if not math.isfinite(total_distance) or total_distance <= 0:
        return {"status": "error", "message": f"total_distance không hợp lệ: {total_distance}"}

    return {
        "status": "ok",
        "total_distance": total_distance,
        "num_routes": num_routes,
    }


def _format_distance(value):
    """Định dạng khoảng cách gọn (số nguyên nếu chính xác, ngược lại số thực)."""
    if value is None or value == "":
        return ""
    fval = float(value)
    if fval.is_integer():
        return str(int(fval))
    return f"{fval:.6f}"


def run_stage(
    stage,
    triples,
    instance_paths,
    csv_path,
    existing_effective,
    jobs,
    run_fn,
    progress_every=500,
    log_fn=None,
):
    """Chạy một vòng (stage1/stage2/val), bỏ qua khóa đã ok, ghi và flush từng dòng ngay."""
    distances = {t.triple_id: {} for t in triples}
    tasks = []
    skipped = 0

    for triple in triples:
        for path in instance_paths:
            inst_name = instance_name_from_path(path)
            key = (stage, triple.triple_id, inst_name)
            prev = existing_effective.get(key)
            if is_row_ok(prev):
                _verify_resume_params(prev, triple)
                distances[triple.triple_id][inst_name] = float(prev["total_distance"])
                skipped += 1
            else:
                tasks.append((triple, path, inst_name))

    total_stage = len(triples) * len(instance_paths)
    if log_fn:
        log_fn(
            f"[{stage}] tổng={total_stage}, bỏ qua (đã ok)={skipped}, "
            f"cần chạy={len(tasks)}, jobs={jobs}"
        )

    if not tasks:
        return distances, 0, skipped

    os.makedirs(os.path.dirname(os.path.abspath(csv_path)), exist_ok=True)
    need_header = not os.path.isfile(csv_path) or os.path.getsize(csv_path) == 0

    executed = 0
    stage_t0 = time.monotonic()

    with open(csv_path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator="\n")
        if need_header:
            writer.writeheader()
            f.flush()

        executor = ThreadPoolExecutor(max_workers=jobs)
        try:
            future_map = {
                executor.submit(run_fn, path, triple): (triple, inst_name)
                for triple, path, inst_name in tasks
            }
            for fut in as_completed(future_map):
                triple, inst_name = future_map[fut]
                try:
                    res = fut.result()
                except Exception as exc:  # noqa: BLE001
                    res = {"status": "error", "message": str(exc)}

                status = res.get("status", "error")
                row = {
                    "stage": stage,
                    "triple_id": triple.triple_id,
                    "lambda": f"{triple.lam:.3f}",
                    "mu": f"{triple.mu:.3f}",
                    "nu": f"{triple.nu:.3f}",
                    "instance": inst_name,
                    "total_distance": _format_distance(res.get("total_distance")),
                    "num_routes": "" if res.get("num_routes") is None else str(res["num_routes"]),
                    "status": status,
                }
                writer.writerow(row)
                f.flush()
                existing_effective[(stage, triple.triple_id, inst_name)] = row

                if status != "ok":
                    executor.shutdown(wait=True, cancel_futures=True)
                    raise RuntimeError(
                        f"Lỗi khi giải ở {stage}: triple={triple.triple_id} "
                        f"({triple.lam:.3f}, {triple.mu:.3f}, {triple.nu:.3f}), "
                        f"instance={inst_name}, status={status}, "
                        f"chi tiết={res.get('message', '')}"
                    )

                distances[triple.triple_id][inst_name] = float(res["total_distance"])
                executed += 1

                if log_fn and progress_every > 0 and (
                    executed % progress_every == 0 or executed == len(tasks)
                ):
                    elapsed = max(time.monotonic() - stage_t0, 1e-6)
                    rate = executed / elapsed
                    remaining = (len(tasks) - executed) / rate if rate > 0 else 0.0
                    log_fn(
                        f"[{stage}] tiến độ {executed}/{len(tasks)} "
                        f"(tổng {executed + skipped}/{total_stage}), "
                        f"{rate:.1f} solves/s, ước tính còn {remaining:.1f}s"
                    )
        finally:
            executor.shutdown(wait=True, cancel_futures=True)

    return distances, executed, skipped


def run_tuning(
    train_paths,
    val_paths,
    out_dir,
    run_fn,
    seed=DEFAULT_SEED,
    stage1_configs=DEFAULT_STAGE1_CONFIGS,
    stage1_instances=DEFAULT_STAGE1_INSTANCES,
    stage2_top_k=DEFAULT_STAGE2_TOP_K,
    jobs=MAX_JOBS,
    progress_every=500,
    cpu_policy=None,
    verify_state=None,
    log_fn=None,
):
    """Điều phối đủ 3 bước (vòng 1, vòng 2, validation) và xuất runs.csv + w2.json."""
    if stage1_instances <= 0 or stage1_instances > len(train_paths):
        raise ValueError(
            f"stage1_instances={stage1_instances} không hợp lệ với {len(train_paths)} train instances."
        )
    if stage2_top_k <= 0:
        raise ValueError(f"stage2_top_k phải dương: {stage2_top_k}")
    if not val_paths:
        raise ValueError("Danh sách instance validation rỗng.")

    t_start = time.monotonic()
    os.makedirs(out_dir, exist_ok=True)
    csv_path = os.path.join(out_dir, "runs.csv")
    json_path = os.path.join(out_dir, "w2.json")

    existing_effective = effective_rows(read_rows(csv_path))

    # Vòng 1: 2 bộ cố định + stage1_configs bộ ngẫu nhiên trên stage1_instances đầu tiên.
    stage1_triples = sample_stage1_triples(num_random=stage1_configs, seed=seed)
    w0_triple = stage1_triples[0]
    stage1_paths = train_paths[:stage1_instances]
    stage1_names = [instance_name_from_path(p) for p in stage1_paths]

    stage1_dist, s1_exec, s1_skip = run_stage(
        stage="stage1",
        triples=stage1_triples,
        instance_paths=stage1_paths,
        csv_path=csv_path,
        existing_effective=existing_effective,
        jobs=jobs,
        run_fn=run_fn,
        progress_every=progress_every,
        log_fn=log_fn,
    )
    stage1_ranked = rank_triples(stage1_triples, stage1_dist, stage1_names, w0_id=W0_ID)
    top_k = min(stage2_top_k, len(stage1_ranked))
    stage2_candidates = [triple for triple, _ in stage1_ranked[:top_k]]
    stage1_obj_map = {triple.triple_id: obj for triple, obj in stage1_ranked}

    if log_fn:
        best1, best1_obj = stage1_ranked[0]
        log_fn(
            f"[stage1] tốt nhất: {best1.triple_id} ({best1.lam:.3f}, {best1.mu:.3f}, {best1.nu:.3f}) "
            f"objective={best1_obj:.6f}; chọn top {top_k} vào stage2."
        )

    # Vòng 2: top K bộ của vòng 1 trên toàn bộ tập train; luôn có W0 làm mẫu số.
    stage2_eval_triples = list(stage2_candidates)
    if all(t.triple_id != W0_ID for t in stage2_eval_triples):
        stage2_eval_triples.append(w0_triple)
    stage2_names = [instance_name_from_path(p) for p in train_paths]

    stage2_dist, s2_exec, s2_skip = run_stage(
        stage="stage2",
        triples=stage2_eval_triples,
        instance_paths=train_paths,
        csv_path=csv_path,
        existing_effective=existing_effective,
        jobs=jobs,
        run_fn=run_fn,
        progress_every=progress_every,
        log_fn=log_fn,
    )
    stage2_ranked = rank_triples(stage2_candidates, stage2_dist, stage2_names, w0_id=W0_ID)
    chosen_triple, chosen_stage2_obj = stage2_ranked[0]
    chosen_stage1_obj = stage1_obj_map[chosen_triple.triple_id]

    if log_fn:
        log_fn(
            f"[stage2] bộ được chọn (W2): {chosen_triple.triple_id} "
            f"({chosen_triple.lam:.3f}, {chosen_triple.mu:.3f}, {chosen_triple.nu:.3f}), "
            f"stage1_obj={chosen_stage1_obj:.6f}, stage2_obj={chosen_stage2_obj:.6f}."
        )

    # Validation: đánh giá bộ được chọn và W0 trên tập val.
    val_triples = [w0_triple]
    if chosen_triple.triple_id != W0_ID:
        val_triples.append(chosen_triple)
    val_names = [instance_name_from_path(p) for p in val_paths]

    val_dist, v_exec, v_skip = run_stage(
        stage="val",
        triples=val_triples,
        instance_paths=val_paths,
        csv_path=csv_path,
        existing_effective=existing_effective,
        jobs=jobs,
        run_fn=run_fn,
        progress_every=progress_every,
        log_fn=log_fn,
    )
    val_metrics = compute_validation_metrics(
        val_dist[chosen_triple.triple_id],
        val_dist[W0_ID],
        val_names,
    )

    elapsed_sec = time.monotonic() - t_start
    worker_verification = None
    if verify_state is not None:
        with verify_state["lock"]:
            worker_verification = {
                "verified_worker_solves": verify_state["verified_workers"],
                "sample_worker_pid": verify_state["sample_pid"],
                "sample_worker_mask": verify_state["sample_mask"],
                "sample_worker_priority": verify_state["sample_priority"],
            }

    summary = {
        "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "seed": seed,
        "chosen": chosen_triple.to_dict(),
        "stage1": {
            "num_random_configs": stage1_configs,
            "num_total_configs": len(stage1_triples),
            "num_instances": len(stage1_paths),
            "w0_objective": 1.0,
            "chosen_objective": chosen_stage1_obj,
            "best": {**stage1_ranked[0][0].to_dict(), "objective": stage1_ranked[0][1]},
            "top_k": [
                {**triple.to_dict(), "objective": obj}
                for triple, obj in stage1_ranked[:top_k]
            ],
            "executed_solves": s1_exec,
            "skipped_solves": s1_skip,
        },
        "stage2": {
            "num_candidates": len(stage2_candidates),
            "num_instances": len(train_paths),
            "w0_objective": 1.0,
            "chosen_objective": chosen_stage2_obj,
            "ranking": [
                {**triple.to_dict(), "objective": obj}
                for triple, obj in stage2_ranked
            ],
            "executed_solves": s2_exec,
            "skipped_solves": s2_skip,
        },
        "validation": {
            **val_metrics,
            "executed_solves": v_exec,
            "skipped_solves": v_skip,
        },
        "cpu_policy": cpu_policy,
        "worker_verification": worker_verification,
        "jobs": jobs,
        "elapsed_seconds": round(elapsed_sec, 3),
    }

    with open(json_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
        f.write("\n")

    if log_fn:
        log_fn(
            f"[val] objective={val_metrics['objective']:.6f}, "
            f"median_improvement={val_metrics['median_improvement_pct']:.4f}%, "
            f"mean_improvement={val_metrics['mean_improvement_pct']:.4f}%, "
            f"wins/ties/losses={val_metrics['wins_vs_w0']}/{val_metrics['ties_vs_w0']}/{val_metrics['losses_vs_w0']}."
        )
        log_fn(f"Hoàn tất trong {elapsed_sec:.1f}s. Đã ghi {json_path} và {csv_path}.")

    return summary


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh."""
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--exe", default=DEFAULT_EXE, help="Đường dẫn tới routecraft(.exe)")
    ap.add_argument("--instances-dir", default=DEFAULT_INSTANCES_DIR, help="Thư mục chứa train/ và val/")
    ap.add_argument("--out", default=DEFAULT_OUT_DIR, help="Thư mục xuất runs.csv và w2.json")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Seed cho tìm kiếm ngẫu nhiên (mặc định: 2026)")
    ap.add_argument(
        "--stage1-configs",
        type=int,
        default=DEFAULT_STAGE1_CONFIGS,
        help="Số bộ tham số ngẫu nhiên vòng 1 (chưa tính 2 bộ cố định; mặc định: 400)",
    )
    ap.add_argument(
        "--stage1-instances",
        type=int,
        default=DEFAULT_STAGE1_INSTANCES,
        help="Số instance train đầu tiên cho vòng 1 (mặc định: 100)",
    )
    ap.add_argument(
        "--stage2-top-k",
        type=int,
        default=DEFAULT_STAGE2_TOP_K,
        help="Số bộ tốt nhất vòng 1 đưa vào vòng 2 (mặc định: 20)",
    )
    ap.add_argument(
        "--stage2-instances",
        type=int,
        default=None,
        help="Giới hạn số instance train vòng 2 (mặc định: toàn bộ train)",
    )
    ap.add_argument(
        "--val-instances",
        type=int,
        default=None,
        help="Giới hạn số instance validation (mặc định: toàn bộ val)",
    )
    ap.add_argument(
        "--jobs",
        type=int,
        default=MAX_JOBS,
        help=f"Số worker tối đa (kẹp trong 1..{MAX_JOBS}, mặc định: {MAX_JOBS})",
    )
    ap.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT, help="Giới hạn giây mỗi lần giải")
    ap.add_argument(
        "--cpu-mask",
        default=hex(LANE2_CPU_MASK),
        help=f"Mask affinity CPU (mặc định: {hex(LANE2_CPU_MASK)})",
    )
    ap.add_argument("--no-pin", action="store_true", help="Tắt ghim CPU (chỉ dùng cho kiểm thử)")
    ap.add_argument(
        "--progress-every",
        type=int,
        default=500,
        help="In tiến độ sau mỗi N lần giải (mặc định: 500)",
    )
    return ap


def main(argv=None):
    """Điểm vào chính cho CLI tinh chỉnh W2."""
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
        cpu_mask = int(str(args.cpu_mask), 0)
    except ValueError:
        print(f"Lỗi: --cpu-mask không hợp lệ: {args.cpu_mask}", file=sys.stderr)
        return 2
    if cpu_mask <= 0:
        print(f"Lỗi: --cpu-mask phải dương: {args.cpu_mask}", file=sys.stderr)
        return 2

    def log(message):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        print(f"[{ts}] {message}", flush=True)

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
                f"Đã ghim và kiểm chứng tiến trình PID={cpu_policy['pid']}: "
                f"mask={cpu_policy['affinity_mask']}, priority={cpu_policy['priority_class']}."
            )
        except Exception as exc:  # noqa: BLE001
            print(f"Lỗi ghim CPU: {exc}", file=sys.stderr)
            return 1

    try:
        train_paths = list_vrp_instances(
            os.path.join(args.instances_dir, "train"),
            limit=args.stage2_instances,
        )
        val_paths = list_vrp_instances(
            os.path.join(args.instances_dir, "val"),
            limit=args.val_instances,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Lỗi đọc danh sách instance: {exc}", file=sys.stderr)
        return 2

    def solver_fn(path, triple):
        return run_solver(
            exe=exe,
            vrp_path=path,
            triple=triple,
            timeout=args.timeout,
            expected_mask=verify_mask,
            verify_state=verify_state,
        )

    try:
        run_tuning(
            train_paths=train_paths,
            val_paths=val_paths,
            out_dir=args.out,
            run_fn=solver_fn,
            seed=args.seed,
            stage1_configs=args.stage1_configs,
            stage1_instances=args.stage1_instances,
            stage2_top_k=args.stage2_top_k,
            jobs=jobs,
            progress_every=args.progress_every,
            cpu_policy=cpu_policy,
            verify_state=verify_state,
            log_fn=log,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
