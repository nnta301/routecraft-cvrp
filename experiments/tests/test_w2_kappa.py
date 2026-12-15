#!/usr/bin/env python3
"""Kiểm thử đơn vị cho quy trình W2 + kappa * dbar * p trong w2_kappa.py."""

import csv
import json
import math
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pa1"))

import features as feat  # noqa: E402
import w2_kappa as wk  # noqa: E402


class _DummyClassifier:
    """Bộ phân loại giả tất định dùng cho kiểm thử đầu cuối không cần huấn luyện thật."""

    def __init__(self):
        self.classes_ = np.array([0, 1], dtype=np.int64)

    def predict_proba(self, X):
        p1 = np.clip(0.85 - 0.35 * X[:, 2], 0.05, 0.95)
        return np.column_stack((1.0 - p1, p1))


def _hand_tiny_vrp_text():
    """Tạo instance 4 khách hàng có tọa độ nguyên đơn giản để kiểm chứng W1 bằng tay.

    Depot (node 0): (0, 0), demand 0
    Khách 1: (3, 4), demand 2  -> d(0, 1) = 5
    Khách 2: (6, 8), demand 4  -> d(0, 2) = 10
    Khách 3: (-3, 4), demand 6 -> d(0, 3) = 5
    Khách 4: (0, -5), demand 8 -> d(0, 4) = 5
    Các khoảng cách cặp:
    - d(1, 2) = hypot(3, 4) = 5   -> s0 = 5 + 10 - 5 = 10 > 0 (ứng viên)
    - d(1, 3) = hypot(6, 0) = 6   -> s0 = 5 + 5 - 6 = 4 > 0 (ứng viên)
    - d(1, 4) = hypot(3, 9) = 9.4868 -> round = 9 -> s0 = 5 + 5 - 9 = 1 > 0 (ứng viên)
    - d(2, 3) = hypot(9, 4) = 9.8489 -> round = 10 -> s0 = 10 + 5 - 10 = 5 > 0 (ứng viên)
    - d(2, 4) = hypot(6, 13) = 14.3178 -> round = 14 -> s0 = 10 + 5 - 14 = 1 > 0 (ứng viên)
    - d(3, 4) = hypot(3, 9) = 9.4868 -> round = 9 -> s0 = 5 + 5 - 9 = 1 > 0 (ứng viên)
    mean_demand = (2 + 4 + 6 + 8) / 4 = 5.0
    dbar = (5 + 10 + 5 + 5) / 4 = 6.25
    """
    return "\n".join([
        "NAME : tiny-hand",
        "TYPE : CVRP",
        "DIMENSION : 5",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        "CAPACITY : 20",
        "NODE_COORD_SECTION",
        "1 0 0",
        "2 3 4",
        "3 6 8",
        "4 -3 4",
        "5 0 -5",
        "DEMAND_SECTION",
        "1 0",
        "2 2",
        "3 4",
        "4 6",
        "5 8",
        "DEPOT_SECTION",
        "1",
        "-1",
        "EOF",
        "",
    ])


def _collinear_opposite_vrp_text():
    """Tạo instance có cặp thẳng hàng qua depot (s0 = 0) để kiểm tra quy tắc lọc s0 > 0."""
    return "\n".join([
        "NAME : tiny-collinear",
        "TYPE : CVRP",
        "DIMENSION : 4",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        "CAPACITY : 10",
        "NODE_COORD_SECTION",
        "1 0 0",
        "2 4 0",
        "3 -4 0",
        "4 0 3",
        "DEMAND_SECTION",
        "1 0",
        "2 2",
        "3 2",
        "4 2",
        "DEPOT_SECTION",
        "1",
        "-1",
        "EOF",
        "",
    ])


class W2KappaTest(unittest.TestCase):
    """Kiểm thử công thức điểm W1/W2, thứ tự kappa = 0, thống kê val và pipeline đầu cuối."""

    def test_w1_score_matches_hand_computed_values(self):
        """Kiểm chứng điểm W1 Python khớp tuyệt đối với giá trị tính tay trên instance 4 khách hàng."""
        inst = feat.parse_vrp_text(_hand_tiny_vrp_text())
        lam, mu, nu = 1.169, 0.165, 1.141
        res = wk.compute_w1_candidate_scores(inst, lam, mu, nu)

        self.assertEqual(res["num_customers"], 4)
        self.assertAlmostEqual(res["mean_demand"], 5.0, places=12)
        self.assertAlmostEqual(res["dbar"], 6.25, places=12)

        expected_pairs = np.array([[1, 2], [1, 3], [1, 4], [2, 3], [2, 4], [3, 4]], dtype=np.int32)
        np.testing.assert_array_equal(res["pairs"], expected_pairs)

        # Kiểm chứng từng cặp bằng công thức C++: d0i + d0j - lam*dij + mu*|d0i - d0j| + nu*(qi + qj)/mean_demand.
        hand_cases = [
            (5.0, 10.0, 5.0, 6.0),    # (1, 2)
            (5.0, 5.0, 6.0, 8.0),     # (1, 3)
            (5.0, 5.0, 9.0, 10.0),    # (1, 4)
            (10.0, 5.0, 10.0, 10.0),  # (2, 3)
            (10.0, 5.0, 14.0, 12.0),  # (2, 4)
            (5.0, 5.0, 9.0, 14.0),    # (3, 4)
        ]
        expected_scores = np.array(
            [
                d0i + d0j - lam * dij + mu * abs(d0i - d0j) + (nu * pd) / 5.0
                for d0i, d0j, dij, pd in hand_cases
            ],
            dtype=np.float64,
        )
        np.testing.assert_allclose(res["w1_scores"], expected_scores, rtol=0.0, atol=1e-12)

    def test_w1_excludes_non_positive_savings_and_handles_zero_demand(self):
        """Cặp có s0 <= 0 phải bị loại; khi mean_demand == 0 số hạng nu bị bỏ qua đúng như C++."""
        inst = feat.parse_vrp_text(_collinear_opposite_vrp_text())
        # Cặp (1, 2) đối xứng qua depot: d(0,1)=4, d(0,2)=4, d(1,2)=8 -> s0=0 phải bị loại.
        res = wk.compute_w1_candidate_scores(inst, 1.169, 0.165, 1.141)
        pairs_list = [tuple(row) for row in res["pairs"].tolist()]
        self.assertNotIn((1, 2), pairs_list)
        self.assertIn((1, 3), pairs_list)
        self.assertIn((2, 3), pairs_list)

        # Trường hợp mọi nhu cầu bằng 0 -> mean_demand == 0 -> không chia 0, số hạng nu = 0.
        zero_dem_inst = feat.VrpInstance(
            name=inst.name,
            capacity=inst.capacity,
            coords=inst.coords,
            demands=np.zeros_like(inst.demands),
        )
        res_zero = wk.compute_w1_candidate_scores(zero_dem_inst, 1.2, 0.3, 1.5)
        res_nu0 = wk.compute_w1_candidate_scores(zero_dem_inst, 1.2, 0.3, 0.0)
        self.assertEqual(res_zero["mean_demand"], 0.0)
        np.testing.assert_array_equal(res_zero["w1_scores"], res_nu0["w1_scores"])

    def test_kappa_zero_ordering_equals_w1_ordering_and_positive_kappa_shifts(self):
        """Thứ tự ghép khi kappa = 0 phải trùng hệt thứ tự W1 (kể cả phá hòa); kappa > 0 cộng đúng kappa*dbar*p."""
        inst = feat.parse_vrp_text(_hand_tiny_vrp_text())
        w1 = wk.compute_w1_candidate_scores(inst, 1.169, 0.165, 1.141)
        p = np.array([0.9, 0.1, 0.8, 0.2, 0.7, 0.3], dtype=np.float64)

        scores_k0 = wk.compute_w2_kappa_scores(w1["w1_scores"], w1["dbar"], p, 0.0)
        np.testing.assert_array_equal(scores_k0, w1["w1_scores"])
        order_w1 = wk.sort_candidate_order(w1["pairs"], w1["w1_scores"])
        order_k0 = wk.sort_candidate_order(w1["pairs"], scores_k0)
        np.testing.assert_array_equal(order_k0, order_w1)

        # Kiểm tra phá hòa trên cặp điểm bằng nhau: i nhỏ hơn trước, rồi j nhỏ hơn trước.
        tied_pairs = np.array([[1, 3], [1, 2], [2, 3]], dtype=np.int32)
        tied_scores = np.array([5.0, 5.0, 5.0], dtype=np.float64)
        tied_order = wk.sort_candidate_order(tied_pairs, tied_scores)
        np.testing.assert_array_equal(tied_pairs[tied_order], np.array([[1, 2], [1, 3], [2, 3]]))

        # Kiểm tra kappa = 0.2 cộng đúng 0.2 * dbar * p.
        scores_k02 = wk.compute_w2_kappa_scores(w1["w1_scores"], w1["dbar"], p, 0.2)
        np.testing.assert_allclose(scores_k02 - w1["w1_scores"], 0.2 * w1["dbar"] * p, rtol=0.0, atol=1e-12)

    def test_selection_rule_and_stop_criterion(self):
        """Kiểm tra quy tắc chọn argmin mean(D/D_W0), phá hòa kappa nhỏ hơn và ngưỡng dừng 0.1%."""
        names = [f"inst-{i}" for i in range(6)]
        w0 = {n: 1000.0 for n in names}
        w2 = {n: 990.0 for n in names}
        routes = {n: 3 for n in names}

        # kappa=0 khớp W2; kappa=0.05 cải thiện 0.05% (< 0.1% -> no gain); kappa=0.1 hòa 0.05.
        m0 = wk.compute_kappa_metrics(0.0, w2, routes, w0, w2, names)
        d005 = {n: 989.5 for n in names}
        m005 = wk.compute_kappa_metrics(0.05, d005, routes, w0, w2, names)
        m010 = wk.compute_kappa_metrics(0.1, d005, routes, w0, w2, names)

        self.assertEqual((m0["wins_vs_w2"], m0["ties_vs_w2"], m0["losses_vs_w2"]), (0, 6, 0))
        self.assertEqual(m0["wilcoxon_p_one_sided"], 1.0)
        self.assertEqual((m005["wins_vs_w2"], m005["ties_vs_w2"], m005["losses_vs_w2"]), (6, 0, 0))
        self.assertLess(m005["wilcoxon_p_one_sided"], 0.05)

        chosen, verdict, detail = wk.select_best_kappa([m0, m010, m005])
        self.assertEqual(chosen["kappa"], 0.05)
        self.assertEqual(verdict, "no_gain")
        self.assertIn("no gain", detail)

        # Nếu kappa=0 nhỏ nhất (hoặc hòa tốt nhất), kết luận "p adds nothing".
        chosen_zero, verdict_zero, detail_zero = wk.select_best_kappa([m0, wk.compute_kappa_metrics(0.2, w0, routes, w0, w2, names)])
        self.assertEqual(chosen_zero["kappa"], 0.0)
        self.assertEqual(verdict_zero, "no_gain")
        self.assertIn("p adds nothing", detail_zero)

        # Nếu cải thiện >= 0.1%, kết luận gain.
        d_good = {n: 985.0 for n in names}
        m_good = wk.compute_kappa_metrics(0.2, d_good, routes, w0, w2, names)
        chosen_good, verdict_good, _ = wk.select_best_kappa([m0, m_good])
        self.assertEqual(chosen_good["kappa"], 0.2)
        self.assertEqual(verdict_good, "gain")

    def test_end_to_end_pipeline_resume_and_zero_test_solves(self):
        """Kiểm tra pipeline đầy đủ trên thư mục tạm: resume, sanity kappa=0, ghi tệp điểm test và 0 lượt giải test."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            w4_dir = os.path.join(tmp, "w4")
            out_dir = os.path.join(tmp, "out")
            os.makedirs(os.path.join(inst_dir, "val"), exist_ok=True)
            os.makedirs(os.path.join(inst_dir, "test"), exist_ok=True)
            os.makedirs(w4_dir, exist_ok=True)

            val_names = ["G-val-0000", "G-val-0001"]
            test_names = ["G-test-0000", "G-test-0001", "G-test-0002"]
            vrp_text = _hand_tiny_vrp_text()
            for name in val_names:
                with open(os.path.join(inst_dir, "val", f"{name}.vrp"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(vrp_text.replace("tiny-hand", name))
            for name in test_names:
                with open(os.path.join(inst_dir, "test", f"{name}.vrp"), "w", encoding="utf-8", newline="\n") as f:
                    f.write(vrp_text.replace("tiny-hand", name))

            val_ds = feat.build_split_dataset(inst_dir, "val", labels_dir=None, include_labels=False)
            test_ds = feat.build_split_dataset(inst_dir, "test", labels_dir=None, include_labels=False)
            feat.save_dataset_npz(os.path.join(w4_dir, "features_val.npz"), val_ds)
            feat.save_dataset_npz(os.path.join(w4_dir, "features_test.npz"), test_ds)

            with open(os.path.join(w4_dir, "model.pkl"), "wb") as f:
                pickle.dump(_DummyClassifier(), f)
            with open(os.path.join(w4_dir, "w4.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump({"chosen": {"model_type": "classifier", "candidate_id": "dummy_clf"}}, f)

            eval_runs = os.path.join(tmp, "eval_runs.csv")
            with open(eval_runs, "w", encoding="utf-8", newline="\n") as f:
                writer = csv.writer(f, lineterminator="\n")
                writer.writerow(["split", "instance", "method", "total_distance", "num_routes", "construct_ms", "status"])
                for name in val_names:
                    writer.writerow(["val", name, "W0", "100", "2", "0.1", "ok"])
                    writer.writerow(["val", name, "W2", "98", "2", "0.1", "ok"])
                    writer.writerow(["val", name, "W4", "99", "2", "0.1", "ok"])

            called_vrps = []

            def fake_solver(exe, vrp_path, method_args, timeout=60.0, expected_mask=None, verify_state=None):
                called_vrps.append(vrp_path)
                # Không bao giờ được gọi solver cho tập test.
                self.assertNotIn(os.path.join("instances", "test"), vrp_path)
                score_path = method_args[method_args.index("--scores") + 1]
                # kappa_0 trả đúng 98 khớp W2; kappa_0.1 trả 96 tốt hơn.
                dist = 96.0 if "kappa_0.1" in score_path else 98.0
                return {"status": "ok", "total_distance": dist, "num_routes": 2, "construct_ms": 0.05}

            parser = wk.build_arg_parser()
            args = parser.parse_args([
                "--instances", inst_dir,
                "--w4-dir", w4_dir,
                "--eval-runs", eval_runs,
                "--out", out_dir,
                "--kappas", "0", "0.1",
                "--jobs", "1",
                "--no-pin",
                "--write-test-scores",
            ])

            res1 = wk.run_pipeline(args, solver_fn=fake_solver)
            self.assertEqual(len(called_vrps), 4)  # 2 kappa x 2 val instances
            self.assertEqual(res1["sanity_k0_vs_w2"]["exact_matches"], 2)
            self.assertEqual(res1["sanity_k0_vs_w2"]["mismatch_count"], 0)
            self.assertEqual(res1["chosen_kappa"], 0.1)
            self.assertEqual(res1["verdict"], "gain")
            self.assertEqual(res1["test_scores"]["test_solves"], 0)
            self.assertEqual(res1["test_scores"]["num_files"], 3)

            # Kiểm tra tệp điểm test hợp lệ đúng định dạng cw-scores (n=4 -> 6 cặp + 1 header = 7 dòng).
            for name in test_names:
                csv_path = os.path.join(out_dir, "scores", "test", f"{name}.csv")
                self.assertTrue(os.path.isfile(csv_path))
                with open(csv_path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
                self.assertEqual(lines[0], "i,j,score")
                self.assertEqual(len(lines), 1 + (4 * 3) // 2)

            # Chạy lại để kiểm tra resume bỏ qua toàn bộ 4 lượt đã ok (0 lượt gọi solver mới).
            called_vrps.clear()
            res2 = wk.run_pipeline(args, solver_fn=fake_solver)
            self.assertEqual(len(called_vrps), 0)
            self.assertEqual(res2["val_run_stats"]["skipped_resume"], 4)
            self.assertEqual(res2["test_scores"]["test_solves"], 0)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "locked.json")))


if __name__ == "__main__":
    unittest.main()
