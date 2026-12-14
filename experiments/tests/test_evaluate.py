"""Kiểm thử đơn vị cho script đánh giá PA1 (experiments/pa1/evaluate.py)."""

import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import evaluate as ev  # noqa: E402


def _make_dummy_dataset(root, splits_map):
    """Tạo các tệp .vrp giả cho các split để kiểm thử."""
    for split, names in splits_map.items():
        split_dir = os.path.join(root, split)
        os.makedirs(split_dir, exist_ok=True)
        for name in names:
            vrp_path = os.path.join(split_dir, f"{name}.vrp")
            with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(f"NAME : {name}\nEOF\n")


def _write_reference_csv(path, rows):
    """Ghi tệp summary.csv tham chiếu PyVRP giả lập."""
    cols = ["instance", "split", "best_cost", "num_routes_best", "status"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


class EvaluateTest(unittest.TestCase):
    def test_gap_and_delta_formulas(self):
        """Kiểm tra chính xác công thức gap và Δ, kèm kiểm tra đầu vào không hợp lệ."""
        # gap = (D - ref) / ref * 100
        self.assertAlmostEqual(ev.compute_gap_pct(105.0, 100.0), 5.0, places=12)
        self.assertAlmostEqual(ev.compute_gap_pct(95.0, 100.0), -5.0, places=12)
        self.assertAlmostEqual(ev.compute_gap_pct(100.0, 100.0), 0.0, places=12)

        # Δ = (D_A - D_B) / D_B * 100 (âm nghĩa là A ngắn hơn B)
        self.assertAlmostEqual(ev.compute_delta_pct(98.0, 100.0), -2.0, places=12)
        self.assertAlmostEqual(ev.compute_delta_pct(104.0, 100.0), 4.0, places=12)
        self.assertAlmostEqual(ev.compute_delta_pct(250.0, 250.0), 0.0, places=12)

        with self.assertRaises(ValueError):
            ev.compute_gap_pct(100.0, 0.0)
        with self.assertRaises(ValueError):
            ev.compute_delta_pct(100.0, -5.0)
        with self.assertRaises(ValueError):
            ev.compute_delta_pct(0.0, 100.0)

    def test_method_args_definition(self):
        """Kiểm tra tham số dòng lệnh solver của từng phương pháp W0, W1-grid, W2, W4."""
        self.assertEqual(ev.build_method_args("W0", "val", "I1"), ["--method", "cw"])
        self.assertEqual(
            ev.build_method_args("W1-grid", "val", "I1"), ["--method", "cw-grid"]
        )
        self.assertEqual(
            ev.build_method_args("W2", "val", "I1"),
            [
                "--method",
                "cw",
                "--lambda",
                "1.169",
                "--mu",
                "0.165",
                "--nu",
                "1.141",
            ],
        )
        w4_args = ev.build_method_args("W4", "val", "G-val-0000", w4_scores_dir="scores")
        self.assertEqual(
            w4_args,
            [
                "--method",
                "cw-scores",
                "--scores",
                os.path.join("scores", "val", "G-val-0000.csv"),
            ],
        )
        with self.assertRaises(ValueError):
            ev.build_method_args("W4", "val", "G-val-0000", w4_scores_dir=None)

    def test_ties_and_wilcoxon_drops_zero_differences(self):
        """Kiểm tra đếm thắng/hòa/thua (hòa khi D bằng nhau) và bỏ hiệu 0 trong Wilcoxon."""
        dist_b = {f"I{i}": 100.0 for i in range(1, 9)}
        # 5 thắng, 2 hòa, 1 thua
        dist_a = {
            "I1": 95.0,
            "I2": 96.0,
            "I3": 97.0,
            "I4": 98.0,
            "I5": 99.0,
            "I6": 100.0,  # hòa
            "I7": 100.0,  # hòa
            "I8": 100.5,  # thua nhẹ
        }
        comp = ev.compute_paired_comparison("W4", "W2", dist_a, dist_b)
        self.assertEqual(comp["n"], 8)
        self.assertEqual(comp["wins"], 5)
        self.assertEqual(comp["ties"], 2)
        self.assertEqual(comp["losses"], 1)
        self.assertEqual(comp["wilcoxon_n_nonzero"], 6)
        self.assertAlmostEqual(comp["win_rate_non_tie"], 5 / 6, places=12)

        # Kiểm tra khớp với kết quả Wilcoxon chỉ trên 6 phần tử khác 0.
        nonzero_deltas = [-5.0, -4.0, -3.0, -2.0, -1.0, 0.5]
        w_nz = ev.wilcoxon_one_sided_less(nonzero_deltas)
        self.assertAlmostEqual(comp["p_raw"], w_nz["p_value"], places=12)
        self.assertLess(comp["p_raw"], 0.05)

        # Trường hợp toàn bộ hòa: không có hiệu khác 0 -> p = 1.0.
        all_ties = ev.compute_paired_comparison("W4", "W2", dist_b, dist_b)
        self.assertEqual(all_ties["wins"], 0)
        self.assertEqual(all_ties["ties"], 8)
        self.assertEqual(all_ties["losses"], 0)
        self.assertEqual(all_ties["wilcoxon_n_nonzero"], 0)
        self.assertEqual(all_ties["p_raw"], 1.0)
        self.assertIsNone(all_ties["win_rate_non_tie"])

    def test_holm_adjust_known_example(self):
        """Kiểm tra hiệu chỉnh Holm-Bonferroni trên ví dụ biết trước (gồm tính đơn điệu và chặn 1.0)."""
        # p = [0.04, 0.01, 0.03, 0.20], sắp xếp:
        # rank 0: idx 1, p=0.01 -> 4 * 0.01 = 0.04
        # rank 1: idx 2, p=0.03 -> 3 * 0.03 = 0.09 (max(0.04, 0.09) = 0.09)
        # rank 2: idx 0, p=0.04 -> 2 * 0.04 = 0.08 -> giữ đơn điệu max(0.09, 0.08) = 0.09
        # rank 3: idx 3, p=0.20 -> 1 * 0.20 = 0.20 (max(0.09, 0.20) = 0.20)
        adj = ev.holm_adjust([0.04, 0.01, 0.03, 0.20])
        expected = [0.09, 0.04, 0.09, 0.20]
        for got, exp in zip(adj, expected):
            self.assertAlmostEqual(got, exp, places=12)

        # Kiểm tra chặn trên ở 1.0 và trường hợp một phép so sánh duy nhất.
        capped = ev.holm_adjust([0.6, 0.4])
        self.assertAlmostEqual(capped[0], 0.8, places=12)
        self.assertAlmostEqual(capped[1], 0.8, places=12)

        capped2 = ev.holm_adjust([0.6, 0.7])
        self.assertAlmostEqual(capped2[0], 1.0, places=12)
        self.assertAlmostEqual(capped2[1], 1.0, places=12)

        single = ev.holm_adjust([0.025])
        self.assertAlmostEqual(single[0], 0.025, places=12)

        self.assertEqual(ev.holm_adjust([]), [])

    def test_bootstrap_determinism(self):
        """Bootstrap 95% CI cho trung vị phải tất định theo seed=0 và hợp lệ."""
        sample = [-2.5, -1.8, -1.1, -0.7, -0.4, 0.0, 0.3, -1.2, -0.9, -2.0]
        ci1 = ev.bootstrap_median_ci(sample, n_resamples=2000, seed=0)
        ci2 = ev.bootstrap_median_ci(sample, n_resamples=2000, seed=0)
        self.assertEqual(ci1, ci2)
        self.assertLessEqual(ci1[0], ci1[1])
        self.assertGreaterEqual(ci1[0], min(sample))
        self.assertLessEqual(ci1[1], max(sample))

        # Một phần tử duy nhất -> cận dưới và cận trên trùng giá trị đó.
        ci_single = ev.bootstrap_median_ci([-1.25], n_resamples=2000, seed=0)
        self.assertEqual(ci_single, (-1.25, -1.25))

    def test_resume_and_add_w4_later_and_reference_update(self):
        """Kiểm tra resume bỏ qua dòng ok, chạy lại dòng lỗi, bổ sung W4 và bổ sung tham chiếu."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_root = os.path.join(tmp, "instances")
            out_dir = os.path.join(tmp, "out")
            scores_dir = os.path.join(tmp, "w4_scores")
            ref_path = os.path.join(tmp, "ref.csv")

            val_names = ["G-val-0000", "G-val-0001", "G-val-0002", "G-val-0003"]
            test_names = ["G-test-0000", "G-test-0001", "G-test-0002"]
            _make_dummy_dataset(inst_root, {"val": val_names, "test": test_names})

            instances_by_split = {
                "val": ev.list_split_instances(inst_root, "val"),
                "test": ev.list_split_instances(inst_root, "test"),
            }

            # Bảng khoảng cách giả lập: W1-grid tốt nhất, W4 cải thiện 1% so với W2.
            base_dist = {
                "G-val-0000": 1000.0,
                "G-val-0001": 2000.0,
                "G-val-0002": 1500.0,
                "G-val-0003": 1200.0,
                "G-test-0000": 1000.0,
                "G-test-0001": 1600.0,
                "G-test-0002": 1400.0,
            }
            mult = {
                "W0": 1.00,
                "W2": 0.98,
                "W4": 0.9702,  # cải thiện đúng 1.0% so với W2
                "W1-grid": 0.95,
            }

            calls = []
            fail_once = {("val", "G-val-0001", "W2")}

            def fake_run(_vrp_path, _method_args, split, inst_name, method):
                calls.append((split, inst_name, method))
                if (split, inst_name, method) in fail_once:
                    fail_once.remove((split, inst_name, method))
                    return {"status": "error", "message": "giả lập lỗi tạm thời"}
                return {
                    "status": "ok",
                    "total_distance": round(base_dist[inst_name] * mult[method], 4),
                    "num_routes": 5,
                    "construct_ms": 1.5 if method != "W1-grid" else 120.0,
                }

            # Lần 1: chạy 3 phương pháp cơ sở, không có file tham chiếu; 1 ca lỗi tạm thời.
            eff1, st1 = ev.run_evaluations(
                instances_by_split,
                list(ev.BASE_METHODS),
                out_dir,
                fake_run,
                jobs=2,
            )
            self.assertEqual(st1["ok"], 20)
            self.assertEqual(st1["failed"], 1)
            self.assertEqual(st1["skipped"], 0)

            # Lần 2 (resume): chỉ chạy lại đúng 1 ca bị lỗi ở lần 1.
            calls.clear()
            eff2, st2 = ev.run_evaluations(
                instances_by_split,
                list(ev.BASE_METHODS),
                out_dir,
                fake_run,
                jobs=2,
            )
            self.assertEqual(calls, [("val", "G-val-0001", "W2")])
            self.assertEqual(st2["ok"], 1)
            self.assertEqual(st2["failed"], 0)
            self.assertEqual(st2["skipped"], 20)

            # Tổng hợp khi thiếu file tham chiếu -> gap phải là None và Markdown hiển thị N/A.
            ref_missing, ref_meta_missing = ev.read_reference_csv(ref_path)
            sum_missing = ev.build_summary(
                ["val", "test"],
                instances_by_split,
                eff2,
                ref_missing,
                ref_meta_missing,
                list(ev.BASE_METHODS),
            )
            val_methods = {r["method"]: r for r in sum_missing["splits"]["val"]["methods"]}
            self.assertIsNone(val_methods["W0"]["mean_gap_pct"])
            self.assertIsNone(val_methods["W0"]["median_gap_pct"])
            self.assertIsNone(val_methods["W0"]["mean_routes_minus_ref"])
            self.assertAlmostEqual(val_methods["W0"]["mean_ratio_to_w0"], 1.0, places=12)
            self.assertAlmostEqual(val_methods["W2"]["mean_ratio_to_w0"], 0.98, places=6)
            self.assertTrue(val_methods["W1-grid"]["is_oracle"])
            self.assertEqual(
                [c["label"] for c in sum_missing["splits"]["val"]["paired_comparisons"]],
                ["W2 vs W0"],
            )
            self.assertFalse(sum_missing["splits"]["val"]["gate1"]["available"])
            self.assertNotIn("gate1", sum_missing["splits"]["test"])

            md_missing = ev.render_summary_markdown(sum_missing)
            self.assertIn("Scaled-down preliminary run (500/100/200 generated instances)", md_missing)
            self.assertIn("best of 3 PyVRP seeds with short time limits", md_missing)
            self.assertIn("W1-grid (per-instance oracle)", md_missing)
            self.assertIn("median improvement of W4 over W2 = N/A (threshold 0.3%", md_missing)
            self.assertIn("N/A", md_missing)

            # Lần 3: bổ sung W4 -> chỉ chạy đúng 7 ca W4, bỏ qua toàn bộ 21 ca cũ.
            calls.clear()
            eff3, st3 = ev.run_evaluations(
                instances_by_split,
                list(ev.METHOD_ORDER),
                out_dir,
                fake_run,
                w4_scores_dir=scores_dir,
                jobs=2,
            )
            self.assertEqual(len(calls), 7)
            self.assertTrue(all(m == "W4" for _, _, m in calls))
            self.assertEqual(st3["ok"], 7)
            self.assertEqual(st3["skipped"], 21)

            # Bổ sung tệp tham chiếu hoàn chỉnh -> điền đủ gap, 4 cặp so sánh và Gate 1.
            ref_rows = []
            for split, names in [("val", val_names), ("test", test_names)]:
                for name in names:
                    ref_rows.append(
                        {
                            "instance": name,
                            "split": split,
                            "best_cost": base_dist[name] * 0.90,
                            "num_routes_best": 4,
                            "status": "ok",
                        }
                    )
            _write_reference_csv(ref_path, ref_rows)
            ref_full, ref_meta_full = ev.read_reference_csv(ref_path)
            sum_full = ev.build_summary(
                ["val", "test"],
                instances_by_split,
                eff3,
                ref_full,
                ref_meta_full,
                list(ev.METHOD_ORDER),
            )
            val_sp = sum_full["splits"]["val"]
            self.assertTrue(val_sp["reference_complete"])
            self.assertEqual(
                [c["label"] for c in val_sp["paired_comparisons"]],
                ["W2 vs W0", "W4 vs W2", "W4 vs W0", "W4 vs W1-grid"],
            )
            # W0 = 1.00, ref = 0.90 -> gap = (1.00 - 0.90) / 0.90 * 100 = 11.1111...%
            w0_row = next(r for r in val_sp["methods"] if r["method"] == "W0")
            self.assertAlmostEqual(w0_row["mean_gap_pct"], 100.0 / 9.0, places=6)
            self.assertAlmostEqual(w0_row["mean_routes_minus_ref"], 1.0, places=12)

            # Gate 1 trên val: W4 cải thiện đúng 1.0% so với W2 (>= 0.3% -> PASS).
            self.assertTrue(val_sp["gate1"]["available"])
            self.assertAlmostEqual(val_sp["gate1"]["median_improvement_pct"], 1.0, places=4)
            self.assertTrue(val_sp["gate1"]["passed"])

            md_path, json_path = ev.write_summary_files(out_dir, sum_full)
            with open(md_path, "r", encoding="utf-8") as f:
                md_full = f.read()
            self.assertIn("median improvement of W4 over W2 = 1.000% (threshold 0.3%)", md_full)
            self.assertIn("PASS", md_full)

            # Xác nhận runs.csv, summary.md, summary.json đều dùng LF (không có CRLF).
            for path in (st3["csv_path"], md_path, json_path):
                with open(path, "rb") as fb:
                    raw = fb.read()
                self.assertNotIn(b"\r\n", raw, f"Phát hiện CRLF trong {path}")

            with open(json_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            self.assertEqual(loaded["splits"]["val"]["n_instances"], 4)
            self.assertEqual(loaded["splits"]["test"]["n_instances"], 3)

    def test_partial_reference_computes_only_available_and_marks_incomplete(self):
        """Tham chiếu chưa đủ: chỉ tính gap trên các instance có tham chiếu ok và ghi rõ chưa đủ."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_root = os.path.join(tmp, "instances")
            ref_path = os.path.join(tmp, "partial_ref.csv")
            val_names = ["G-val-0000", "G-val-0001", "G-val-0002"]
            _make_dummy_dataset(inst_root, {"val": val_names})
            instances_by_split = {"val": ev.list_split_instances(inst_root, "val")}

            # Chỉ có 1 dòng ok, 1 dòng timeout (bị loại), 1 instance thiếu.
            _write_reference_csv(
                ref_path,
                [
                    {
                        "instance": "G-val-0000",
                        "split": "val",
                        "best_cost": 100.0,
                        "num_routes_best": 4,
                        "status": "ok",
                    },
                    {
                        "instance": "G-val-0001",
                        "split": "val",
                        "best_cost": 200.0,
                        "num_routes_best": 5,
                        "status": "timeout",
                    },
                ],
            )
            effective = {}
            for name in val_names:
                effective[("val", name, "W0")] = {
                    "split": "val",
                    "instance": name,
                    "method": "W0",
                    "total_distance": "110",
                    "num_routes": "5",
                    "construct_ms": "0.500",
                    "status": "ok",
                }
            ref_map, ref_meta = ev.read_reference_csv(ref_path)
            summary = ev.build_summary(
                ["val"],
                instances_by_split,
                effective,
                ref_map,
                ref_meta,
                ["W0"],
            )
            sp = summary["splits"]["val"]
            self.assertEqual(sp["reference_available"], 1)
            self.assertFalse(sp["reference_complete"])
            w0_row = sp["methods"][0]
            self.assertEqual(w0_row["n"], 3)
            self.assertEqual(w0_row["n_ref"], 1)
            self.assertAlmostEqual(w0_row["mean_gap_pct"], 10.0, places=12)
            self.assertAlmostEqual(w0_row["mean_routes_minus_ref"], 1.0, places=12)

            md = ev.render_summary_markdown(summary)
            self.assertIn("incomplete (1/3 instances)", md)


if __name__ == "__main__":
    unittest.main()
