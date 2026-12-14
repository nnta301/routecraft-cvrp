"""Kiểm thử đơn vị cho script tinh chỉnh tham số W2 (experiments/pa1/tune_w2.py)."""

import csv
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import tune_w2 as tw  # noqa: E402


def _make_dummy_vrp_files(root, split, names):
    """Tạo các tệp .vrp giả theo đúng thứ tự tên để phục vụ kiểm thử."""
    split_dir = os.path.join(root, split)
    os.makedirs(split_dir, exist_ok=True)
    paths = []
    for name in names:
        path = os.path.join(split_dir, f"{name}.vrp")
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"NAME : {name}\nEOF\n")
        paths.append(path)
    return sorted(paths)


class TuneW2Test(unittest.TestCase):
    def test_sampling_is_deterministic_and_within_bounds(self):
        """Lấy mẫu vòng 1 phải tất định, đủ 2 bộ cố định + 400 bộ ngẫu nhiên đúng miền."""
        first = tw.sample_stage1_triples(400, seed=2026)
        second = tw.sample_stage1_triples(400, seed=2026)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 402)

        self.assertEqual(first[0], tw.Triple(tw.W0_ID, 1.0, 0.0, 0.0))
        self.assertEqual(first[1], tw.Triple(tw.FIXED_REF_ID, 1.0, 0.1, 0.0))

        # Kiểm tra tiền tố nhất quán khi giảm số lượng mẫu ngẫu nhiên.
        prefix = tw.sample_stage1_triples(5, seed=2026)
        self.assertEqual(prefix, first[:7])

        # Kiểm tra không trùng bộ tham số và biên miền giá trị, làm tròn 3 chữ số.
        seen_tuples = set()
        for triple in first:
            seen_tuples.add(triple.as_tuple())
            self.assertEqual(triple.lam, round(triple.lam, 3))
            self.assertEqual(triple.mu, round(triple.mu, 3))
            self.assertEqual(triple.nu, round(triple.nu, 3))
        self.assertEqual(len(seen_tuples), 402)

        for triple in first[2:]:
            self.assertGreaterEqual(triple.lam, 0.1)
            self.assertLessEqual(triple.lam, 2.0)
            self.assertGreaterEqual(triple.mu, 0.0)
            self.assertLessEqual(triple.mu, 2.0)
            self.assertGreaterEqual(triple.nu, 0.0)
            self.assertLessEqual(triple.nu, 2.0)

    def test_objective_computation(self):
        """Mục tiêu phải bằng trung bình D_t(I) / D_W0(I) trên tập instance."""
        instances = ["I1", "I2", "I3"]
        distances = {
            tw.W0_ID: {"I1": 100.0, "I2": 200.0, "I3": 50.0},
            "t1": {"I1": 90.0, "I2": 200.0, "I3": 55.0},
        }
        # (0.9 + 1.0 + 1.1) / 3 = 1.0
        self.assertAlmostEqual(
            tw.compute_objective(distances, "t1", instances),
            1.0,
            places=12,
        )
        self.assertAlmostEqual(
            tw.compute_objective(distances, tw.W0_ID, instances),
            1.0,
            places=12,
        )

        # Kiểm tra báo lỗi khi khoảng cách W0 bằng 0.
        bad = {tw.W0_ID: {"I1": 0.0}, "t1": {"I1": 10.0}}
        with self.assertRaises(ValueError):
            tw.compute_objective(bad, "t1", ["I1"])

    def test_tie_breaking_smaller_lambda_mu_nu(self):
        """Khi mục tiêu hòa, ưu tiên lambda nhỏ hơn, rồi mu nhỏ hơn, rồi nu nhỏ hơn."""
        instances = ["I1", "I2"]
        t_best = tw.Triple("best", 1.9, 1.9, 1.9)
        t_tie_a = tw.Triple("tie_a", 0.8, 0.5, 0.3)
        t_tie_b = tw.Triple("tie_b", 0.8, 0.5, 0.1)
        t_tie_c = tw.Triple("tie_c", 0.8, 0.2, 1.9)
        t_tie_d = tw.Triple("tie_d", 0.5, 1.8, 1.8)
        t_w0 = tw.Triple(tw.W0_ID, 1.0, 0.0, 0.0)

        distances = {
            tw.W0_ID: {"I1": 100.0, "I2": 100.0},
            "best": {"I1": 90.0, "I2": 90.0},
            "tie_a": {"I1": 95.0, "I2": 95.0},
            "tie_b": {"I1": 95.0, "I2": 95.0},
            "tie_c": {"I1": 95.0, "I2": 95.0},
            "tie_d": {"I1": 95.0, "I2": 95.0},
        }
        ranked = tw.rank_triples(
            [t_tie_a, t_w0, t_tie_b, t_best, t_tie_c, t_tie_d],
            distances,
            instances,
        )
        ordered_ids = [t.triple_id for t, _ in ranked]
        self.assertEqual(
            ordered_ids,
            ["best", "tie_d", "tie_c", "tie_b", "tie_a", tw.W0_ID],
        )

    def test_validation_metrics(self):
        """Kiểm tra tính mục tiêu và mức cải thiện trung vị trên tập validation."""
        instances = ["V1", "V2", "V3", "V4"]
        w0 = {"V1": 100.0, "V2": 200.0, "V3": 100.0, "V4": 100.0}
        # Cải thiện lần lượt: +0.10, +0.05, 0.00, -0.05 -> trung vị = (0.05 + 0.00) / 2 = 0.025
        chosen = {"V1": 90.0, "V2": 190.0, "V3": 100.0, "V4": 105.0}
        m = tw.compute_validation_metrics(chosen, w0, instances)
        self.assertEqual(m["num_instances"], 4)
        self.assertAlmostEqual(m["objective"], (0.9 + 0.95 + 1.0 + 1.05) / 4.0, places=12)
        self.assertAlmostEqual(m["median_improvement"], 0.025, places=12)
        self.assertAlmostEqual(m["median_improvement_pct"], 2.5, places=12)
        self.assertEqual(m["wins_vs_w0"], 2)
        self.assertEqual(m["ties_vs_w0"], 1)
        self.assertEqual(m["losses_vs_w0"], 1)

    def test_resume_skips_done_rows_and_aborts_on_failure(self):
        """Kiểm tra abort khi có lỗi, chạy lại bỏ qua dòng đã ok và không gọi lại solver."""
        with tempfile.TemporaryDirectory() as tmp:
            train_paths = _make_dummy_vrp_files(
                tmp, "train", ["G-train-0000", "G-train-0001", "G-train-0002", "G-train-0003"]
            )
            val_paths = _make_dummy_vrp_files(tmp, "val", ["G-val-0000", "G-val-0001"])
            out_dir = os.path.join(tmp, "out")

            calls_run1 = []
            fail_once = {"armed": True}

            def fake_solver(path, triple):
                inst = tw.instance_name_from_path(path)
                calls_run1.append((triple.triple_id, inst))
                # Gây lỗi có chủ đích ở một lần giải vòng 1.
                if fail_once["armed"] and triple.triple_id == tw.FIXED_REF_ID and inst == "G-train-0001":
                    fail_once["armed"] = False
                    return {"status": "infeasible", "message": "Nghiệm giả lập không khả thi"}
                # Cho fixed_1_01_0 thắng rõ ràng trên mọi instance.
                base = 1000.0 + int(inst.split("-")[-1]) * 10.0
                if triple.triple_id == tw.W0_ID:
                    dist = base
                elif triple.triple_id == tw.FIXED_REF_ID:
                    dist = base * 0.92
                else:
                    dist = base * 0.98
                return {"status": "ok", "total_distance": dist, "num_routes": 5}

            # Lần 1: phải dừng với RuntimeError khi gặp infeasible.
            with self.assertRaises(RuntimeError):
                tw.run_tuning(
                    train_paths=train_paths,
                    val_paths=val_paths,
                    out_dir=out_dir,
                    run_fn=fake_solver,
                    seed=2026,
                    stage1_configs=2,
                    stage1_instances=2,
                    stage2_top_k=2,
                    jobs=1,
                    progress_every=0,
                )

            csv_path = os.path.join(out_dir, "runs.csv")
            self.assertTrue(os.path.isfile(csv_path))
            rows_after_fail = tw.read_rows(csv_path)
            self.assertTrue(any(r["status"] == "infeasible" for r in rows_after_fail))
            ok_before_resume = sum(1 for r in rows_after_fail if r["status"] == "ok")
            self.assertGreater(ok_before_resume, 0)

            # Lần 2: chạy lại (resume) -> bỏ qua các dòng đã ok, chạy tiếp đến hết.
            calls_run2 = []

            def fake_solver_ok(path, triple):
                inst = tw.instance_name_from_path(path)
                calls_run2.append((triple.triple_id, inst))
                return fake_solver(path, triple)

            summary2 = tw.run_tuning(
                train_paths=train_paths,
                val_paths=val_paths,
                out_dir=out_dir,
                run_fn=fake_solver_ok,
                seed=2026,
                stage1_configs=2,
                stage1_instances=2,
                stage2_top_k=2,
                jobs=2,
                progress_every=0,
            )

            self.assertEqual(summary2["stage1"]["skipped_solves"], ok_before_resume)
            self.assertEqual(summary2["chosen"]["triple_id"], tw.FIXED_REF_ID)
            self.assertAlmostEqual(summary2["stage1"]["chosen_objective"], 0.92, places=6)
            self.assertAlmostEqual(summary2["stage2"]["chosen_objective"], 0.92, places=6)
            self.assertAlmostEqual(summary2["validation"]["objective"], 0.92, places=6)
            self.assertAlmostEqual(summary2["validation"]["median_improvement_pct"], 8.0, places=6)

            # Kiểm tra tệp w2.json và LF endings.
            json_path = os.path.join(out_dir, "w2.json")
            self.assertTrue(os.path.isfile(json_path))
            with open(json_path, "rb") as jf:
                raw_json = jf.read()
            self.assertNotIn(b"\r\n", raw_json)
            loaded = json.loads(raw_json.decode("utf-8"))
            self.assertEqual(loaded["chosen"]["triple_id"], tw.FIXED_REF_ID)

            with open(csv_path, "rb") as cf:
                raw_csv = cf.read()
            self.assertNotIn(b"\r\n", raw_csv)
            with open(csv_path, "r", encoding="utf-8", newline="") as cf:
                reader = csv.DictReader(cf)
                self.assertEqual(reader.fieldnames, tw.CSV_COLUMNS)

            # Lần 3: chạy lại lần nữa -> bỏ qua 100%, không gọi solver lần nào.
            calls_run3 = []

            def should_not_call(path, triple):
                calls_run3.append((triple.triple_id, path))
                raise AssertionError("Không được gọi solver khi tất cả đã ok")

            summary3 = tw.run_tuning(
                train_paths=train_paths,
                val_paths=val_paths,
                out_dir=out_dir,
                run_fn=should_not_call,
                seed=2026,
                stage1_configs=2,
                stage1_instances=2,
                stage2_top_k=2,
                jobs=2,
                progress_every=0,
            )
            self.assertEqual(len(calls_run3), 0)
            self.assertEqual(summary3["stage1"]["executed_solves"], 0)
            self.assertEqual(summary3["stage2"]["executed_solves"], 0)
            self.assertEqual(summary3["validation"]["executed_solves"], 0)
            self.assertEqual(summary3["chosen"], summary2["chosen"])

    def test_stage2_evaluates_w0_reference_when_outside_top_k(self):
        """Vòng 2 phải tự thêm W0 làm chuẩn mẫu số ngay cả khi W0 không lọt top K vòng 1."""
        with tempfile.TemporaryDirectory() as tmp:
            train_paths = _make_dummy_vrp_files(
                tmp, "train", ["G-train-0000", "G-train-0001", "G-train-0002"]
            )
            val_paths = _make_dummy_vrp_files(tmp, "val", ["G-val-0000"])
            out_dir = os.path.join(tmp, "out")

            def fake_solver(path, triple):
                # W0 tệ nhất (100), các bộ khác đều tốt hơn -> W0 chắc chắn trượt top 2.
                if triple.triple_id == tw.W0_ID:
                    dist = 100.0
                elif triple.triple_id == tw.FIXED_REF_ID:
                    dist = 85.0
                else:
                    dist = 90.0
                return {"status": "ok", "total_distance": dist, "num_routes": 4}

            summary = tw.run_tuning(
                train_paths=train_paths,
                val_paths=val_paths,
                out_dir=out_dir,
                run_fn=fake_solver,
                seed=2026,
                stage1_configs=2,
                stage1_instances=2,
                stage2_top_k=2,
                jobs=2,
                progress_every=0,
            )
            # Top 2 vòng 1 không có W0, nên xếp hạng vòng 2 chỉ gồm 2 ứng viên đó.
            s2_ids = [r["triple_id"] for r in summary["stage2"]["ranking"]]
            self.assertEqual(len(s2_ids), 2)
            self.assertNotIn(tw.W0_ID, s2_ids)
            self.assertEqual(summary["chosen"]["triple_id"], tw.FIXED_REF_ID)
            self.assertAlmostEqual(summary["stage2"]["chosen_objective"], 0.85, places=6)

            # Kiểm tra runs.csv có đầy đủ các dòng W0 ở stage2.
            rows = tw.read_rows(os.path.join(out_dir, "runs.csv"))
            s2_w0 = [r for r in rows if r["stage"] == "stage2" and r["triple_id"] == tw.W0_ID]
            self.assertEqual(len(s2_w0), 3)


if __name__ == "__main__":
    unittest.main()
