"""Kiểm thử đơn vị cho các kiểm tra độ bền vững danh mục (experiments/pa1/portfolio_checks.py)."""

import csv
import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import portfolio as pf  # noqa: E402
import portfolio_checks as pc  # noqa: E402


class PortfolioChecksUnitTest(unittest.TestCase):
    def test_random_subsets_always_contain_w0_and_are_unique(self):
        """Mọi danh mục ngẫu nhiên đều chứa W0, đúng kích thước k, không trùng cột và tất định theo seed."""
        num_configs = 20
        w0_col = 7
        for k in (1, 2, 5, 10, 20):
            subsets_a = pc.sample_random_portfolios(num_configs, w0_col, k, n_subsets=50, seed=0)
            subsets_b = pc.sample_random_portfolios(num_configs, w0_col, k, n_subsets=50, seed=0)
            self.assertEqual(subsets_a, subsets_b)
            self.assertEqual(len(subsets_a), 50)
            for sub in subsets_a:
                self.assertEqual(len(sub), k)
                self.assertEqual(sub[0], w0_col)
                self.assertIn(w0_col, sub)
                self.assertEqual(len(set(sub)), k)
                self.assertTrue(all(0 <= c < num_configs for c in sub))

        with self.assertRaises(ValueError):
            pc.sample_random_portfolios(num_configs, w0_col, k=0)
        with self.assertRaises(ValueError):
            pc.sample_random_portfolios(num_configs, w0_col, k=num_configs + 1)

    def test_best_of_k_and_random_control(self):
        """Kiểm tra best-of-k cho danh mục tham lam và đối chứng ngẫu nhiên trên ma trận nhỏ."""
        # 4 cấu hình, cột 1 là W0=(1,0,0); cột 0 giảm đều mọi instance xuống 0.90.
        cost_val = np.array(
            [
                [90, 100, 105, 98],
                [90, 100, 95, 110],
            ],
            dtype=np.int64,
        )
        cost_test = np.array(
            [
                [90, 100, 102, 99],
                [90, 100, 96, 105],
                [90, 100, 101, 97],
            ],
            dtype=np.int64,
        )
        r_val = cost_val.astype(np.float64) / cost_val[:, 1:2].astype(np.float64)
        r_test = cost_test.astype(np.float64) / cost_test[:, 1:2].astype(np.float64)
        greedy_cols = [1, 0, 2, 3]

        rows = pc.evaluate_random_portfolio_control(
            cost_val=cost_val,
            r_val=r_val,
            cost_test=cost_test,
            r_test=r_test,
            greedy_cols=greedy_cols,
            w0_col=1,
            k_values=(1, 2, 4),
            n_subsets=40,
            seed=0,
        )
        self.assertEqual([r["k"] for r in rows], [1, 2, 4])

        # k = 1: chỉ chứa W0 -> mean R = 1.0 chính xác cho cả tham lam và ngẫu nhiên.
        self.assertEqual(rows[0]["greedy_val_mean_R"], 1.0)
        self.assertEqual(rows[0]["greedy_test_mean_R"], 1.0)
        self.assertEqual(rows[0]["random_val_mean_R"], 1.0)
        self.assertEqual(rows[0]["random_test_mean_R"], 1.0)
        self.assertEqual(rows[0]["random_test_p05_R"], 1.0)
        self.assertEqual(rows[0]["random_test_p95_R"], 1.0)

        # k = 2: tham lam chọn [1, 0] -> mọi instance đều đạt 0.90; ngẫu nhiên trung bình phải >= 0.90.
        self.assertAlmostEqual(rows[1]["greedy_val_mean_R"], 0.90, places=12)
        self.assertAlmostEqual(rows[1]["greedy_test_mean_R"], 0.90, places=12)
        self.assertGreater(rows[1]["random_test_mean_R"], rows[1]["greedy_test_mean_R"])

        # k = 4 (= toàn bộ cấu hình): tham lam và ngẫu nhiên trùng khớp oracle = 0.90.
        self.assertAlmostEqual(rows[2]["greedy_test_mean_R"], 0.90, places=12)
        self.assertAlmostEqual(rows[2]["random_test_mean_R"], 0.90, places=12)
        self.assertAlmostEqual(rows[2]["random_test_p05_R"], 0.90, places=12)
        self.assertAlmostEqual(rows[2]["random_test_p95_R"], 0.90, places=12)

    def test_exact_two_sided_sign_test(self):
        """Kiểm tra kiểm định dấu nhị thức hai phía chính xác trên các trường hợp biên và tổng quát."""
        # 0 non-ties -> p = 1.0
        res0 = pc.exact_two_sided_sign_test(0, 0)
        self.assertEqual(res0["n_non_ties"], 0)
        self.assertEqual(res0["p_value"], 1.0)

        # Cân bằng hoàn hảo 5/5 -> p = 1.0
        res_eq = pc.exact_two_sided_sign_test(5, 5)
        self.assertAlmostEqual(res_eq["p_value"], 1.0, places=12)

        # 8 thắng / 2 thua (n = 10): p = 2 * (C(10,0) + C(10,1) + C(10,2)) / 2^10 = 2 * 56 / 1024
        expected = 2.0 * (math.comb(10, 0) + math.comb(10, 1) + math.comb(10, 2)) / (2**10)
        res_8_2 = pc.exact_two_sided_sign_test(8, 2)
        res_2_8 = pc.exact_two_sided_sign_test(2, 8)
        self.assertAlmostEqual(res_8_2["p_value"], expected, places=12)
        self.assertAlmostEqual(res_2_8["p_value"], expected, places=12)

        # 88 thắng / 107 thua (như W4 vs W2 trên test)
        n = 195
        tail = sum(math.comb(n, i) for i in range(89)) / (2**n)
        res_w4 = pc.exact_two_sided_sign_test(88, 107)
        self.assertAlmostEqual(res_w4["p_value"], min(1.0, 2.0 * tail), places=12)

    def test_neighbour_indexing_and_slice_on_tiny_grid(self):
        """Kiểm tra lập chỉ mục láng giềng ±0.1 (tâm 26 điểm, góc 7 điểm), hồi phục khoảng cách và lát cắt 2D."""
        # Lưới 3x3x3 = 27 điểm: lambda in {0.9, 1.0, 1.1}, mu in {0.0, 0.1, 0.2}, nu in {0.0, 0.1, 0.2}.
        params = np.array(
            [
                [lam, mu, nu]
                for lam in (0.9, 1.0, 1.1)
                for mu in (0.0, 0.1, 0.2)
                for nu in (0.0, 0.1, 0.2)
            ],
            dtype=np.float64,
        )
        # Tâm (1.0, 0.1, 0.1) ở chỉ số 13; góc (0.9, 0.0, 0.0) ở chỉ số 0.
        center_idx = 13
        corner_idx = 0

        # Instance 0 có oracle tại tâm (R = 0.90), toàn bộ 26 láng giềng có R = 0.98.
        # Instance 1 có oracle tại góc (R = 0.80), toàn bộ 7 láng giềng có R = 0.96, các điểm xa có R = 1.20.
        r_mat = np.full((2, 27), 1.20, dtype=np.float64)
        r_mat[0, :] = 0.98
        r_mat[0, center_idx] = 0.90

        r_mat[1, corner_idx] = 0.80
        for idx, (lam, mu, nu) in enumerate(params):
            if idx != corner_idx and lam <= 1.01 and mu <= 0.11 and nu <= 0.11:
                r_mat[1, idx] = 0.96

        rob = pf.evaluate_robustness(params, r_mat, step=0.1)
        self.assertAlmostEqual(rob["oracle_mean_R"], 0.85, places=12)
        self.assertAlmostEqual(rob["neighbor_mean_R"], 0.97, places=12)
        self.assertEqual(rob["min_num_neighbors"], 7)
        self.assertEqual(rob["max_num_neighbors"], 26)
        self.assertAlmostEqual(rob["mean_num_neighbors"], 16.5, places=12)

        # Kiểm tra phần khoảng cách W2 -> oracle thu hồi được: W2 = 1.00, oracle = 0.85, neighbor = 0.97 -> 20%
        surf = pc.compute_response_surface_metrics(
            params=params,
            r_val=r_mat,
            r_test=r_mat,
            w2_val_mean_r=1.00,
            w2_test_mean_r=1.00,
            step=0.1,
        )
        self.assertAlmostEqual(surf["val"]["gap_recovered_pct"], 20.0, places=10)
        self.assertAlmostEqual(surf["test"]["gap_recovered_pct"], 20.0, places=10)

        # Kiểm tra trích lát cắt 2D (lambda, mu) tại nu_oracle = 0.1 cho instance 0
        sl = pc.extract_lambda_mu_slice(params, r_mat[0], step=0.1, w2_params=(1.0, 0.0, 0.0))
        self.assertEqual(sl["grid"].shape, (3, 3))
        self.assertEqual(sl["oracle_col"], center_idx)
        self.assertAlmostEqual(sl["oracle_R"], 0.90, places=12)
        self.assertAlmostEqual(sl["grid"][1, 1], 0.90, places=12)
        self.assertAlmostEqual(sl["grid"][0, 0], 0.98, places=12)

    def test_bootstrap_mean_ci_and_end_to_end_synthetic(self):
        """Kiểm tra bootstrap CI trung bình và chạy trọn gói trên bộ dữ liệu tổng hợp nhỏ."""
        low_c, high_c = pc.bootstrap_mean_ci(np.ones(10), n_resamples=200, seed=0)
        self.assertEqual(low_c, 1.0)
        self.assertEqual(high_c, 1.0)

        vals = np.linspace(0.95, 1.05, 50)
        low_a, high_a = pc.bootstrap_mean_ci(vals, n_resamples=500, seed=0)
        low_b, high_b = pc.bootstrap_mean_ci(vals, n_resamples=500, seed=0)
        self.assertEqual((low_a, high_a), (low_b, high_b))
        self.assertLessEqual(low_a, float(np.mean(vals)))
        self.assertGreaterEqual(high_a, float(np.mean(vals)))

        # Chạy trọn gói trên lưới 2x2x2 với 2 instance val, 2 instance test
        with tempfile.TemporaryDirectory() as tmp:
            params = np.array(
                [
                    [lam, mu, nu]
                    for lam in (1.0, 1.1)
                    for mu in (0.0, 0.1)
                    for nu in (0.0, 0.1)
                ],
                dtype=np.float64,
            )
            # Cột 0 là W0 = (1.0, 0.0, 0.0)
            instances = np.array(["val_0", "val_1", "test_0", "test_1"])
            splits = np.array(["val", "val", "test", "test"])
            cost = np.array(
                [
                    [1000, 990, 980, 970, 995, 985, 975, 960],
                    [1000, 995, 985, 975, 990, 980, 970, 965],
                    [1000, 992, 982, 972, 996, 986, 976, 955],
                    [1000, 994, 984, 974, 992, 982, 972, 950],
                ],
                dtype=np.int64,
            )
            routes = np.full_like(cost, 4, dtype=np.int16)
            matrix_path = os.path.join(tmp, "matrix.npz")
            np.savez(
                matrix_path,
                instances=instances,
                splits=splits,
                params=params,
                cost=cost,
                routes=routes,
            )

            # locked.json với đủ 8 cột (dùng k nhỏ bằng cách vá tạm K_VALUES trong test hoặc lặp 128)
            order = [0, 7, 3, 6, 2, 5, 1, 4]
            locked_path = os.path.join(tmp, "locked.json")
            with open(locked_path, "w", encoding="utf-8", newline="\n") as f:
                json.dump(
                    {
                        "git_commit": "abc1234",
                        "w0_col_idx": 0,
                        "greedy_order": [
                            {
                                "rank": r + 1,
                                "col_idx": c,
                                "lambda": float(params[c, 0]),
                                "mu": float(params[c, 1]),
                                "nu": float(params[c, 2]),
                            }
                            for r, c in enumerate(order)
                        ],
                    },
                    f,
                )

            # pa1-final-test.csv tối thiểu cho W0, W2, W4, portfolio_k3, portfolio_k10, W1-grid
            final_csv = os.path.join(tmp, "pa1-final-test.csv")
            with open(final_csv, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["instance", "method", "total_distance", "num_routes", "gap_pct", "d_over_d_w0", "method_time_ms"])
                for idx, inst in enumerate(["test_0", "test_1"]):
                    d_w0 = float(cost[2 + idx, 0])
                    d_o = float(np.min(cost[2 + idx]))
                    for m, d_val, ms in (
                        ("W0", d_w0, 0.2),
                        ("W2", d_w0 - 5, 0.2),
                        ("W4", d_w0 + 2, 0.8),
                        ("portfolio_k3", d_o, 0.6),
                        ("portfolio_k10", d_o, 1.0),
                        ("W1-grid", d_o, 5.0),
                    ):
                        w.writerow([inst, m, int(d_val), 4, 1.0, f"{d_val / d_w0:.6f}", f"{ms:.4f}"])

            port_csv = os.path.join(tmp, "pa1-portfolio.csv")
            with open(port_csv, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["method", "mean_R"])
                w.writerow(["W2", "0.995000"])

            manifest_csv = os.path.join(tmp, "manifest.csv")
            with open(manifest_csv, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["instance", "split", "customers", "depot_mode", "customer_mode", "demand_mode", "r"])
                w.writerow(["test_0", "test", 40, "E", "C", "UNIT", 8.0])
                w.writerow(["test_1", "test", 50, "R", "R", "UNIT", 9.0])

            old_k = pc.K_VALUES
            try:
                pc.K_VALUES = (1, 2, 3, 5, 8)
                # vá tạm row_k10/k128 khi K_VALUES thu gọn bằng cách kiểm tra trực tiếp các hàm thành phần
                curve = pc.evaluate_random_portfolio_control(
                    cost[:2], cost[:2] / 1000.0, cost[2:], cost[2:] / 1000.0, order, 0, k_values=(1, 2, 4, 8), n_subsets=20, seed=0
                )
                self.assertEqual(curve[0]["greedy_test_mean_R"], 1.0)
                ft = pc.load_final_test_csv(final_csv)
                ci_rows, w4_chk = pc.compute_test_bootstrap_cis(ft, n_resamples=100, seed=0)
                self.assertEqual(len(ci_rows), 6)
                self.assertTrue(w4_chk["threshold_outside_ci95"])

                # Kiểm tra vẽ hai hình ra PNG và SVG đều tồn tại và > 0 byte
                fig_dir = os.path.join(tmp, "figs")
                budget = pc.evaluate_budget_matched_vs_w4(
                    cost[2:], cost[2:] / 1000.0, ["test_0", "test_1"], order, 0,
                    ft["dist_by_method"]["W4"], single_cw_ms=0.2, w4_median_ms=0.8,
                    n_subsets=20, seed=0, bootstrap_resamples=100, bootstrap_seed=0,
                )
                self.assertEqual(budget["k_budget"], 4)
                c_png = os.path.join(fig_dir, "curve.png")
                c_svg = os.path.join(fig_dir, "curve.svg")
                pc.plot_portfolio_curve(
                    curve, budget, {"W2": 0.995, "W4": 1.002, "oracle": 0.9525}, 0.2, c_png, c_svg
                )
                self.assertGreater(os.path.getsize(c_png), 0)
                self.assertGreater(os.path.getsize(c_svg), 0)

                m_test = pc.load_manifest_test(manifest_csv)
                chosen = pc.select_response_surface_instances(["test_0", "test_1"], m_test)
                self.assertEqual([c["instance"] for c in chosen], ["test_0", "test_1"])
                panels = []
                for item in chosen:
                    p_item = dict(item)
                    p_item["slice"] = pc.extract_lambda_mu_slice(params, cost[2 + item["test_idx"]] / 1000.0, step=0.1)
                    panels.append(p_item)
                s_png = os.path.join(fig_dir, "surface.png")
                s_svg = os.path.join(fig_dir, "surface.svg")
                pc.plot_response_surface(panels, s_png, s_svg)
                self.assertGreater(os.path.getsize(s_png), 0)
                self.assertGreater(os.path.getsize(s_svg), 0)
            finally:
                pc.K_VALUES = old_k


if __name__ == "__main__":
    unittest.main()
