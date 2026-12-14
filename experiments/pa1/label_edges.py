#!/usr/bin/env python3
"""Gán nhãn cạnh khách-khách và chi phí tham chiếu bằng PyVRP cho các instance PA1."""

import argparse
import csv
import json
import math
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

DEFAULT_SEEDS = (1, 2, 3)
DEFAULT_SPLITS = ("train", "val", "test")
DEFAULT_AFFINITY = 0x015
MAX_JOBS = 3
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000

SUMMARY_COLUMNS = [
    "instance",
    "split",
    "customers",
    "k_min",
    "best_cost",
    "num_routes_best",
    "cost_seed1",
    "cost_seed2",
    "cost_seed3",
    "spread_pct",
    "seconds_total",
    "status",
]

_PRIORITY_NAMES = {
    0x00000040: "Idle",
    0x00004000: "BelowNormal",
    0x00000020: "Normal",
    0x00008000: "AboveNormal",
    0x00000080: "High",
    0x00000100: "Realtime",
}


def parse_vrp(path):
    """Đọc tệp .vrp chuẩn EUC_2D; trả về (capacity, coords, demands) với depot ở chỉ số 0."""
    capacity = None
    coord_order = []
    coords_by_id = {}
    demands_by_id = {}
    depots = []
    section = None

    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line == "EOF":
                continue
            if line.endswith("SECTION"):
                section = line
                continue
            if section is None:
                match = re.match(r"CAPACITY\s*:\s*(\d+)", line)
                if match:
                    capacity = int(match.group(1))
                continue
            if section == "NODE_COORD_SECTION":
                parts = line.split()
                node_id = int(parts[0])
                coord_order.append(node_id)
                coords_by_id[node_id] = (float(parts[1]), float(parts[2]))
            elif section == "DEMAND_SECTION":
                parts = line.split()
                demands_by_id[int(parts[0])] = int(parts[1])
            elif section == "DEPOT_SECTION":
                val = int(line.split()[0])
                if val == -1:
                    section = None
                else:
                    depots.append(val)

    if capacity is None or capacity <= 0:
        raise ValueError(f"CAPACITY không hợp lệ trong {path}")
    if len(depots) != 1:
        raise ValueError(f"Cần đúng 1 depot trong {path}, gặp {len(depots)}")
    depot_id = depots[0]
    if depot_id not in coords_by_id:
        raise ValueError(f"Depot {depot_id} không có tọa độ trong {path}")

    # Chỉ số nội bộ: depot là 0, khách hàng là 1..n theo đúng thứ tự trong tệp.
    ordered_ids = [depot_id] + [nid for nid in coord_order if nid != depot_id]
    coords = [coords_by_id[nid] for nid in ordered_ids]
    demands = [demands_by_id[nid] for nid in ordered_ids]
    if demands[0] != 0:
        raise ValueError(f"Nhu cầu tại depot phải bằng 0 trong {path}")
    return capacity, coords, demands


def edge_distance(a, b):
    """Khoảng cách EUC_2D làm tròn theo từng cạnh (khớp std::llround(std::hypot))."""
    return int(math.hypot(a[0] - b[0], a[1] - b[1]) + 0.5)


def build_distance_matrix(coords):
    """Dựng ma trận khoảng cách nguyên đối xứng (n+1) x (n+1)."""
    size = len(coords)
    dist = [[0] * size for _ in range(size)]
    for i in range(size):
        ci = coords[i]
        row_i = dist[i]
        for j in range(i + 1, size):
            d = edge_distance(ci, coords[j])
            row_i[j] = d
            dist[j][i] = d
    return dist


def recompute_solution_cost(routes, dist_matrix):
    """Tính lại tổng quãng đường từ danh sách tuyến khách hàng (chỉ số nội bộ 1..n)."""
    total = 0
    for route in routes:
        if not route:
            continue
        prev = 0
        for customer in route:
            total += dist_matrix[prev][customer]
            prev = customer
        total += dist_matrix[prev][0]
    return total


def validate_solution(routes, demands, capacity, dist_matrix, expected_cost):
    """Kiểm tra toàn bộ bất biến CVRP và đối chiếu chi phí tính lại với PyVRP."""
    num_customers = len(demands) - 1
    visited = []
    for route_idx, route in enumerate(routes):
        if not route:
            return False, 0, f"tuyến rỗng tại chỉ số {route_idx}"
        load = 0
        for customer in route:
            if not isinstance(customer, int) or customer < 1 or customer > num_customers:
                return False, 0, f"chỉ số khách hàng không hợp lệ: {customer}"
            load += demands[customer]
            visited.append(customer)
        if load > capacity:
            return False, 0, f"tuyến {route_idx} vượt tải ({load} > {capacity})"

    if len(visited) != num_customers or sorted(visited) != list(range(1, num_customers + 1)):
        return False, 0, "không phủ đúng mỗi khách hàng một lần"

    recomputed = recompute_solution_cost(routes, dist_matrix)
    if recomputed != expected_cost:
        return False, recomputed, f"lệch chi phí: tính lại={recomputed}, pyvrp={expected_cost}"
    return True, recomputed, ""


def compute_edge_frequencies(seed_routes_list):
    """Tính tần suất [i, j, freq] cho mọi cặp khách hàng (1 <= i < j <= n) kề nhau trong tuyến."""
    num_seeds = len(seed_routes_list)
    if num_seeds == 0:
        return []

    counts = {}
    for routes in seed_routes_list:
        # Mỗi seed đóng góp tối đa 1 cho mỗi cạnh vô hướng (i, j).
        seen_in_seed = set()
        for route in routes:
            for u, v in zip(route, route[1:]):
                edge = (u, v) if u < v else (v, u)
                seen_in_seed.add(edge)
        for edge in seen_in_seed:
            counts[edge] = counts.get(edge, 0) + 1

    return [
        [i, j, count / num_seeds]
        for (i, j), count in sorted(counts.items())
        if count > 0
    ]


def runtime_limit_seconds(num_customers):
    """Thời gian tối đa mỗi lần chạy PyVRP: 2 + 0.05 * n giây."""
    return 2.0 + 0.05 * num_customers


def solve_with_pyvrp(vrp_path, seeds, seconds=None):
    """Giải một instance với nhiều seed bằng PyVRP và kiểm chứng từng nghiệm."""
    import pyvrp
    from pyvrp.stop import MaxRuntime

    t0 = time.perf_counter()
    capacity, coords, demands = parse_vrp(vrp_path)
    num_customers = len(coords) - 1
    dist_matrix = build_distance_matrix(coords)
    run_seconds = runtime_limit_seconds(num_customers) if seconds is None else float(seconds)

    model = pyvrp.read(vrp_path, round_func="round")
    if model.num_depots != 1:
        raise ValueError(f"Cần đúng 1 depot trong PyVRP, gặp {model.num_depots}")
    if model.num_clients != num_customers:
        raise ValueError(
            f"Lệch số khách giữa parser ({num_customers}) và PyVRP ({model.num_clients})"
        )
    if model.num_vehicles < num_customers:
        raise ValueError(
            f"Đội xe không đủ vô hạn: {model.num_vehicles} < {num_customers}"
        )

    costs = []
    feasibles = []
    all_routes = []
    errors = []

    for seed in seeds:
        res = pyvrp.solve(
            model,
            stop=MaxRuntime(run_seconds),
            seed=int(seed),
            display=False,
        )
        sol = res.best
        routes = [
            [v.idx + model.num_depots for v in route.schedule() if v.is_client()]
            for route in sol.routes()
        ]
        pyvrp_cost = int(sol.distance())
        pyvrp_feasible = bool(sol.is_feasible())
        valid, recomputed, err = validate_solution(
            routes, demands, capacity, dist_matrix, pyvrp_cost
        )
        seed_ok = pyvrp_feasible and valid
        costs.append(recomputed if valid else pyvrp_cost)
        feasibles.append(seed_ok)
        all_routes.append(routes)
        if not seed_ok:
            reason = err if not valid else "nghiệm PyVRP không khả thi"
            errors.append(f"seed={seed}: {reason}")

    elapsed = time.perf_counter() - t0
    if errors:
        return {
            "status": "error",
            "message": "; ".join(errors),
            "customers": num_customers,
            "seeds": [int(s) for s in seeds],
            "seconds": run_seconds,
            "costs": costs,
            "feasible": feasibles,
            "seconds_total": elapsed,
        }

    best_idx = min(range(len(costs)), key=lambda idx: costs[idx])
    edges = compute_edge_frequencies(all_routes)
    return {
        "status": "ok",
        "customers": num_customers,
        "seeds": [int(s) for s in seeds],
        "seconds": run_seconds,
        "costs": costs,
        "feasible": feasibles,
        "best_cost": costs[best_idx],
        "best_seed": int(seeds[best_idx]),
        "best_routes": all_routes[best_idx],
        "edges": edges,
        "seconds_total": elapsed,
    }


def build_instance_payload(instance_name, split, k_min, result):
    """Tạo dict JSON lưu cho từng instance."""
    return {
        "instance": instance_name,
        "split": split,
        "customers": result["customers"],
        "k_min": k_min,
        "seeds": result["seeds"],
        "seconds": result["seconds"],
        "costs": result["costs"],
        "feasible": result["feasible"],
        "best_cost": result["best_cost"],
        "best_seed": result["best_seed"],
        "best_routes": result["best_routes"],
        "edges": result["edges"],
    }


def write_instance_json(path, payload):
    """Ghi tệp JSON theo kiểu nguyên tử (tệp tạm cùng thư mục rồi đổi tên) với kết thúc dòng LF."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, separators=(",", ":"))
        f.write("\n")
    os.replace(tmp_path, path)


def read_instance_json(path):
    """Đọc lại tệp JSON nhãn cạnh của một instance."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_spread_pct(costs):
    """Tính độ lệch tương đối (max - min) / min * 100 giữa các seed."""
    if not costs:
        return ""
    min_cost = min(costs)
    if min_cost <= 0:
        return ""
    max_cost = max(costs)
    return round((max_cost - min_cost) / min_cost * 100.0, 4)


def make_summary_row(instance_name, split, customers, k_min, result):
    """Tạo một dòng tương ứng với SUMMARY_COLUMNS cho tệp summary.csv."""
    costs = result.get("costs") or []
    ok = result.get("status") == "ok"
    best_routes = result.get("best_routes") if ok else None
    return {
        "instance": instance_name,
        "split": split,
        "customers": customers if customers is not None else result.get("customers", ""),
        "k_min": "" if k_min is None else k_min,
        "best_cost": result["best_cost"] if ok else "",
        "num_routes_best": len(best_routes) if best_routes is not None else "",
        "cost_seed1": costs[0] if len(costs) >= 1 else "",
        "cost_seed2": costs[1] if len(costs) >= 2 else "",
        "cost_seed3": costs[2] if len(costs) >= 3 else "",
        "spread_pct": compute_spread_pct(costs) if ok else "",
        "seconds_total": round(float(result.get("seconds_total", 0.0)), 3),
        "status": result.get("status", "error"),
    }


def read_summary_rows(path):
    """Đọc toàn bộ các dòng hiện có từ summary.csv; trả về rỗng nếu chưa có tệp."""
    if not os.path.isfile(path):
        return []
    with open(path, "r", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def effective_rows(rows):
    """Dòng sau cùng của mỗi khóa (split, instance) là dòng có hiệu lực."""
    eff = {}
    for row in rows:
        eff[(row["split"], row["instance"])] = row
    return eff


def done_keys(rows):
    """Tập khóa (split, instance) đã hoàn tất với status == 'ok'."""
    return {key for key, row in effective_rows(rows).items() if row.get("status") == "ok"}


def discover_instances(instances_dir, splits, limit=None):
    """Tìm danh sách instance theo thứ tự split, ưu tiên đọc từ manifest.csv nếu có."""
    root = Path(instances_dir)
    manifest_path = root / "manifest.csv"
    split_list = list(splits)
    entries = []

    if manifest_path.is_file():
        by_split = {s: [] for s in split_list}
        with open(manifest_path, "r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                split = row["split"]
                if split not in by_split:
                    continue
                name = row["instance"]
                vrp_path = root / split / f"{name}.vrp"
                if not vrp_path.is_file():
                    raise FileNotFoundError(f"Không thấy tệp .vrp trong manifest: {vrp_path}")
                by_split[split].append({
                    "instance": name,
                    "split": split,
                    "customers": int(row["customers"]),
                    "k_min": int(row["k_min"]),
                    "path": str(vrp_path),
                })
        for split in split_list:
            entries.extend(by_split[split])
    else:
        for split in split_list:
            split_dir = root / split
            if not split_dir.is_dir():
                continue
            for vrp_path in sorted(split_dir.glob("*.vrp")):
                capacity, coords, demands = parse_vrp(vrp_path)
                n = len(coords) - 1
                total_demand = sum(demands[1:])
                k_min = (total_demand + capacity - 1) // capacity
                entries.append({
                    "instance": vrp_path.stem,
                    "split": split,
                    "customers": n,
                    "k_min": k_min,
                    "path": str(vrp_path),
                })

    if limit is not None:
        entries = entries[:limit]
    return entries


def configure_process_limits(affinity_mask):
    """Ghim CPU theo affinity_mask và hạ ưu tiên BelowNormal cho tiến trình hiện tại, rồi xác minh."""
    # Giữ mỗi worker chạy đơn luồng trong các thư viện số.
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[var] = "1"

    pid = os.getpid()
    info = {
        "pid": pid,
        "affinity": "unset",
        "priority": "unknown",
        "priority_code": "",
    }

    if os.name == "nt":
        import ctypes

        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = ctypes.c_void_p
        k32.SetProcessAffinityMask.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
        k32.GetProcessAffinityMask.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_size_t),
            ctypes.POINTER(ctypes.c_size_t),
        ]
        k32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k32.GetPriorityClass.argtypes = [ctypes.c_void_p]
        k32.GetPriorityClass.restype = ctypes.c_uint32

        handle = k32.GetCurrentProcess()
        if affinity_mask:
            if not k32.SetProcessAffinityMask(handle, affinity_mask):
                raise OSError(f"SetProcessAffinityMask(0x{affinity_mask:x}) thất bại cho PID {pid}")
        if not k32.SetPriorityClass(handle, BELOW_NORMAL_PRIORITY_CLASS):
            raise OSError(f"SetPriorityClass(BelowNormal) thất bại cho PID {pid}")

        proc_mask = ctypes.c_size_t()
        sys_mask = ctypes.c_size_t()
        if k32.GetProcessAffinityMask(handle, ctypes.byref(proc_mask), ctypes.byref(sys_mask)):
            info["affinity"] = f"0x{proc_mask.value:03x}"
        prio = int(k32.GetPriorityClass(handle))
        info["priority"] = _PRIORITY_NAMES.get(prio, f"0x{prio:x}")
        info["priority_code"] = f"0x{prio:x}"
    elif hasattr(os, "sched_setaffinity"):
        if affinity_mask:
            cpus = {bit for bit in range(256) if (affinity_mask >> bit) & 1}
            os.sched_setaffinity(0, cpus)
        try:
            os.nice(5)
        except OSError:
            pass
        actual = os.sched_getaffinity(0)
        actual_mask = 0
        for cpu in actual:
            actual_mask |= 1 << cpu
        info["affinity"] = f"0x{actual_mask:03x}"
        info["priority"] = "BelowNormal(nice)"
    return info


def _worker_init(affinity_mask):
    """Khởi tạo worker trong ProcessPoolExecutor: đặt và in xác minh affinity/priority một lần."""
    info = configure_process_limits(affinity_mask)
    print(
        f"[worker pid={info['pid']}] affinity={info['affinity']} "
        f"priority={info['priority']} ({info['priority_code']})",
        flush=True,
    )


def _solve_task(item, seeds, out_dir):
    """Hàm thực thi trên worker cho một instance: giải PyVRP và ghi tệp JSON nếu thành công."""
    try:
        result = solve_with_pyvrp(item["path"], seeds)
    except Exception as exc:  # noqa: BLE001
        result = {
            "status": "error",
            "message": str(exc),
            "customers": item["customers"],
            "seeds": [int(s) for s in seeds],
            "costs": [],
            "feasible": [],
            "seconds_total": 0.0,
        }

    if result["status"] == "ok":
        payload = build_instance_payload(
            item["instance"], item["split"], item["k_min"], result
        )
        json_path = os.path.join(out_dir, item["split"], f"{item['instance']}.json")
        write_instance_json(json_path, payload)
    return item, result


def run_labelling(entries, out_dir, seeds, jobs, affinity_mask, solve_fn=None):
    """Chạy gán nhãn song song với resume và ghi summary.csv ngay sau mỗi instance."""
    os.makedirs(out_dir, exist_ok=True)
    summary_path = os.path.join(out_dir, "summary.csv")
    done = done_keys(read_summary_rows(summary_path))

    pending = []
    skipped = 0
    for item in entries:
        if (item["split"], item["instance"]) in done:
            skipped += 1
        else:
            pending.append(item)

    if not pending:
        return 0, 0, skipped

    ok = 0
    bad = 0
    total_pending = len(pending)
    start_wall = time.perf_counter()
    new_file = not os.path.isfile(summary_path) or os.path.getsize(summary_path) == 0

    with open(summary_path, "a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SUMMARY_COLUMNS, lineterminator="\n")
        if new_file:
            writer.writeheader()
            f.flush()

        def handle_result(item, result):
            nonlocal ok, bad
            row = make_summary_row(
                item["instance"], item["split"], item["customers"], item["k_min"], result
            )
            writer.writerow(row)
            f.flush()
            finished = ok + bad + 1
            elapsed = time.perf_counter() - start_wall
            if result["status"] == "ok":
                ok += 1
                print(
                    f"[{finished}/{total_pending}] ok {item['split']}/{item['instance']} "
                    f"n={item['customers']} best={row['best_cost']} "
                    f"routes={row['num_routes_best']} spread={row['spread_pct']}% "
                    f"t={row['seconds_total']}s wall={elapsed:.1f}s",
                    flush=True,
                )
            else:
                bad += 1
                print(
                    f"[{finished}/{total_pending}] ERROR {item['split']}/{item['instance']}: "
                    f"{result.get('message', '')}",
                    file=sys.stderr,
                    flush=True,
                )

        if solve_fn is not None or jobs == 1:
            # Chạy tuần tự trong cùng tiến trình (tiện cho --jobs 1 và unit test có mock solve_fn).
            fn = solve_fn if solve_fn is not None else solve_with_pyvrp
            for item in pending:
                try:
                    result = fn(item["path"], seeds)
                except Exception as exc:  # noqa: BLE001
                    result = {
                        "status": "error",
                        "message": str(exc),
                        "customers": item["customers"],
                        "seeds": [int(s) for s in seeds],
                        "costs": [],
                        "feasible": [],
                        "seconds_total": 0.0,
                    }
                if result["status"] == "ok":
                    payload = build_instance_payload(
                        item["instance"], item["split"], item["k_min"], result
                    )
                    json_path = os.path.join(out_dir, item["split"], f"{item['instance']}.json")
                    write_instance_json(json_path, payload)
                handle_result(item, result)
        else:
            with ProcessPoolExecutor(
                max_workers=jobs,
                initializer=_worker_init,
                initargs=(affinity_mask,),
            ) as executor:
                futures = {
                    executor.submit(_solve_task, item, list(seeds), out_dir): item
                    for item in pending
                }
                for future in as_completed(futures):
                    item = futures[future]
                    try:
                        done_item, result = future.result()
                    except Exception as exc:  # noqa: BLE001
                        done_item = item
                        result = {
                            "status": "error",
                            "message": str(exc),
                            "customers": item["customers"],
                            "seeds": [int(s) for s in seeds],
                            "costs": [],
                            "feasible": [],
                            "seconds_total": 0.0,
                        }
                    handle_result(done_item, result)

    return ok, bad, skipped


def parse_affinity(value):
    """Phân tích chuỗi mặt nạ CPU (hỗ trợ thập lục phân như 0x015 hoặc thập phân)."""
    mask = int(value, 0)
    if mask < 0:
        raise argparse.ArgumentTypeError("affinity phải không âm")
    return mask


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instances", required=True, help="Thư mục chứa các tập instance và manifest.csv")
    parser.add_argument("--out", required=True, help="Thư mục đầu ra cho các tệp JSON và summary.csv")
    parser.add_argument(
        "--seeds",
        nargs="+",
        type=int,
        default=list(DEFAULT_SEEDS),
        help="Danh sách seed cho PyVRP (mặc định: 1 2 3)",
    )
    parser.add_argument(
        "--jobs",
        type=int,
        default=MAX_JOBS,
        help=f"Số tiến trình song song tối đa (mặc định và giới hạn trên: {MAX_JOBS})",
    )
    parser.add_argument(
        "--affinity",
        type=parse_affinity,
        default=DEFAULT_AFFINITY,
        help="Mặt nạ CPU cho tiến trình (mặc định: 0x015; đặt 0 để bỏ qua)",
    )
    parser.add_argument(
        "--splits",
        nargs="+",
        default=list(DEFAULT_SPLITS),
        help="Các tập cần chạy (mặc định: train val test)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Giới hạn tổng số instance xử lý (dùng để kiểm tra nhanh)",
    )
    return parser


def main(argv=None):
    """Điểm vào chính cho CLI gán nhãn cạnh bằng PyVRP."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")

    if args.limit is not None and args.limit < 0:
        print("Lỗi: --limit phải không âm.", file=sys.stderr)
        return 2
    if not args.seeds:
        print("Lỗi: cần ít nhất một seed.", file=sys.stderr)
        return 2

    jobs = max(1, min(args.jobs, MAX_JOBS))
    parent_info = configure_process_limits(args.affinity)
    print(
        f"[parent pid={parent_info['pid']}] affinity={parent_info['affinity']} "
        f"priority={parent_info['priority']} ({parent_info['priority_code']}) "
        f"jobs={jobs} seeds={args.seeds} splits={args.splits}",
        flush=True,
    )

    entries = discover_instances(args.instances, args.splits, limit=args.limit)
    if not entries:
        print("Không tìm thấy instance nào khớp yêu cầu.", file=sys.stderr)
        return 2

    ok, bad, skipped = run_labelling(
        entries=entries,
        out_dir=args.out,
        seeds=args.seeds,
        jobs=jobs,
        affinity_mask=args.affinity,
    )
    print(f"Hoàn tất: ok={ok} lỗi={bad} bỏ qua={skipped}", flush=True)
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
