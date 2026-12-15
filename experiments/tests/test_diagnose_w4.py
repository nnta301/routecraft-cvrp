#!/usr/bin/env python3
"""Kiểm thử đơn vị cho quy trình chẩn đoán W4 trong diagnose_w4.py."""

import csv
import json
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pa1"))

import diagnose_w4 as diag  # noqa: E402
import features as feat  # noqa: E402


class _DummyClassifier:
    """Bộ phân loại giả tất định trả về xác suất lớp 1 theo cột đặc trưng cho kiểm thử."""

    def __init__(self):
        self.classes_ = np.array([0, 1], dtype=np.int64)

    def predict_proba(self, X):
        p1 = np.clip(0.9 - 0.5 * X[:, diag.DIJ_OVER_DBAR_INDEX], 0.05, 0.95)
        return np.column_stack((1.0 - p1, p1))


def _tiny_vrp_text(name="tiny-diag"):
    """Tạo nội dung tệp .vrp nhỏ 5 khách hàng (EUC_2D) có nhiều cặp s0 > 0."""
    return "\n".join([
        f"NAME : {name}",
        "TYPE : CVRP",
        "DIMENSION : 6",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        "CAPACITY : 10",
        "NODE_COORD_SECTION",
        "1 0 0",
        "2 10 0",
        "3 12 2",
        "4 0 10",
        "5 2 12",
        "6 -8 6",
        "DEMAND_SECTION",
        "1 0",
        "2 3",
        "3 3",
        "4 3",
        "5 3",
        "6 4",
        "DEPOT_SECTION",
        "1",
        "-1",
        "EOF",
        "",
    ])


class DiagnoseW4Test(unittest.TestCase):
    """Kiểm thử xây dựng điểm từng biến thể, precision@k, đồng nhất thức và cơ chế resume."""

    def test_variant_score_construction_on_tiny_instance(self):
        """Kiểm tra công thức điểm, thứ tự ưu tiên và phá hòa cho toàn bộ biến thể trên instance nhỏ."""
        inst = feat.parse_vrp_text(_tiny_vrp_text())
        extracted = feat.extract_instance_features(inst)
        X = extracted["X"]
        pairs = extracted["pairs"]
        s0_norm = X[:, feat.S0_OVER_DBAR_INDEX]
        dij_norm = X[:, diag.DIJ_OVER_DBAR_INDEX]
        m = int(pairs.shape[0])
        self.assertGreaterEqual(m, 4)

        y_best = np.zeros(m, dtype=np.int8)
        y_best[0] = 1
        y_best[-1] = 1
        freq = np.linspace(0.0, 1.0, m)
        p_clipped = np.linspace(0.2, 0.95, m)
        w4_scores = s0_norm + 0.1 * p_clipped

        specs = {spec.name: spec for spec in diag.build_variant_specs()}

        # best_edges: cạnh đúng nhận 10 + s0/dbar, còn lại nhận s0/dbar.
        sc_best = diag.compute_variant_scores(
            specs["best_edges"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        expected_best = np.where(y_best == 1, 10.0 + s0_norm, s0_norm)
        np.testing.assert_allclose(sc_best, expected_best, rtol=1e-12, atol=1e-12)
        self.assertGreater(float(np.min(sc_best[y_best == 1])), float(np.max(sc_best[y_best == 0])))

        # w0: đúng bằng s0/dbar.
        sc_w0 = diag.compute_variant_scores(
            specs["w0"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        np.testing.assert_allclose(sc_w0, s0_norm, rtol=1e-12, atol=1e-12)

        # freq_sigma_0: freq + 1e-9 * s0/dbar.
        sc_f0 = diag.compute_variant_scores(
            specs["freq_sigma_0"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        np.testing.assert_allclose(sc_f0, freq + 1e-9 * s0_norm, rtol=1e-12, atol=1e-12)

        # freq_sigma_0.2: tất định theo seed, khác nhau giữa seed 0 và seed 1, và cùng chuẩn hóa nhiễu với sigma=0.1.
        sc_f01_s0 = diag.compute_variant_scores(
            specs["freq_sigma_0.1"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        sc_f02_s0 = diag.compute_variant_scores(
            specs["freq_sigma_0.2"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        sc_f02_s0_repeat = diag.compute_variant_scores(
            specs["freq_sigma_0.2"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        sc_f02_s1 = diag.compute_variant_scores(
            specs["freq_sigma_0.2"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=1
        )
        np.testing.assert_array_equal(sc_f02_s0, sc_f02_s0_repeat)
        self.assertFalse(np.allclose(sc_f02_s0, sc_f02_s1))
        # Dùng chung nhiễu chuẩn cho cùng (seed, instance): (sc_0.2 - sc_0) == 2 * (sc_0.1 - sc_0).
        np.testing.assert_allclose(sc_f02_s0 - sc_f0, 2.0 * (sc_f01_s0 - sc_f0), rtol=1e-12, atol=1e-12)

        # s0_unif: nằm trong [s0_norm, s0_norm + 0.1 + tie] và khác nhau giữa các seed.
        sc_u0 = diag.compute_variant_scores(
            specs["s0_unif"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        sc_u1 = diag.compute_variant_scores(
            specs["s0_unif"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=1
        )
        self.assertTrue(np.all(sc_u0 >= s0_norm))
        self.assertTrue(np.all(sc_u0 <= s0_norm + 0.1 + 1e-8))
        self.assertFalse(np.allclose(sc_u0, sc_u1))

        # neg_dist: -dij/dbar + 1e-9 * s0/dbar (giữ đúng thứ tự -dij và phá hòa bằng s0/dbar).
        sc_neg = diag.compute_variant_scores(
            specs["neg_dist"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        np.testing.assert_allclose(sc_neg, -dij_norm + 1e-9 * s0_norm, rtol=1e-12, atol=1e-12)

        # p_only: p + 1e-9 * s0/dbar.
        sc_p = diag.compute_variant_scores(
            specs["p_only"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        np.testing.assert_allclose(sc_p, p_clipped + 1e-9 * s0_norm, rtol=1e-12, atol=1e-12)

        # w4_best: giữ nguyên điểm đọc từ CSV.
        sc_w4 = diag.compute_variant_scores(
            specs["w4_best"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny",
            seed=0, w4_best_scores=w4_scores,
        )
        np.testing.assert_array_equal(sc_w4, w4_scores)

        # two_phase_0.5: mọi cặp có p >= 0.5 xếp trước hoàn toàn mọi cặp p < 0.5;
        # nhóm trên xếp theo p giảm dần, nhóm dưới xếp theo s0 giảm dần.
        sc_tp = diag.compute_variant_scores(
            specs["two_phase_0.5"], s0_norm, dij_norm, y_best, freq, p_clipped, "tiny", seed=0
        )
        high = p_clipped >= 0.5
        low = ~high
        self.assertTrue(np.any(high) and np.any(low))
        self.assertGreater(float(np.min(sc_tp[high])), float(np.max(sc_tp[low])))
        np.testing.assert_allclose(sc_tp[low], s0_norm[low], rtol=1e-12, atol=1e-12)
        high_order = np.argsort(-sc_tp[high])
        high_p = p_clipped[high][high_order]
        self.assertTrue(np.all(np.diff(high_p) <= 1e-12))

    def test_precision_at_k_with_tie_breaking(self):
        """Kiểm tra precision@k tuân thủ thứ tự score giảm dần và phá hòa (i, j) tăng dần."""
        pairs = np.array([[1, 4], [1, 2], [2, 3], [1, 3], [3, 4]], dtype=np.int32)
        # (1, 2) và (1, 4) hòa điểm 0.8 -> (1, 2) phải đứng trước (1, 4).
        scores = np.array([0.8, 0.8, 0.9, 0.5, 0.1], dtype=np.float64)
        y_true = np.array([0, 1, 1, 1, 0], dtype=np.int8)

        # Thứ tự: (2, 3)[1], (1, 2)[1], (1, 4)[0], (1, 3)[1], (3, 4)[0]
        self.assertAlmostEqual(diag.compute_precision_at_k(pairs, scores, y_true, k=1), 1.0)
        self.assertAlmostEqual(diag.compute_precision_at_k(pairs, scores, y_true, k=2), 1.0)
        self.assertAlmostEqual(diag.compute_precision_at_k(pairs, scores, y_true, k=3), 2.0 / 3.0)
        self.assertAlmostEqual(diag.compute_precision_at_k(pairs, scores, y_true, k=4), 3.0 / 4.0)

    def test_solution_accounting_identity_exact_and_error_detection(self):
        """Kiểm tra đồng nhất thức D = sum(2*d0i) - sum(s0_merges) cho nghiệm nhiều tuyến và tuyến đơn."""
        inst = feat.parse_vrp_text(_tiny_vrp_text())
        dm = feat.compute_distance_matrix(inst.coords)
        # 3 tuyến: [0, 1, 2, 0], [0, 3, 4, 0], [0, 5, 0] -> n=5, m=3, 2 phép ghép (1,2) và (3,4).
        routes = [[0, 1, 2, 0], [0, 3, 4, 0], [0, 5, 0]]
        true_dist = (
            int(dm[0, 1] + dm[1, 2] + dm[2, 0])
            + int(dm[0, 3] + dm[3, 4] + dm[4, 0])
            + int(dm[0, 5] + dm[5, 0])
        )
        acc = diag.compute_solution_accounting(routes, dm, true_dist)
        self.assertEqual(acc["num_routes"], 3)
        self.assertEqual(acc["num_merges"], 2)
        self.assertEqual(acc["reconstructed_distance"], true_dist)
        self.assertEqual(acc["identity_abs_error"], 0)
        self.assertEqual(acc["sum_2d0"] - acc["sum_s0_merges"], true_dist)

        # Nếu khoảng cách báo cáo lệch 3 đơn vị, identity_abs_error phải bằng 3.
        acc_bad = diag.compute_solution_accounting(routes, dm, true_dist + 3)
        self.assertEqual(acc_bad["identity_abs_error"], 3)

    def test_best_edges_check_stop_and_pass_conditions(self):
        """Kiểm tra điều kiện dừng khi best_edges có D > best_cost không do cạnh s0 <= 0."""
        inst_records = [
            {"instance": "I1", "best_cost": 100.0, "num_best_edges_s0_le0": 0},
            {"instance": "I2", "best_cost": 200.0, "num_best_edges_s0_le0": 1},
        ]
        # Trường hợp đạt: I1 bằng best_cost, I2 vượt 1 đơn vị nhưng có cạnh s0 <= 0 và trung vị <= 0.5%.
        eff_ok = {
            ("best_edges", 0, "I1"): {"total_distance": "100"},
            ("best_edges", 0, "I2"): {"total_distance": "201"},
        }
        chk_ok = diag.evaluate_best_edges_check(inst_records, eff_ok)
        self.assertFalse(chk_ok["failed"])
        self.assertEqual(chk_ok["num_instances_gt_best"], 1)
        self.assertEqual(chk_ok["num_unexplained_gt_best"], 0)

        # Trường hợp dừng: I1 vượt best_cost dù không có cạnh s0 <= 0.
        eff_fail = {
            ("best_edges", 0, "I1"): {"total_distance": "102"},
            ("best_edges", 0, "I2"): {"total_distance": "200"},
        }
        chk_fail = diag.evaluate_best_edges_check(inst_records, eff_fail)
        self.assertTrue(chk_fail["failed"])
        self.assertEqual(chk_fail["num_unexplained_gt_best"], 1)
        self.assertEqual(chk_fail["examples"][0]["instance"], "I1")

    def test_mini_pipeline_and_resume_skips_ok_and_reruns_error(self):
        """Kiểm tra chạy pipeline mini, đồng nhất thức sai số 0 và cơ chế resume bỏ qua dòng ok."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            val_dir = os.path.join(inst_dir, "val")
            labels_dir = os.path.join(tmp, "labels")
            labels_val_dir = os.path.join(labels_dir, "val")
            w4_dir = os.path.join(tmp, "w4")
            w4_scores_val = os.path.join(w4_dir, "scores", "val")
            out_dir = os.path.join(tmp, "diag")
            for path in (val_dir, labels_val_dir, w4_scores_val, out_dir):
                os.makedirs(path, exist_ok=True)

            inst_name = "G-val-0000-n5-k2"
            vrp_path = os.path.join(val_dir, f"{inst_name}.vrp")
            with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(_tiny_vrp_text(inst_name))

            inst = feat.parse_vrp_file(vrp_path)
            dm = feat.compute_distance_matrix(inst.coords)
            best_routes = [[1, 2], [3, 4], [5]]
            best_cost = (
                int(dm[0, 1] + dm[1, 2] + dm[2, 0])
                + int(dm[0, 3] + dm[3, 4] + dm[4, 0])
                + int(dm[0, 5] + dm[5, 0])
            )
            label_payload = {
                "instance": inst_name,
                "split": "val",
                "customers": 5,
                "best_cost": best_cost,
                "best_routes": best_routes,
                "edges": [[1, 2, 1.0], [3, 4, 1.0], [2, 3, 0.3333333333333333]],
            }
            with open(os.path.join(labels_val_dir, f"{inst_name}.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump(label_payload, f)

            # Xây cache features_val.npz, model.pkl, w4.json, scores/val/<inst>.csv và eval-runs.csv.
            val_ds = feat.build_split_dataset(inst_dir, "val", labels_dir=labels_dir, include_labels=True)
            feat.save_dataset_npz(os.path.join(w4_dir, "features_val.npz"), val_ds)

            model = _DummyClassifier()
            with open(os.path.join(w4_dir, "model.pkl"), "wb") as f:
                pickle.dump(model, f)
            with open(os.path.join(w4_dir, "w4.json"), "w", encoding="utf-8", newline="\n") as f:
                json.dump({"chosen": {"model_type": "classifier"}}, f)

            s0_norm = val_ds["X"][:, feat.S0_OVER_DBAR_INDEX]
            p_dummy = model.predict_proba(val_ds["X"])[:, 1]
            feat.write_score_csv(
                os.path.join(w4_scores_val, f"{inst_name}.csv"),
                num_customers=5,
                candidate_pairs=val_ds["pairs"],
                candidate_scores=s0_norm + 0.1 * p_dummy,
            )

            eval_runs_csv = os.path.join(tmp, "eval_runs.csv")
            with open(eval_runs_csv, "w", encoding="utf-8", newline="\n") as f:
                writer = csv.DictWriter(
                    f,
                    fieldnames=["split", "instance", "method", "total_distance", "num_routes", "construct_ms", "status"],
                    lineterminator="\n",
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "split": "val",
                        "instance": inst_name,
                        "method": "W0",
                        "total_distance": str(best_cost),
                        "num_routes": "3",
                        "construct_ms": "0.1",
                        "status": "ok",
                    }
                )

            calls = []

            def fake_solver(exe, vpath, method_args, timeout=60.0, expected_mask=None, verify_state=None):
                calls.append((vpath, tuple(method_args)))
                return {
                    "status": "ok",
                    "total_distance": float(best_cost),
                    "num_routes": 3,
                    "construct_ms": 0.12,
                    "routes": [[0, 1, 2, 0], [0, 3, 4, 0], [0, 5, 0]],
                }

            # Lần 1: chạy đủ 28 lượt (13 biến thể, gồm 3*3 seed freq + 10 seed s0_unif + 9 đơn).
            summary1 = diag.run_diagnosis(
                instances_dir=inst_dir,
                labels_dir=labels_dir,
                w4_dir=w4_dir,
                eval_runs_csv=eval_runs_csv,
                out_dir=out_dir,
                exe="fake-exe",
                jobs=2,
                no_pin=True,
                solver_fn=fake_solver,
            )
            self.assertEqual(len(calls), 28)
            self.assertEqual(summary1["max_identity_abs_error"], 0)
            self.assertFalse(summary1["best_edges_check"]["failed"])
            for fname in ("runs.csv", "metrics.csv", "fig1_points.csv", "summary.md", "summary.json"):
                self.assertTrue(os.path.isfile(os.path.join(out_dir, fname)), f"Thiếu đầu ra {fname}")

            # Lần 2 (resume): toàn bộ đã ok -> solver không bị gọi thêm lần nào.
            calls.clear()
            summary2 = diag.run_diagnosis(
                instances_dir=inst_dir,
                labels_dir=labels_dir,
                w4_dir=w4_dir,
                eval_runs_csv=eval_runs_csv,
                out_dir=out_dir,
                exe="fake-exe",
                jobs=2,
                no_pin=True,
                solver_fn=fake_solver,
            )
            self.assertEqual(len(calls), 0)
            self.assertEqual(summary2["max_identity_abs_error"], 0)

            # Lần 3: ghi thêm 1 dòng lỗi cho (neg_dist, 0, inst_name) -> resume chỉ chạy lại đúng 1 lượt đó.
            runs_csv = os.path.join(out_dir, "runs.csv")
            with open(runs_csv, "a", encoding="utf-8", newline="\n") as f:
                writer = csv.DictWriter(f, fieldnames=diag.RUNS_COLUMNS, lineterminator="\n")
                writer.writerow(
                    {
                        "variant": "neg_dist",
                        "seed": "0",
                        "instance": inst_name,
                        "total_distance": "",
                        "num_routes": "",
                        "num_merges": "",
                        "sum_2d0": "",
                        "sum_s0_merges": "",
                        "identity_abs_error": "",
                        "construct_ms": "",
                        "status": "error",
                    }
                )
            calls.clear()
            diag.run_diagnosis(
                instances_dir=inst_dir,
                labels_dir=labels_dir,
                w4_dir=w4_dir,
                eval_runs_csv=eval_runs_csv,
                out_dir=out_dir,
                exe="fake-exe",
                jobs=2,
                no_pin=True,
                solver_fn=fake_solver,
            )
            self.assertEqual(len(calls), 1)


if __name__ == "__main__":
    unittest.main()
