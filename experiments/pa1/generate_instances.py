#!/usr/bin/env python3
"""Bộ sinh bộ dữ liệu CVRP kiểu X (Uchoa et al. 2017 rút gọn) cho thực nghiệm PA1."""

import argparse
import csv
import math
import os
import sys

import numpy as np

COORD_MIN = 0
COORD_MAX = 1000
MIN_CUSTOMERS = 20
MAX_CUSTOMERS = 99
CLUSTER_SEEDS_MIN = 3
CLUSTER_SEEDS_MAX = 8
CLUSTER_STD = 60.0
ROUTE_SIZE_MIN = 3.0
ROUTE_SIZE_MAX = 15.0

DEPOT_MODES = ("C", "E", "R")
CUSTOMER_MODES = ("R", "C", "RC")
DEMAND_MODES = ("U1-10", "U5-10", "U1-100", "U50-100", "UNIT")
DEMAND_BOUNDS = {
    "U1-10": (1, 10),
    "U5-10": (5, 10),
    "U1-100": (1, 100),
    "U50-100": (50, 100),
}

SPLITS = ("train", "val", "test")
SPLIT_SEED_BASES = {
    "train": 100000,
    "val": 200000,
    "test": 300000,
}

MANIFEST_COLUMNS = [
    "instance",
    "split",
    "seed",
    "customers",
    "capacity",
    "total_demand",
    "k_min",
    "depot_mode",
    "customer_mode",
    "demand_mode",
    "r",
]


def split_seed(split, idx):
    """Tính seed cố định cho một instance theo tập (split) và chỉ số idx (từ 0)."""
    if split not in SPLIT_SEED_BASES:
        raise ValueError(f"Tập không hợp lệ: {split}")
    if idx < 0:
        raise ValueError(f"Chỉ số idx phải không âm: {idx}")
    return SPLIT_SEED_BASES[split] + idx


def _sample_random_point(rng):
    """Sinh một điểm tọa độ nguyên đều trong [0, 1000] x [0, 1000]."""
    x = int(rng.integers(COORD_MIN, COORD_MAX + 1))
    y = int(rng.integers(COORD_MIN, COORD_MAX + 1))
    return (x, y)


def _sample_depot(rng, depot_mode):
    """Sinh tọa độ kho (depot) theo chế độ C, E hoặc R."""
    if depot_mode == "C":
        return (500, 500)
    if depot_mode == "E":
        return (0, 0)
    if depot_mode == "R":
        return _sample_random_point(rng)
    raise ValueError(f"Chế độ depot không hợp lệ: {depot_mode}")


def _sample_unique_random_points(rng, count, used):
    """Sinh count điểm ngẫu nhiên đều không trùng các điểm đã có trong used."""
    points = []
    for _ in range(count):
        while True:
            point = _sample_random_point(rng)
            if point not in used:
                used.add(point)
                points.append(point)
                break
    return points


def _sample_unique_clustered_points(rng, count, used):
    """Sinh count điểm theo cụm (3..8 tâm cụm, nhiễu Normal(0, 60)), không trùng."""
    num_seeds = int(rng.integers(CLUSTER_SEEDS_MIN, CLUSTER_SEEDS_MAX + 1))
    seeds = [_sample_random_point(rng) for _ in range(num_seeds)]
    points = []
    for _ in range(count):
        while True:
            sx, sy = seeds[int(rng.integers(0, num_seeds))]
            dx = float(rng.normal(0.0, CLUSTER_STD))
            dy = float(rng.normal(0.0, CLUSTER_STD))
            x = int(np.clip(np.rint(sx + dx), COORD_MIN, COORD_MAX))
            y = int(np.clip(np.rint(sy + dy), COORD_MIN, COORD_MAX))
            point = (x, y)
            if point not in used:
                used.add(point)
                points.append(point)
                break
    return points


def _sample_customers(rng, n, customer_mode, depot):
    """Sinh tọa độ cho n khách hàng theo chế độ R, C hoặc RC."""
    used = {depot}
    if customer_mode == "R":
        return _sample_unique_random_points(rng, n, used)
    if customer_mode == "C":
        return _sample_unique_clustered_points(rng, n, used)
    if customer_mode == "RC":
        n_random = n // 2
        n_clustered = n - n_random
        points = _sample_unique_random_points(rng, n_random, used)
        points.extend(_sample_unique_clustered_points(rng, n_clustered, used))
        return points
    raise ValueError(f"Chế độ khách hàng không hợp lệ: {customer_mode}")


def _sample_demands(rng, n, demand_mode):
    """Sinh nhu cầu nguyên dương cho n khách hàng theo chế độ demand_mode."""
    if demand_mode == "UNIT":
        return [1] * n
    if demand_mode in DEMAND_BOUNDS:
        low, high = DEMAND_BOUNDS[demand_mode]
        return [int(v) for v in rng.integers(low, high + 1, size=n)]
    raise ValueError(f"Chế độ nhu cầu không hợp lệ: {demand_mode}")


def generate_instance(split, idx):
    """Sinh một instance CVRP hoàn chỉnh và tất định từ (split, idx)."""
    seed = split_seed(split, idx)
    rng = np.random.default_rng(seed)

    # Thứ tự rút ngẫu nhiên cố định để đảm bảo tái lập hoàn toàn.
    n = int(rng.integers(MIN_CUSTOMERS, MAX_CUSTOMERS + 1))
    depot_mode = DEPOT_MODES[int(rng.integers(0, len(DEPOT_MODES)))]
    depot = _sample_depot(rng, depot_mode)
    customer_mode = CUSTOMER_MODES[int(rng.integers(0, len(CUSTOMER_MODES)))]
    customer_coords = _sample_customers(rng, n, customer_mode, depot)
    demand_mode = DEMAND_MODES[int(rng.integers(0, len(DEMAND_MODES)))]
    customer_demands = _sample_demands(rng, n, demand_mode)
    r = float(rng.uniform(ROUTE_SIZE_MIN, ROUTE_SIZE_MAX))

    total_demand = sum(customer_demands)
    max_demand = max(customer_demands)
    capacity = max(math.ceil(r * total_demand / n), max_demand)
    assert capacity >= max_demand, f"Sức chứa {capacity} nhỏ hơn nhu cầu lớn nhất {max_demand}"

    k_min = (total_demand + capacity - 1) // capacity
    name = f"G-{split}-{idx:04d}-n{n}-k{k_min}"

    return {
        "name": name,
        "split": split,
        "idx": idx,
        "seed": seed,
        "customers": n,
        "capacity": capacity,
        "total_demand": total_demand,
        "k_min": k_min,
        "depot_mode": depot_mode,
        "customer_mode": customer_mode,
        "demand_mode": demand_mode,
        "r": r,
        "coords": [depot] + customer_coords,
        "demands": [0] + customer_demands,
    }


def format_vrp(instance):
    """Định dạng instance thành văn bản .vrp chuẩn CVRPLIB (xuống dòng LF)."""
    name = instance["name"]
    dimension = instance["customers"] + 1
    comment = (
        f"({name}, X-style synthetic, seed {instance['seed']}, "
        f"modes {instance['depot_mode']}/{instance['customer_mode']}/{instance['demand_mode']}, "
        f"No of trucks: {instance['k_min']})"
    )
    lines = [
        f"NAME : {name}",
        f"COMMENT : {comment}",
        "TYPE : CVRP",
        f"DIMENSION : {dimension}",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        f"CAPACITY : {instance['capacity']}",
        "NODE_COORD_SECTION",
    ]
    for node_id, (x, y) in enumerate(instance["coords"], start=1):
        lines.append(f"{node_id} {x} {y}")
    lines.append("DEMAND_SECTION")
    for node_id, demand in enumerate(instance["demands"], start=1):
        lines.append(f"{node_id} {demand}")
    lines.extend([
        "DEPOT_SECTION",
        "1",
        "-1",
        "EOF",
    ])
    return "\n".join(lines) + "\n"


def manifest_row(instance):
    """Tạo một dòng cho manifest.csv từ dict instance."""
    return {
        "instance": instance["name"],
        "split": instance["split"],
        "seed": instance["seed"],
        "customers": instance["customers"],
        "capacity": instance["capacity"],
        "total_demand": instance["total_demand"],
        "k_min": instance["k_min"],
        "depot_mode": instance["depot_mode"],
        "customer_mode": instance["customer_mode"],
        "demand_mode": instance["demand_mode"],
        "r": f"{instance['r']:.4f}",
    }


def generate_dataset(out_dir, counts):
    """Sinh toàn bộ các tập dữ liệu vào out_dir và ghi manifest.csv."""
    os.makedirs(out_dir, exist_ok=True)
    rows = []
    for split in SPLITS:
        count = int(counts.get(split, 0))
        if count < 0:
            raise ValueError(f"Số lượng của tập {split} phải không âm: {count}")
        if count == 0:
            continue
        split_dir = os.path.join(out_dir, split)
        os.makedirs(split_dir, exist_ok=True)
        for idx in range(count):
            inst = generate_instance(split, idx)
            vrp_path = os.path.join(split_dir, f"{inst['name']}.vrp")
            with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(format_vrp(inst))
            rows.append(manifest_row(inst))

    manifest_path = os.path.join(out_dir, "manifest.csv")
    with open(manifest_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=MANIFEST_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return rows


def build_parser():
    """Khởi tạo bộ phân tích tham số dòng lệnh."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, help="Thư mục đầu ra cho các tệp .vrp và manifest.csv")
    parser.add_argument("--train", type=int, default=500, help="Số instance tập train (mặc định: 500)")
    parser.add_argument("--val", type=int, default=100, help="Số instance tập val (mặc định: 100)")
    parser.add_argument("--test", type=int, default=200, help="Số instance tập test (mặc định: 200)")
    return parser


def main(argv=None):
    """Điểm vào chính cho CLI sinh dữ liệu."""
    args = build_parser().parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")
    if args.train < 0 or args.val < 0 or args.test < 0:
        print("Lỗi: --train, --val, --test phải không âm.", file=sys.stderr)
        return 2

    counts = {"train": args.train, "val": args.val, "test": args.test}
    rows = generate_dataset(args.out, counts)
    print(
        f"Đã sinh {len(rows)} instance vào {args.out} "
        f"(train={args.train}, val={args.val}, test={args.test})."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
