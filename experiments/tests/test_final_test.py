"""Kiểm thử đơn vị cho experiments/pa1/final_test.py."""

import csv
import json
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.neighbors import KNeighborsRegressor

PA1_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "pa1"))
if PA1_DIR not in sys.path:
    sys.path.insert(0, PA1_DIR)

import evaluate as ev  # noqa: E402
import features as feat  # noqa: E402
import final_test as ft  # noqa: E402
import portfolio as port  # noqa: E402


def _make_vrp_text(name, n_customers, seed):
    """Sinh nội dung .vrp hợp lệ tối giản để kiểm thử tổng hợp."""
    rng = np.random.default_rng(seed)
    lines = [
        f"NAME : {name}",
        "TYPE : CVRP",
        f"DIMENSION : {n_customers + 1}",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        "CAPACITY : 30",
        "NODE_COORD_SECTION",
        "1 50 50",
    ]
    for i in range(2, n_customers + 2):
        x = int(rng.integers(0, 101))
        y = int(rng.integers(0, 101))
        lines.append(f"{i} {x} {y}")
    lines.append("DEMAND_SECTION")
    lines.append("1 0")
    for i in range(2, n_customers + 2):
        q = int(rng.integers(1, 10))
        lines.append(f"{i} {q}")
    lines.extend(["DEPOT_SECTION", "1", "-1", "EOF"])
    return "\n".join(lines) + "\n"


class TestBestOfKAndCrossCheck(unittest.TestCase):
    """Kiểm thử chọn best-of-k có phá hòa và đối chiếu matrix.npz."""

    def test_select_best_of_k_tie_breaks(self):
        cands = [
            {"rank_idx": 0, "col_idx": 10, "total_distance": 500.0, "num_routes": 6},
            {"rank_idx": 1, "col_idx": 20, "total_distance": 490.0, "num_routes": 6},
            {"rank_idx": 2, "col_idx": 30, "total_distance": 490.0, "num_routes": 5},
            {"rank_idx": 3, "col_idx": 40, "total_distance": 490.0, "num_routes": 5},
        ]
        chosen = ft.select_best_of_k(cands)
        # Hòa quãng đường 490 -> chọn ít tuyến hơn (5), hòa số tuyến -> chọn rank_idx nhỏ hơn (2).
        self.assertEqual(chosen["col_idx"], 30)
        self.assertEqual(chosen["num_routes"], 5)
        self.assertEqual(chosen["rank_idx"], 2)

        with self.assertRaises(ValueError):
            ft.select_best_of_k([])

    def test_cross_check_against_matrix_exact_and_mismatches(self):
        cost = np.array([[100, 95, 92], [200, 198, 190]], dtype=np.int64)
        routes = np.array([[4, 4, 3], [7, 6, 6]], dtype=np.int16)
        inst_to_row = {"I0": 0, "I1": 1}

        obs_ok = [
            {"instance": "I0", "col_idx": 0, "config_id": "c0", "total_distance": 100.0, "num_routes": 4},
            {"instance": "I0", "col_idx": 2, "config_id": "c2", "total_distance": 92.0, "num_routes": 3},
            {"instance": "I1", "col_idx": 1, "config_id": "c1", "total_distance": 198.0, "num_routes": 6},
        ]
        res_ok = ft.cross_check_against_matrix(obs_ok, cost, routes, inst_to_row)
        self.assertEqual(res_ok["checked"], 3)
        self.assertEqual(res_ok["distance_mismatches"], 0)
        self.assertEqual(res_ok["route_mismatches"], 0)

        obs_bad = list(obs_ok) + [
            {"instance": "I1", "col_idx": 2, "config_id": "c2", "total_distance": 191.0, "num_routes": 7}
        ]
        res_bad = ft.cross_check_against_matrix(obs_bad, cost, routes, inst_to_row)
        self.assertEqual(res_bad["checked"], 4)
        self.assertEqual(res_bad["distance_mismatches"], 1)
        self.assertEqual(res_bad["route_mismatches"], 1)
        self.assertEqual(res_bad["distance_mismatch_samples"][0]["diff"], 1)


class TestStatisticsWiring(unittest.TestCase):
    """Kiểm thử thống kê cặp, Holm riêng theo nhóm W2/W0, gap closed và bảng phân tách."""

    def test_statistics_holm_gap_closed_and_breakdowns(self):
        insts = [f"T{i:02d}" for i in range(6)]
        manifest = {
            "T00": {"customers": 25, "depot_mode": "C", "customer_mode": "C", "demand_mode": "U", "r": 5.0},
            "T01": {"customers": 40, "depot_mode": "E", "customer_mode": "R", "demand_mode": "U", "r": 6.0},
            "T02": {"customers": 50, "depot_mode": "R", "customer_mode": "RC", "demand_mode": "U", "r": 7.0},
            "T03": {"customers": 65, "depot_mode": "C", "customer_mode": "R", "demand_mode": "U", "r": 8.0},
            "T04": {"customers": 80, "depot_mode": "E", "customer_mode": "C", "demand_mode": "U", "r": 9.0},
            "T05": {"customers": 95, "depot_mode": "R", "customer_mode": "RC", "demand_mode": "U", "r": 10.0},
        }
        ref_test = {inst: {"best_cost": 100.0, "num_routes_best": 4} for inst in insts}

        # Tạo khoảng cách xác định cho 9 phương pháp trên 6 instance.
        scales = {
            "W0": [110, 110, 110, 110, 110, 110],
            "W2": [108, 108, 108, 108, 108, 108],
            "W4": [109, 109, 109, 109, 109, 109],
            "W2+0.1p": [107, 107, 107, 107, 107, 107],
            "portfolio_k3": [105, 105, 105, 105, 105, 105],
            "portfolio_k10": [103, 103, 103, 103, 103, 103],
            "selector_top1": [106, 106, 106, 106, 106, 106],
            "selector_top3": [104, 104, 104, 104, 104, 104],
            "W1-grid": [102, 102, 102, 102, 102, 102],
        }
        per_method = {}
        for m in ft.METHOD_ORDER:
            per_method[m] = {}
            for idx, inst in enumerate(insts):
                per_method[m][inst] = {
                    "total_distance": float(scales[m][idx]),
                    "num_routes": 5,
                    "cw_ms": 0.2 * ft.CW_RUNS_PER_INSTANCE[m],
                    "python_overhead_ms": 1.0 if m in ("W4", "W2+0.1p", "selector_top1", "selector_top3") else 0.0,
                    "method_time_ms": 0.2 * ft.CW_RUNS_PER_INSTANCE[m]
                    + (1.0 if m in ("W4", "W2+0.1p", "selector_top1", "selector_top3") else 0.0),
                }

        overhead_eff = {}
        for inst in insts:
            overhead_eff[(inst,)] = {
                "instance": inst,
                "w4_feat_ms": "0.5",
                "w4_infer_ms": "0.3",
                "w4_write_ms": "0.2",
                "w4_overhead_ms": "1.0",
                "w2k_feat_ms": "0.5",
                "w2k_infer_ms": "0.3",
                "w2k_write_ms": "0.2",
                "w2k_overhead_ms": "1.0",
                "sel_feat_ms": "0.4",
                "sel_infer_ms": "0.6",
                "sel_overhead_ms": "1.0",
                "status": "ok",
            }

        stats = ft.compute_all_statistics(
            insts, per_method, ref_test, manifest, overhead_eff, n_resamples=200, seed=0
        )

        by_m = {r["method"]: r for r in stats["method_summaries"]}
        self.assertAlmostEqual(by_m["W2"]["gap_closed_pct"], 0.0, places=9)
        self.assertAlmostEqual(by_m["W1-grid"]["gap_closed_pct"], 100.0, places=9)
        # portfolio_k3 = 105 nằm đúng giữa W2 = 108 và W1-grid = 102 -> khép 50%.
        self.assertAlmostEqual(by_m["portfolio_k3"]["gap_closed_pct"], 50.0, places=9)
        self.assertAlmostEqual(by_m["W0"]["mean_gap_pct"], 10.0, places=9)

        # Kiểm tra tách riêng Holm cho nhóm vs W2 (8 cặp) và nhóm vs W0 (8 cặp).
        self.assertEqual(len(stats["paired_vs_w2"]), 8)
        self.assertEqual(len(stats["paired_vs_w0"]), 8)
        expected_holm_w2 = ev.holm_adjust([c["p_raw"] for c in stats["paired_vs_w2"]])
        expected_holm_w0 = ev.holm_adjust([c["p_raw"] for c in stats["paired_vs_w0"]])
        for c, ph in zip(stats["paired_vs_w2"], expected_holm_w2):
            self.assertAlmostEqual(c["p_holm"], ph, places=12)
        for c, ph in zip(stats["paired_vs_w0"], expected_holm_w0):
            self.assertAlmostEqual(c["p_holm"], ph, places=12)

        # Kiểm tra bảng phân tách có đủ 3 tam phân vị, 3 depot_mode và 3 customer_mode.
        self.assertEqual([g["group"] for g in stats["breakdowns"]["n_tercile"]], ["20-46", "47-72", "73-99"])
        self.assertEqual([g["n"] for g in stats["breakdowns"]["n_tercile"]], [2, 2, 2])
        self.assertEqual([g["group"] for g in stats["breakdowns"]["depot_mode"]], ["C", "E", "R"])
        self.assertEqual([g["group"] for g in stats["breakdowns"]["customer_mode"]], ["C", "R", "RC"])


class TestResumeAndEndToEnd(unittest.TestCase):
    """Kiểm thử cơ chế resume flush từng dòng và đường ống tổng hợp đầy đủ với solver giả."""

    def test_resume_skips_ok_and_retries_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = os.path.join(tmp, "runs.csv")
            ft.append_csv_row(
                csv_path,
                ft.QUALITY_COLUMNS,
                {
                    "task_group": "w2_kappa",
                    "config_id": "kappa_0.1",
                    "col_idx": "",
                    "instance": "I0",
                    "total_distance": "123",
                    "num_routes": "4",
                    "construct_ms": "0.150",
                    "status": "ok",
                },
            )
            ft.append_csv_row(
                csv_path,
                ft.QUALITY_COLUMNS,
                {
                    "task_group": "w2_kappa",
                    "config_id": "kappa_0.1",
                    "col_idx": "",
                    "instance": "I1",
                    "total_distance": "",
                    "num_routes": "",
                    "construct_ms": "",
                    "status": "error",
                },
            )

            called = []

            def fake_solver(exe, vrp_path, method_args, **kwargs):
                called.append(os.path.basename(vrp_path))
                return {"status": "ok", "total_distance": 234.0, "num_routes": 5, "construct_ms": 0.25}

            tasks = [
                {
                    "task_group": "w2_kappa",
                    "config_id": "kappa_0.1",
                    "col_idx": None,
                    "instance": "I0",
                    "vrp_path": os.path.join(tmp, "I0.vrp"),
                    "method_args": ["--method", "cw-scores"],
                },
                {
                    "task_group": "w2_kappa",
                    "config_id": "kappa_0.1",
                    "col_idx": None,
                    "instance": "I1",
                    "vrp_path": os.path.join(tmp, "I1.vrp"),
                    "method_args": ["--method", "cw-scores"],
                },
            ]
            eff, run_stats = ft._execute_solver_tasks(
                tasks=tasks,
                csv_path=csv_path,
                fieldnames=ft.QUALITY_COLUMNS,
                exe="dummy",
                jobs=2,
                timeout=10.0,
                expected_mask=None,
                verify_state=None,
                solver_fn=fake_solver,
                log_fn=None,
            )
            self.assertEqual(called, ["I1.vrp"])
            self.assertEqual(run_stats["skipped"], 1)
            self.assertEqual(run_stats["executed"], 1)
            self.assertEqual(run_stats["ok"], 1)
            self.assertEqual(eff[("w2_kappa", "kappa_0.1", "I1")]["total_distance"], "234")

            # Kiểm tra kết thúc dòng LF thuần.
            with open(csv_path, "rb") as f:
                raw = f.read()
            self.assertNotIn(b"\r\n", raw)

    def test_synthetic_end_to_end_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            test_dir = os.path.join(inst_dir, "test")
            os.makedirs(test_dir)
            inst_specs = [
                ("G-test-0000-n25-k3", 25, "C", "C"),
                ("G-test-0001-n55-k6", 55, "E", "R"),
                ("G-test-0002-n80-k9", 80, "R", "RC"),
            ]
            for idx, (name, n_cust, _dm, _cm) in enumerate(inst_specs):
                with open(os.path.join(test_dir, f"{name}.vrp"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(_make_vrp_text(name, n_cust, seed=100 + idx))

            # Ghi manifest.csv và labels/summary.csv.
            with open(os.path.join(inst_dir, "manifest.csv"), "w", encoding="utf-8", newline="\n") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(
                    ["instance", "split", "seed", "customers", "capacity", "total_demand", "k_min", "depot_mode", "customer_mode", "demand_mode", "r"]
                )
                for idx, (name, n_cust, dm, cm) in enumerate(inst_specs):
                    w.writerow([name, "test", 300000 + idx, n_cust, 30, n_cust * 5, 3, dm, cm, "U", "6.5"])

            ref_csv = os.path.join(tmp, "summary.csv")
            with open(ref_csv, "w", encoding="utf-8", newline="\n") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["instance", "split", "best_cost", "num_routes_best", "status"])
                for idx, (name, _n, _dm, _cm) in enumerate(inst_specs):
                    w.writerow([name, "test", 500 + idx * 100, 4 + idx, "ok"])

            # Tạo matrix.npz với 12 cấu hình (col 0 = W0 = (1, 0, 0)).
            params = np.array(
                [
                    [1.0, 0.0, 0.0],
                    [1.5, 0.4, 0.0],
                    [1.4, 0.0, 1.3],
                    [1.1, 0.2, 0.8],
                    [1.9, 0.9, 1.9],
                    [0.8, 0.0, 0.1],
                    [2.0, 0.7, 1.6],
                    [0.5, 0.2, 1.3],
                    [1.1, 0.0, 0.0],
                    [1.2, 0.7, 0.6],
                    [1.3, 0.1, 0.2],
                    [1.6, 0.3, 0.4],
                ],
                dtype=np.float64,
            )
            n_inst = len(inst_specs)
            n_cfg = params.shape[0]
            cost_mat = np.zeros((n_inst, n_cfg), dtype=np.int64)
            routes_mat = np.zeros((n_inst, n_cfg), dtype=np.int16)
            for r in range(n_inst):
                base = 550 + r * 100
                for c in range(n_cfg):
                    cost_mat[r, c] = base - c * 2
                    routes_mat[r, c] = 5 + r - (1 if c >= 6 else 0)
            matrix_path = os.path.join(tmp, "matrix.npz")
            np.savez_compressed(
                matrix_path,
                instances=np.array([s[0] for s in inst_specs]),
                splits=np.array(["test"] * n_inst),
                params=params,
                cost=cost_mat,
                routes=routes_mat,
            )

            # Tạo eval-final/runs.csv cho W0, W2, W4, W1-grid.
            eval_csv = os.path.join(tmp, "eval_runs.csv")
            with open(eval_csv, "w", encoding="utf-8", newline="\n") as f:
                w = csv.DictWriter(f, fieldnames=ev.CSV_COLUMNS, lineterminator="\n")
                w.writeheader()
                for r, (name, _n, _dm, _cm) in enumerate(inst_specs):
                    base = 550 + r * 100
                    for m, d_val, rt_val in [
                        ("W0", int(cost_mat[r, 0]), int(routes_mat[r, 0])),
                        ("W2", base - 1, 5 + r),
                        ("W4", base + 1, 5 + r),
                        ("W1-grid", int(np.min(cost_mat[r])), int(routes_mat[r, np.argmin(cost_mat[r])])),
                    ]:
                        w.writerow(
                            {
                                "split": "test",
                                "instance": name,
                                "method": m,
                                "total_distance": str(d_val),
                                "num_routes": str(rt_val),
                                "construct_ms": "0.150",
                                "status": "ok",
                            }
                        )

            # Tạo thư mục W4 (model.pkl, w4.json, scores/test) và w2_kappa (locked.json, scores/test).
            w4_dir = os.path.join(tmp, "w4")
            w4_scores = os.path.join(w4_dir, "scores", "test")
            w2k_dir = os.path.join(tmp, "w2_kappa")
            w2k_scores = os.path.join(w2k_dir, "scores", "test")
            os.makedirs(w4_scores)
            os.makedirs(w2k_scores)

            rng = np.random.default_rng(7)
            x_dummy = rng.normal(size=(40, feat.NUM_FEATURES))
            y_dummy = (x_dummy[:, 3] > 0.0).astype(int)
            clf = HistGradientBoostingClassifier(max_depth=2, max_iter=10, random_state=0)
            clf.fit(x_dummy, y_dummy)
            with open(os.path.join(w4_dir, "model.pkl"), "wb") as f:
                pickle.dump(clf, f)
            with open(os.path.join(w4_dir, "w4.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(
                    {
                        "chosen": {
                            "candidate_id": "clf_d3_i200_additive_0.1",
                            "model_type": "classifier",
                            "form": "additive",
                            "param": 0.1,
                        }
                    },
                    f,
                )
            with open(os.path.join(w2k_dir, "locked.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(
                    {
                        "chosen_kappa": 0.1,
                        "w2_parameters": {"lambda": 1.169, "mu": 0.165, "nu": 1.141},
                    },
                    f,
                )
            for name, _n, _dm, _cm in inst_specs:
                for sdir in (w4_scores, w2k_scores):
                    with open(os.path.join(sdir, f"{name}.csv"), "w", encoding="utf-8", newline="\n") as f:
                        f.write("i,j,score\n1,2,1\n")

            # Tạo portfolio/locked.json và selector.pkl (K = 12).
            port_dir = os.path.join(tmp, "portfolio")
            os.makedirs(port_dir)
            greedy = [
                {
                    "rank": c + 1,
                    "col_idx": c,
                    "lambda": float(params[c, 0]),
                    "mu": float(params[c, 1]),
                    "nu": float(params[c, 2]),
                }
                for c in range(n_cfg)
            ]
            x_tr = rng.normal(size=(15, len(port.INSTANCE_FEATURE_NAMES)))
            y_tr = rng.uniform(0.95, 1.02, size=(15, n_cfg))
            mean_s, std_s = port.fit_standardizer(x_tr)
            knn = KNeighborsRegressor(n_neighbors=3, weights="uniform", n_jobs=2)
            knn.fit(port.apply_standardizer(x_tr, mean_s, std_s), y_tr)
            sel_art = {
                "model_type": "knn",
                "hyperparameters": {"n_neighbors": 3, "weights": "uniform"},
                "K": n_cfg,
                "portfolio_col_indices": list(range(n_cfg)),
                "portfolio_params": params.tolist(),
                "feature_names": list(port.INSTANCE_FEATURE_NAMES),
                "scaler_mean": mean_s,
                "scaler_std": std_s,
                "estimators": knn,
            }
            with open(os.path.join(port_dir, "selector.pkl"), "wb") as f:
                pickle.dump(sel_art, f)
            with open(os.path.join(port_dir, "locked.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(
                    {
                        "w0_col_idx": 0,
                        "greedy_order": greedy,
                        "portfolio_k3": greedy[:3],
                        "portfolio_k10": greedy[:10],
                        "selector": {
                            "model": "knn",
                            "hyperparameters": {"n_neighbors": 3, "weights": "uniform"},
                            "K": n_cfg,
                            "portfolio_col_indices": list(range(n_cfg)),
                            "portfolio_params": params.tolist(),
                            "feature_names": list(port.INSTANCE_FEATURE_NAMES),
                            "standardization": {"mean": mean_s.tolist(), "std": std_s.tolist()},
                        },
                    },
                    f,
                )

            # Solver giả trả đúng giá trị khớp matrix.npz cho mọi cấu hình trên lưới.
            inst_to_row = {s[0]: i for i, s in enumerate(inst_specs)}

            def fake_solver(exe, vrp_path, method_args, **kwargs):
                inst_name = os.path.splitext(os.path.basename(vrp_path))[0]
                r_idx = inst_to_row[inst_name]
                base = 550 + r_idx * 100
                if "--method" in method_args:
                    m_name = method_args[method_args.index("--method") + 1]
                else:
                    m_name = "cw"
                if m_name == "cw-grid":
                    best_c = int(np.argmin(cost_mat[r_idx]))
                    return {
                        "status": "ok",
                        "total_distance": float(cost_mat[r_idx, best_c]),
                        "num_routes": int(routes_mat[r_idx, best_c]),
                        "construct_ms": 50.0,
                    }
                if m_name == "cw-scores":
                    sc = method_args[method_args.index("--scores") + 1]
                    if "w2_kappa" in sc:
                        return {"status": "ok", "total_distance": float(base - 3), "num_routes": 5 + r_idx, "construct_ms": 0.14}
                    return {"status": "ok", "total_distance": float(base + 1), "num_routes": 5 + r_idx, "construct_ms": 0.13}
                if "--lambda" in method_args:
                    lam = float(method_args[method_args.index("--lambda") + 1])
                    mu = float(method_args[method_args.index("--mu") + 1])
                    nu = float(method_args[method_args.index("--nu") + 1])
                    if np.allclose([lam, mu, nu], [1.169, 0.165, 1.141]):
                        return {"status": "ok", "total_distance": float(base - 1), "num_routes": 5 + r_idx, "construct_ms": 0.15}
                    matches = np.where(np.all(np.isclose(params, [lam, mu, nu], atol=1e-9), axis=1))[0]
                    col = int(matches[0])
                    return {
                        "status": "ok",
                        "total_distance": float(cost_mat[r_idx, col]),
                        "num_routes": int(routes_mat[r_idx, col]),
                        "construct_ms": 0.16,
                    }
                return {
                    "status": "ok",
                    "total_distance": float(cost_mat[r_idx, 0]),
                    "num_routes": int(routes_mat[r_idx, 0]),
                    "construct_ms": 0.17,
                }

            out_dir = os.path.join(tmp, "out")
            res_csv = os.path.join(tmp, "results", "pa1-final-test.csv")
            res_md = os.path.join(tmp, "results", "pa1-final-test.md")
            parser = ft.build_arg_parser()
            args = parser.parse_args(
                [
                    "--phase",
                    "all",
                    "--instances",
                    inst_dir,
                    "--reference",
                    ref_csv,
                    "--eval-runs",
                    eval_csv,
                    "--w2-kappa-dir",
                    w2k_dir,
                    "--w4-dir",
                    w4_dir,
                    "--portfolio-dir",
                    port_dir,
                    "--matrix",
                    matrix_path,
                    "--exe",
                    "dummy.exe",
                    "--out",
                    out_dir,
                    "--results-csv",
                    res_csv,
                    "--results-md",
                    res_md,
                    "--jobs",
                    "2",
                    "--no-pin",
                ]
            )
            payload = ft.run_pipeline(args, solver_fn=fake_solver, log_fn=None)

            # Kiểm tra đối chiếu matrix khớp tuyệt đối 0 sai lệch.
            self.assertEqual(payload["cross_checks"]["portfolio_vs_matrix"]["distance_mismatches"], 0)
            self.assertEqual(payload["cross_checks"]["selector_vs_matrix"]["distance_mismatches"], 0)
            self.assertEqual(payload["cross_checks"]["w0_eval_vs_matrix"]["distance_mismatches"], 0)
            self.assertEqual(payload["cross_checks"]["w1_grid_eval_vs_matrix_mismatches"], 0)
            self.assertEqual(payload["cross_checks"]["timing_vs_quality_baseline_mismatches"], 0)

            # Kiểm tra tệp CSV có đủ 3 instance x 9 phương pháp = 27 dòng và LF endings.
            with open(res_csv, "r", encoding="utf-8", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), n_inst * len(ft.METHOD_ORDER))
            with open(res_csv, "rb") as f:
                self.assertNotIn(b"\r\n", f.read())
            with open(res_md, "rb") as f:
                md_raw = f.read()
                self.assertNotIn(b"\r\n", md_raw)
                self.assertIn("Đánh giá chốt tập kiểm tra".encode("utf-8"), md_raw)


if __name__ == "__main__":
    unittest.main()
