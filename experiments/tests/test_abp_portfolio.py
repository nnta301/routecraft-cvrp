#!/usr/bin/env python3
"""Kiểm thử đơn vị cho abp_portfolio.py và figures.py (PA1)."""

import csv
import os
import sys
import tempfile
import unittest

import numpy as np

# Thêm thư mục experiments/pa1 vào sys.path để nhập trực tiếp các mô-đun kiểm thử.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PA1_DIR = os.path.abspath(os.path.join(_THIS_DIR, "..", "pa1"))
if _PA1_DIR not in sys.path:
    sys.path.insert(0, _PA1_DIR)

import abp_portfolio as abp  # noqa: E402
import features as feat  # noqa: E402
import figures as figs  # noqa: E402


class TestBestOfKTieBreak(unittest.TestCase):
    """Kiểm tra quy tắc best-of-k: quãng đường nhỏ nhất -> ít tuyến hơn -> thứ tự danh mục."""

    def test_selects_lowest_distance(self):
        cands = [
            {"rank": 1, "rank_idx": 0, "total_distance": 900.0, "num_routes": 5},
            {"rank": 2, "rank_idx": 1, "total_distance": 850.0, "num_routes": 6},
            {"rank": 3, "rank_idx": 2, "total_distance": 870.0, "num_routes": 4},
        ]
        best = abp.select_best_of_k(cands)
        self.assertEqual(best["rank"], 2)
        self.assertEqual(best["total_distance"], 850.0)

    def test_tie_break_fewer_routes(self):
        cands = [
            {"rank": 1, "rank_idx": 0, "total_distance": 800.0, "num_routes": 6},
            {"rank": 2, "rank_idx": 1, "total_distance": 800.0, "num_routes": 5},
            {"rank": 3, "rank_idx": 2, "total_distance": 800.0, "num_routes": 5},
        ]
        best = abp.select_best_of_k(cands)
        self.assertEqual(best["rank"], 2)
        self.assertEqual(best["num_routes"], 5)

    def test_tie_break_portfolio_order(self):
        cands = [
            {"rank": 3, "rank_idx": 2, "total_distance": 750.0, "num_routes": 4},
            {"rank": 1, "rank_idx": 0, "total_distance": 750.0, "num_routes": 4},
            {"rank": 2, "rank_idx": 1, "total_distance": 750.0, "num_routes": 4},
        ]
        best = abp.select_best_of_k(cands)
        self.assertEqual(best["rank"], 1)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            abp.select_best_of_k([])


class TestGapAndDeltaComputation(unittest.TestCase):
    """Kiểm tra tính gap (%) so với BKS (kể cả gap âm hợp lệ khi m < k) và Δ (%)."""

    def test_gap_positive_zero_negative(self):
        self.assertAlmostEqual(abp.compute_gap_pct(842.0, 784.0), (842.0 - 784.0) / 784.0 * 100.0, places=9)
        self.assertAlmostEqual(abp.compute_gap_pct(500.0, 500.0), 0.0, places=9)
        # Trường hợp P-n55-k8 dùng 7 xe cho quãng đường 585 < BKS 588.
        self.assertAlmostEqual(abp.compute_gap_pct(585.0, 588.0), (585.0 - 588.0) / 588.0 * 100.0, places=9)

    def test_gap_invalid_raises(self):
        with self.assertRaises(ValueError):
            abp.compute_gap_pct(0.0, 500.0)
        with self.assertRaises(ValueError):
            abp.compute_gap_pct(500.0, 0.0)
        with self.assertRaises(ValueError):
            abp.compute_gap_pct(float("nan"), 500.0)

    def test_delta_pct(self):
        self.assertAlmostEqual(abp.compute_delta_pct(95.0, 100.0), -5.0, places=9)
        self.assertAlmostEqual(abp.compute_delta_pct(105.0, 100.0), 5.0, places=9)


class TestPortfolioComposition(unittest.TestCase):
    """Kiểm tra đếm cơ cấu đóng góp danh mục và phá hòa theo thứ tự."""

    def test_composition_counts_and_ties_first_in_order(self):
        cfgs = [
            {"rank": 1, "col_idx": 10, "lambda": 1.0, "mu": 0.0, "nu": 0.0},
            {"rank": 2, "col_idx": 20, "lambda": 1.5, "mu": 0.4, "nu": 0.0},
            {"rank": 3, "col_idx": 30, "lambda": 1.4, "mu": 0.0, "nu": 1.3},
        ]
        # Hàng 0: hòa 1 & 2 -> chọn rank 1 (đứng trước).
        # Hàng 1: rank 2 thắng tuyệt đối.
        # Hàng 2: hòa 2 & 3 -> chọn rank 2.
        # Hàng 3: rank 3 thắng tuyệt đối.
        cost = np.array(
            [
                [100, 100, 110],
                [120, 95, 105],
                [130, 90, 90],
                [140, 135, 125],
            ],
            dtype=np.int64,
        )
        rows, winners = abp.count_portfolio_composition(cost, cfgs)
        self.assertEqual(winners, [0, 1, 1, 2])
        self.assertEqual([r["win_count"] for r in rows], [1, 2, 1])
        self.assertAlmostEqual(sum(r["win_pct"] for r in rows), 100.0, places=9)
        self.assertAlmostEqual(rows[1]["win_pct"], 50.0, places=9)

    def test_composition_tie_break_with_routes(self):
        cfgs = [
            {"rank": 1, "col_idx": 10, "lambda": 1.0, "mu": 0.0, "nu": 0.0},
            {"rank": 2, "col_idx": 20, "lambda": 1.5, "mu": 0.4, "nu": 0.0},
        ]
        cost = np.array([[100, 100], [100, 100]], dtype=np.int64)
        routes = np.array([[6, 5], [5, 5]], dtype=np.int64)
        rows, winners = abp.count_portfolio_composition(
            cost, cfgs, routes_matrix=routes, tie_break_routes=True
        )
        self.assertEqual(winners, [1, 0])
        self.assertEqual([r["win_count"] for r in rows], [1, 1])


class TestSummaryAndBaselineCheck(unittest.TestCase):
    """Kiểm tra đối chiếu W0 với baseline và tổng hợp bảng theo set/tổng."""

    def test_verify_w0_exact_and_mismatch(self):
        instances = [{"instance": "A-1"}, {"instance": "B-1"}]
        got = {
            "A-1": {"total_distance": 100.0, "num_routes": 5, "gap_pct": 5.0},
            "B-1": {"total_distance": 200.0, "num_routes": 6, "gap_pct": 2.5},
        }
        ref = {
            "A-1": {"total_distance": 100.0, "num_routes": 5, "gap_pct": 5.0},
            "B-1": {"total_distance": 200.0, "num_routes": 6, "gap_pct": 2.5},
        }
        res_ok = abp.verify_w0_matches_baseline(got, ref, instances)
        self.assertEqual(res_ok["exact_matches"], 2)
        self.assertEqual(res_ok["mismatch_count"], 0)

        ref_bad = dict(ref)
        ref_bad["B-1"] = {"total_distance": 201.0, "num_routes": 6, "gap_pct": 3.0}
        res_bad = abp.verify_w0_matches_baseline(got, ref_bad, instances)
        self.assertEqual(res_bad["mismatch_count"], 1)

    def test_summarize_abp_metrics(self):
        instances = [
            {"instance": "A-1", "set": "A", "customers": 30, "k": 5, "bks": 100.0},
            {"instance": "B-1", "set": "B", "customers": 35, "k": 5, "bks": 200.0},
            {"instance": "P-1", "set": "P", "customers": 20, "k": 4, "bks": 100.0},
        ]
        dists = {
            "W0": {"A-1": 110.0, "B-1": 210.0, "P-1": 108.0},
            "W2": {"A-1": 108.0, "B-1": 206.0, "P-1": 106.0},
            "portfolio_k3": {"A-1": 105.0, "B-1": 206.0, "P-1": 104.0},
            "portfolio_k10": {"A-1": 104.0, "B-1": 204.0, "P-1": 102.0},
            "W1-grid": {"A-1": 102.0, "B-1": 202.0, "P-1": 100.0},
        }
        by_method = {m: {} for m in abp.METHOD_ORDER}
        for inst in instances:
            n = inst["instance"]
            for m in abp.METHOD_ORDER:
                d = dists[m][n]
                by_method[m][n] = {
                    "instance": n,
                    "set": inst["set"],
                    "total_distance": d,
                    "num_routes": inst["k"],
                    "gap_pct": abp.compute_gap_pct(d, inst["bks"]),
                    "vehicles_minus_k": 0,
                    "status": "ok",
                }
        summary_rows, paired_rows = abp.summarize_abp_metrics(instances, by_method)
        tot_p10 = [r for r in summary_rows if r["scope"] == "total" and r["method"] == "portfolio_k10"][0]
        # gaps: 4%, 2%, 2% -> mean 8/3%, median 2%.
        self.assertAlmostEqual(tot_p10["mean_gap_pct"], 8.0 / 3.0, places=6)
        self.assertAlmostEqual(tot_p10["median_gap_pct"], 2.0, places=6)

        pair_k10_w2 = [
            r for r in paired_rows
            if r["method_a"] == "portfolio_k10" and r["method_b"] == "W2" and r["scope"] == "total"
        ][0]
        self.assertEqual(pair_k10_w2["wtl"], "3/0/0")
        self.assertLess(pair_k10_w2["median_delta_pct"], 0.0)


class TestFiguresHelpers(unittest.TestCase):
    """Kiểm tra chọn instance minh họa, trích cạnh dương tính giả W4 và smoke test xuất hình PNG/SVG."""

    def test_select_illustration_instance_rule_and_tie_break(self):
        # Bảng nhỏ kiểm tra:
        # - Trung vị (D_W4 - D_port10)/D_W0 tính trên TẤT CẢ các hàng có D_W4 > D_port10:
        #   big (0.04), w0win (0.02), w2eq (0.02), cand_b (0.03), cand_a (0.01) -> 5 giá trị: [0.01, 0.02, 0.02, 0.03, 0.04] -> trung vị = 0.02.
        # - Hàng w4le có D_W4 <= D_port10 nên KHÔNG tính vào trung vị và bị loại khỏi ứng viên.
        # - big (n=75 > 60), w0win (port10_is_w0=True), w2eq (D_W2 == D_port10) đều bị loại khỏi ứng viên dù gần/bằng trung vị.
        # - Hai ứng viên hợp lệ cand_b (chỉ số 10, diff=0.01) và cand_a (chỉ số 2, diff=0.01) hòa khoảng cách tới trung vị -> chọn chỉ số nhỏ hơn (2).
        table = [
            {"instance": "G-test-0001-n75-k5", "customers": 75, "d_w0": 1000.0, "d_w2": 990.0, "d_w4": 1000.0, "d_port10": 960.0, "port10_is_w0": False},
            {"instance": "G-test-0003-n40-k3", "customers": 40, "d_w0": 1000.0, "d_w2": 1010.0, "d_w4": 1020.0, "d_port10": 1000.0, "port10_is_w0": True},
            {"instance": "G-test-0004-n40-k3", "customers": 40, "d_w0": 1000.0, "d_w2": 980.0, "d_w4": 1000.0, "d_port10": 980.0, "port10_is_w0": False},
            {"instance": "G-test-0005-n40-k3", "customers": 40, "d_w0": 1000.0, "d_w2": 990.0, "d_w4": 970.0, "d_port10": 980.0, "port10_is_w0": False},
            {"instance": "G-test-0010-n45-k4", "customers": 45, "d_w0": 1000.0, "d_w2": 990.0, "d_w4": 1010.0, "d_port10": 980.0, "port10_is_w0": False},
            {"instance": "G-test-0002-n50-k4", "customers": 50, "d_w0": 1000.0, "d_w2": 995.0, "d_w4": 990.0, "d_port10": 980.0, "port10_is_w0": False},
        ]
        chosen, top5, stats = figs.select_illustration_instance(table, max_customers=60)
        self.assertEqual(stats["num_w4_gt_port10"], 5)
        self.assertEqual(stats["num_eligible"], 2)
        self.assertAlmostEqual(stats["median_rel_diff_w4_vs_port10"], 0.02, places=12)
        self.assertEqual(chosen["instance"], "G-test-0002-n50-k4")
        self.assertEqual([c["instance"] for c in top5], ["G-test-0002-n50-k4", "G-test-0010-n45-k4"])

        # Nếu thêm một ứng viên gần trung vị hơn (0.022, diff=0.002), nó phải thắng dù chỉ số lớn hơn.
        table_with_closer = list(table) + [
            {"instance": "G-test-0099-n35-k3", "customers": 35, "d_w0": 1000.0, "d_w2": 990.0, "d_w4": 1002.0, "d_port10": 980.0, "port10_is_w0": False},
        ]
        chosen2, _, stats2 = figs.select_illustration_instance(table_with_closer, max_customers=60)
        # 6 giá trị >0: [0.01, 0.02, 0.02, 0.022, 0.03, 0.04] -> trung vị = 0.021; 0.022 cách 0.001 < 0.009.
        self.assertAlmostEqual(stats2["median_rel_diff_w4_vs_port10"], 0.021, places=12)
        self.assertEqual(chosen2["instance"], "G-test-0099-n35-k3")

    def test_pick_illustration_instance_from_csvs(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest_path = os.path.join(tmp, "manifest.csv")
            final_path = os.path.join(tmp, "pa1-final-test.csv")

            with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
                w = csv.writer(f)
                w.writerow(["instance", "split", "seed", "customers", "capacity", "total_demand", "k_min", "depot_mode", "customer_mode", "demand_mode", "r"])
                w.writerow(["G-test-0001-n75-k5", "test", 1, 75, 100, 300, 3, "E", "C", "UNIT", 5.0])
                w.writerow(["G-test-0002-n40-k3", "test", 2, 40, 100, 200, 2, "C", "R", "UNIT", 5.0])
                w.writerow(["G-test-0003-n50-k3", "test", 3, 50, 100, 250, 3, "E", "R", "UNIT", 5.0])
                w.writerow(["G-test-0004-n45-k3", "test", 4, 45, 100, 220, 3, "R", "C", "UNIT", 5.0])

            with open(final_path, "w", encoding="utf-8", newline="\n") as f:
                w = csv.writer(f)
                w.writerow(["instance", "method", "total_distance", "num_routes", "gap_pct", "d_over_d_w0", "method_time_ms"])
                rows = [
                    # n > 60, rel = 0.10
                    ("G-test-0001-n75-k5", "W0", 1000, 5), ("G-test-0001-n75-k5", "W2", 950, 5), ("G-test-0001-n75-k5", "W4", 1000, 5), ("G-test-0001-n75-k5", "portfolio_k10", 900, 4),
                    # port10 == W0 -> bị loại, rel = 0.02
                    ("G-test-0002-n40-k3", "W0", 1000, 3), ("G-test-0002-n40-k3", "W2", 1010, 3), ("G-test-0002-n40-k3", "W4", 1020, 3), ("G-test-0002-n40-k3", "portfolio_k10", 1000, 3),
                    # hợp lệ, rel = 0.03 -> gần trung vị 0.025 nhất
                    ("G-test-0003-n50-k3", "W0", 1000, 3), ("G-test-0003-n50-k3", "W2", 995, 3), ("G-test-0003-n50-k3", "W4", 1010, 4), ("G-test-0003-n50-k3", "portfolio_k10", 980, 3),
                    # hợp lệ, rel = 0.01 -> xa trung vị 0.025 hơn
                    ("G-test-0004-n45-k3", "W0", 1000, 3), ("G-test-0004-n45-k3", "W2", 995, 3), ("G-test-0004-n45-k3", "W4", 990, 4), ("G-test-0004-n45-k3", "portfolio_k10", 980, 3),
                ]
                for inst, m, d, r in rows:
                    w.writerow([inst, m, d, r, 1.0, 1.0, 0.1])

            chosen, _, stats = figs.pick_illustration_instance(
                final_path,
                manifest_path,
                portfolio_locked=None,
                matrix_npz=None,
                max_customers=60,
            )
            self.assertAlmostEqual(stats["median_rel_diff_w4_vs_port10"], 0.025, places=12)
            self.assertEqual(chosen["instance"], "G-test-0003-n50-k3")

    def test_find_w4_false_positive_edges(self):
        # Nghiệm PyVRP tốt nhất có 2 cạnh khách-khách: (1, 2) và (3, 4) -> k = n - m = 2.
        best_routes = [[1, 2], [3, 4]]
        pairs = np.array([[1, 2], [1, 3], [2, 4], [3, 4]], dtype=np.int64)
        # Top-2 theo p là (1, 3) (FP) và (1, 2) (TP).
        p_scores = np.array([0.8, 0.9, 0.2, 0.5], dtype=np.float64)
        fp_edges, k = figs.find_w4_false_positive_edges(pairs, p_scores, best_routes)
        self.assertEqual(k, 2)
        self.assertEqual(fp_edges, [(1, 3)])

    def test_plot_precision_and_instance_smoke(self):
        with tempfile.TemporaryDirectory() as tmp:
            fig1_csv = os.path.join(tmp, "fig1.csv")
            with open(fig1_csv, "w", encoding="utf-8", newline="\n") as f:
                w = csv.writer(f)
                w.writerow(["variant", "seed", "mean_precision_at_nm", "mean_d_over_d_w0"])
                pts = [
                    ("best_edges", 0, 1.0, 0.95),
                    ("w0", 0, 0.27, 1.00),
                    ("freq_sigma_0", 0, 0.95, 0.96),
                    ("freq_sigma_0.1", 0, 0.94, 0.97),
                    ("freq_sigma_0.2", 0, 0.90, 1.03),
                    ("freq_sigma_0.3", 0, 0.74, 1.41),
                    ("s0_unif", 0, 0.27, 1.01),
                    ("neg_dist", 0, 0.49, 1.12),
                    ("p_only", 0, 0.58, 1.16),
                    ("w4_best", 0, 0.29, 0.997),
                ]
                w.writerows(pts)

            p_png = os.path.join(tmp, "prec.png")
            p_svg = os.path.join(tmp, "prec.svg")
            info1 = figs.plot_precision_figure(fig1_csv, p_png, p_svg, dpi=150)
            self.assertGreater(info1["png_bytes"], 0)
            self.assertLess(info1["png_bytes"], figs.MAX_PNG_BYTES)
            self.assertTrue(os.path.isfile(p_svg))
            with open(p_svg, "rb") as f:
                svg_bytes = f.read()
                self.assertNotIn(b"\r\n", svg_bytes)
                svg_text = svg_bytes.decode("utf-8")
                self.assertIn("best_edges (cạnh của nghiệm PyVRP tốt nhất)", svg_text)
                self.assertNotIn("tối ưu", svg_text.lower())

            vrp = feat.VrpInstance(
                name="toy",
                capacity=10,
                coords=np.array([[0.0, 0.0], [10.0, 0.0], [10.0, 10.0], [0.0, 10.0]]),
                demands=np.array([0, 3, 4, 5]),
            )
            meta = {"instance": "toy", "customers": 3, "depot_mode": "E", "customer_mode": "C"}
            sols = {
                "W0": {"total_distance": 40, "num_routes": 2, "routes": [[0, 1, 2, 0], [0, 3, 0]]},
                "W2": {"total_distance": 42, "num_routes": 2, "routes": [[0, 1, 0], [0, 2, 3, 0]]},
                "W4": {"total_distance": 44, "num_routes": 2, "routes": [[0, 1, 3, 0], [0, 2, 0]]},
                "portfolio_k10": {"total_distance": 38, "num_routes": 2, "routes": [[0, 1, 2, 0], [0, 3, 0]]},
                "portfolio_k10_config": {"rank": 2, "col_idx": 6258, "lambda": 1.5, "mu": 0.4, "nu": 0.0},
            }
            i_png = os.path.join(tmp, "inst.png")
            i_svg = os.path.join(tmp, "inst.svg")
            info2 = figs.plot_instance_routes_figure(
                vrp, meta, sols, i_png, i_svg, dpi=125, w4_fp_edges=[(1, 3)]
            )
            self.assertGreater(info2["png_bytes"], 0)
            self.assertLess(info2["png_bytes"], figs.MAX_PNG_BYTES)
            self.assertTrue(os.path.isfile(i_svg))
            with open(i_svg, "rb") as f:
                i_svg_bytes = f.read()
                self.assertNotIn(b"\r\n", i_svg_bytes)
                self.assertIn("Dương tính giả", i_svg_bytes.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
