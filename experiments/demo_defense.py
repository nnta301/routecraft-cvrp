#!/usr/bin/env python3
"""Script demo nhanh cho buổi bảo vệ Project 1 (RouteCraft CVRP).

Chạy trực tiếp executable C++17 (Release) để đối chiếu NN, W0, W2,
danh mục tĩnh k = 10 đã khóa trên train và W1-grid (8.820 bộ) trên các
instance CVRPLIB kèm xác nhận validator độc lập.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_INSTANCES: tuple[Path, ...] = (
    REPO_ROOT / "data" / "benchmarks" / "cvrplib" / "A" / "A-n32-k5.vrp",
    REPO_ROOT / "data" / "benchmarks" / "cvrplib" / "P" / "P-n50-k8.vrp",
)
DEFAULT_BKS_CSV = REPO_ROOT / "data" / "benchmarks" / "cvrplib" / "bks.csv"

W2_PARAMS = (1.169, 0.165, 1.141)

# 10 cấu hình danh mục tĩnh đã khóa trên tập train sinh (rank 1..10).
PORTFOLIO_K10: tuple[tuple[int, float, float, float], ...] = (
    (1, 1.0, 0.0, 0.0),
    (2, 1.5, 0.4, 0.0),
    (3, 1.4, 0.0, 1.3),
    (4, 1.1, 0.2, 0.8),
    (5, 1.9, 0.9, 1.9),
    (6, 0.8, 0.0, 0.1),
    (7, 2.0, 0.7, 1.6),
    (8, 0.5, 0.2, 1.3),
    (9, 1.1, 0.0, 0.0),
    (10, 1.2, 0.7, 0.6),
)


def configure_utf8_io() -> None:
    """Bảo đảm xuất UTF-8 an toàn trên Windows ngay cả khi redirect stdout."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except OSError:
                pass


def build_subprocess_env() -> dict[str, str]:
    """Bổ sung đường dẫn runtime MinGW cục bộ (nếu có) để tránh thiếu DLL."""
    env = os.environ.copy()
    if sys.platform == "win32":
        mingw_bin = Path(r"C:\msys64\ucrt64\bin")
        if mingw_bin.is_dir():
            path_val = env.get("PATH", "")
            if str(mingw_bin).lower() not in path_val.lower():
                env["PATH"] = f"{mingw_bin};{path_val}"
    return env


def resolve_solver_exe(explicit: str | None) -> Path:
    """Tìm executable routecraft (ưu tiên Release, dự phòng Debug)."""
    if explicit:
        path = Path(explicit).resolve()
        if not path.is_file():
            raise FileNotFoundError(f"Không tìm thấy executable: {path}")
        return path

    candidates = (
        REPO_ROOT / "build" / "Release" / "bin" / "Release" / "routecraft.exe",
        REPO_ROOT / "build" / "Release" / "bin" / "Release" / "routecraft",
        REPO_ROOT / "build" / "Debug" / "bin" / "Debug" / "routecraft.exe",
        REPO_ROOT / "build" / "Debug" / "bin" / "Debug" / "routecraft",
    )
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        "Chưa tìm thấy build/Release/bin/Release/routecraft.exe. "
        "Hãy build bằng: cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release && cmake --build build/Release"
    )


def load_bks_map(bks_csv: Path) -> dict[str, tuple[int, int]]:
    """Đọc bảng BKS CVRPLIB (tên instance -> (bks, k))."""
    result: dict[str, tuple[int, int]] = {}
    if not bks_csv.is_file():
        return result
    with bks_csv.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            result[row["instance"]] = (int(row["bks"]), int(row["k"]))
    return result


def run_solver_json(
    exe: Path,
    instance: Path,
    method: str,
    extra_args: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> dict:
    """Gọi routecraft solve --format json và trả về đối tượng JSON đã qua validator."""
    cmd = [
        str(exe),
        "solve",
        "--input",
        str(instance),
        "--method",
        method,
        "--format",
        "json",
    ]
    if extra_args:
        cmd.extend(extra_args)

    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"Solver thất bại (mã {proc.returncode}) với lệnh {' '.join(cmd)}:\n{proc.stderr.strip()}"
        )
    return json.loads(proc.stdout)


def run_solver_txt(
    exe: Path,
    instance: Path,
    method: str,
    extra_args: list[str] | None = None,
    env: dict[str, str] | None = None,
) -> str:
    """Gọi routecraft solve --format txt để in chi tiết các tuyến nghiệm."""
    cmd = [
        str(exe),
        "solve",
        "--input",
        str(instance),
        "--method",
        method,
        "--format",
        "txt",
    ]
    if extra_args:
        cmd.extend(extra_args)
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Solver thất bại (mã {proc.returncode}):\n{proc.stderr.strip()}")
    return proc.stdout.strip()


def format_gap(distance: int, bks: int | None) -> str:
    if bks is None:
        return "n/a"
    gap = (distance - bks) / bks * 100.0
    return f"{gap:+.2f}%"


def format_feasible(res: dict) -> str:
    return "OK" if res.get("feasible") is True else "FAIL"


def demo_instance(
    exe: Path,
    instance: Path,
    bks_map: dict[str, tuple[int, int]],
    show_routes: bool,
    env: dict[str, str],
) -> None:
    name = instance.stem
    bks_info = bks_map.get(name)
    bks = bks_info[0] if bks_info else None
    k_ref = bks_info[1] if bks_info else None

    print("=" * 84)
    header = f"DEMO ROUTECRAFT CVRP | Instance: {name}"
    if bks is not None and k_ref is not None:
        header += f" | BKS (k={k_ref}) = {bks}"
    print(header)
    print(f"Executable: {exe.relative_to(REPO_ROOT) if exe.is_relative_to(REPO_ROOT) else exe}")
    print("=" * 84)

    rows: list[tuple[str, int, int, str, str, float, str]] = []

    # 1. Nearest Neighbor
    res_nn = run_solver_json(exe, instance, "nn", env=env)
    rows.append((
        "NN (Nearest Neighbor)",
        int(res_nn["total_distance"]),
        len(res_nn["routes"]),
        format_gap(int(res_nn["total_distance"]), bks),
        format_feasible(res_nn),
        float(res_nn["timings_ms"]["construct"]),
        "1 lượt",
    ))

    # 2. W0 (Clarke-Wright cổ điển)
    res_w0 = run_solver_json(
        exe, instance, "cw", ["--lambda", "1", "--mu", "0", "--nu", "0"], env=env
    )
    rows.append((
        "W0 (CW cổ điển)",
        int(res_w0["total_distance"]),
        len(res_w0["routes"]),
        format_gap(int(res_w0["total_distance"]), bks),
        format_feasible(res_w0),
        float(res_w0["timings_ms"]["construct"]),
        "(1.0, 0.0, 0.0)",
    ))

    # 3. W2 (CW ba tham số tune toàn cục trên train)
    l2, m2, n2 = W2_PARAMS
    res_w2 = run_solver_json(
        exe,
        instance,
        "cw",
        ["--lambda", f"{l2}", "--mu", f"{m2}", "--nu", f"{n2}"],
        env=env,
    )
    rows.append((
        "W2 (CW tune toàn cục)",
        int(res_w2["total_distance"]),
        len(res_w2["routes"]),
        format_gap(int(res_w2["total_distance"]), bks),
        format_feasible(res_w2),
        float(res_w2["timings_ms"]["construct"]),
        f"({l2}, {m2}, {n2})",
    ))

    # 4. Portfolio k = 10 (tĩnh tham lam đã khóa trên train)
    best_key: tuple[int, int, int] | None = None
    best_cfg: tuple[int, float, float, float] | None = None
    best_res: dict | None = None
    total_port_ms = 0.0
    all_port_feasible = True
    for rank, lam, mu, nu in PORTFOLIO_K10:
        res_i = run_solver_json(
            exe,
            instance,
            "cw",
            ["--lambda", f"{lam}", "--mu", f"{mu}", "--nu", f"{nu}"],
            env=env,
        )
        all_port_feasible = all_port_feasible and (res_i.get("feasible") is True)
        total_port_ms += float(res_i["timings_ms"]["construct"])
        key = (int(res_i["total_distance"]), len(res_i["routes"]), rank)
        if best_key is None or key < best_key:
            best_key = key
            best_cfg = (rank, lam, mu, nu)
            best_res = res_i

    assert best_cfg is not None and best_res is not None
    b_rank, b_lam, b_mu, b_nu = best_cfg
    rows.append((
        "Portfolio k = 10",
        int(best_res["total_distance"]),
        len(best_res["routes"]),
        format_gap(int(best_res["total_distance"]), bks),
        "OK" if all_port_feasible else "FAIL",
        total_port_ms,
        f"rank {b_rank}: ({b_lam}, {b_mu}, {b_nu})",
    ))

    # 5. W1-grid (oracle 8.820 bộ trong 1 tiến trình)
    res_grid = run_solver_json(exe, instance, "cw-grid", env=env)
    grid_note = "8.820 bộ"
    params = res_grid.get("parameters")
    if isinstance(params, dict) and {"lambda", "mu", "nu"} <= params.keys():
        grid_note = (
            f"8.820 bộ -> ({params['lambda']:.1f}, {params['mu']:.1f}, {params['nu']:.1f})"
        )
    rows.append((
        "W1-grid (oracle)",
        int(res_grid["total_distance"]),
        len(res_grid["routes"]),
        format_gap(int(res_grid["total_distance"]), bks),
        format_feasible(res_grid),
        float(res_grid["timings_ms"]["construct"]),
        grid_note,
    ))

    print(
        f"{'Phương pháp':<23} | {'Quãng đường':>11} | {'Tuyến':>5} | {'Gap BKS':>8} | "
        f"{'Val':>4} | {'TG (ms)':>8} | Ghi chú"
    )
    print("-" * 84)
    for label, dist, routes, gap_str, valid, ms, note in rows:
        print(
            f"{label:<23} | {dist:>11d} | {routes:>5d} | {gap_str:>8} | "
            f"{valid:>4} | {ms:>8.3f} | {note}"
        )
    print("-" * 84)
    print("Ghi chú: Trường Val đọc trực tiếp từ kết quả validator độc lập (JSON feasible).")
    print("Lưu ý: W4 không chạy trên A/B/P: Cổng 1 không đạt, dừng theo giao thức.")

    if show_routes:
        print(f"\nChi tiết tuyến nghiệm tốt nhất của Portfolio k = 10 (rank {b_rank}):")
        txt = run_solver_txt(
            exe,
            instance,
            "cw",
            ["--lambda", f"{b_lam}", "--mu", f"{b_mu}", "--nu", f"{b_nu}"],
            env=env,
        )
        print(txt)


def main() -> int:
    configure_utf8_io()
    parser = argparse.ArgumentParser(
        description="Demo live RouteCraft CVRP cho buổi bảo vệ Project 1."
    )
    parser.add_argument(
        "--instance",
        type=str,
        nargs="+",
        default=None,
        help=(
            "Một hoặc nhiều tệp .vrp (mặc định chạy cặp A-n32-k5 và P-n50-k8 "
            "trong data/benchmarks/cvrplib/)."
        ),
    )
    parser.add_argument(
        "--exe",
        type=str,
        default=None,
        help="Đường dẫn tới routecraft.exe (mặc định tự tìm bản Release).",
    )
    parser.add_argument(
        "--no-routes",
        action="store_true",
        help="Chỉ in bảng tổng hợp, không in danh sách từng tuyến.",
    )
    args = parser.parse_args()

    exe = resolve_solver_exe(args.exe)
    instances = (
        tuple(Path(p).resolve() for p in args.instance)
        if args.instance
        else DEFAULT_INSTANCES
    )
    for inst in instances:
        if not inst.is_file():
            print(f"Lỗi: Không tìm thấy tệp instance: {inst}", file=sys.stderr)
            return 2

    bks_map = load_bks_map(DEFAULT_BKS_CSV)
    env = build_subprocess_env()
    for idx, inst in enumerate(instances):
        if idx > 0:
            print()
        # Khi chạy nhiều instance mặc định, chỉ in chi tiết tuyến cho instance cuối để gọn màn hình.
        show_routes = (not args.no_routes) and (idx == len(instances) - 1)
        demo_instance(exe, inst, bks_map, show_routes=show_routes, env=env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
