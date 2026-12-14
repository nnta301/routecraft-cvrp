#!/usr/bin/env python3
"""Kiểm thử đơn vị cho quy trình huấn luyện và chọn mô hình W4 trong train_w4.py."""

import csv
import json
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pa1"))

import features as feat  # noqa: E402
import generate_instances as gen  # noqa: E402
import train_w4 as tw4  # noqa: E402


class TrainW4Test(unittest.TestCase):
    """Kiểm thử lưới 16 ứng viên, phá hòa, tính điểm, resume, sanity và pipeline mini."""

    def test_candidate_grid_has_16_entries_and_tie_break_order(self):
        """Lưới phải có đúng 16 ứng viên với thứ tự phá hòa đơn giản hơn ưu tiên trước."""
        grid = tw4.build_candidate_grid()
        self.assertEqual(len(grid), 16)
        self.assertEqual(len({c.candidate_id for c in grid}), 16)
        self.assertEqual(len({c.model_key for c in grid}), 8)

        # Khi toàn bộ val_objective bằng nhau, thứ tự phá hòa phải là:
        # classifier < regressor, max_depth 3 < 5, max_iter 200 < 400, p < p_s0.
        tied = [
            {
                "spec": spec,
                "val_objective": 0.99,
                "mean_improvement_pct": 1.0,
                "median_improvement_pct": 1.0,
                "wins_vs_w0": 1,
                "ties_vs_w0": 0,
                "losses_vs_w0": 0,
                "fit_seconds": 0.1,
            }
            for spec in reversed(grid)
        ]
        ranked = tw4.rank_candidates(tied)
        self.assertEqual(ranked[0]["spec"].candidate_id, "clf_d3_i200_p")
        self.assertEqual(ranked[1]["spec"].candidate_id, "clf_d3_i200_p_s0")
        self.assertEqual(ranked[2]["spec"].candidate_id, "clf_d3_i400_p")
        self.assertEqual(ranked[4]["spec"].candidate_id, "clf_d5_i200_p")
        self.assertEqual(ranked[8]["spec"].candidate_id, "reg_d3_i200_p")
        self.assertEqual(ranked[-1]["spec"].candidate_id, "reg_d5_i400_p_s0")

    def test_compute_pair_scores_forms(self):
        """Kiểm tra hai dạng điểm p và p * s0/dbar."""
        X = np.zeros((3, feat.NUM_FEATURES), dtype=np.float64)
        X[:, feat.S0_OVER_DBAR_INDEX] = np.array([2.0, 0.5, 1.5])
        raw_p = np.array([0.8, 0.4, 0.2])
        np.testing.assert_allclose(tw4.compute_pair_scores(raw_p, X, "p"), raw_p)
        np.testing.assert_allclose(tw4.compute_pair_scores(raw_p, X, "p_s0"), np.array([1.6, 0.2, 0.3]))

    def test_compute_candidate_metrics_and_objective(self):
        """Kiểm tra mục tiêu mean(D / D_W0) và thống kê thắng/hòa/thua."""
        names = ["i1", "i2", "i3"]
        w0 = {"i1": 100.0, "i2": 200.0, "i3": 100.0}
        cand = {"i1": 90.0, "i2": 200.0, "i3": 105.0}
        metrics = tw4.compute_candidate_metrics(cand, w0, names)
        expected_obj = (0.9 + 1.0 + 1.05) / 3.0
        self.assertAlmostEqual(metrics["val_objective"], expected_obj, places=12)
        self.assertAlmostEqual(metrics["mean_improvement_pct"], (1.0 - expected_obj) * 100.0, places=12)
        self.assertAlmostEqual(metrics["median_improvement_pct"], 0.0, places=12)
        self.assertEqual(metrics["wins_vs_w0"], 1)
        self.assertEqual(metrics["ties_vs_w0"], 1)
        self.assertEqual(metrics["losses_vs_w0"], 1)

    def test_mini_pipeline_resume_and_test_labels_untouched(self):
        """Chạy pipeline đầy đủ với solver giả lập: kiểm tra cache, resume, model.pkl, scores và không đọc nhãn test."""
        tmp_dir = tempfile.mkdtemp(prefix="test_train_w4_")
        inst_dir = os.path.join(tmp_dir, "instances")
        lbl_dir = os.path.join(tmp_dir, "labels")
        out_dir = os.path.join(tmp_dir, "w4_out")

        # Tạo 3 train, 2 val, 2 test instance nhỏ từ bộ sinh chuẩn.
        gen.generate_dataset(inst_dir, {"train": 3, "val": 2, "test": 2})

        # Chỉ tạo nhãn giả lập cho train và val; cố tình KHÔNG tạo thư mục labels/test để đảm bảo không bị đọc!
        for split in ("train", "val"):
            os.makedirs(os.path.join(lbl_dir, split), exist_ok=True)
            for inst_name, vrp_path in feat.list_split_vrp_files(inst_dir, split):
                inst = feat.parse_vrp_file(vrp_path)
                out_f = feat.extract_instance_features(inst)
                pairs = out_f["pairs"]
                # Gán nhãn dương cho top 10% cặp có savings cao nhất.
                order = np.argsort(-out_f["savings"])
                k_pos = max(2, len(order) // 10)
                edges = [[int(pairs[i][0]), int(pairs[i][1]), 1.0] for i in order[:k_pos]]
                lbl_path = os.path.join(lbl_dir, split, f"{inst_name}.json")
                with open(lbl_path, "w", encoding="utf-8", newline="\n") as f:
                    json.dump({"instance": inst_name, "edges": edges}, f)

        call_log = []

        def fake_solver(exe, vrp_path, method_args, timeout=60.0, expected_mask=None, verify_state=None):
            inst_name = os.path.splitext(os.path.basename(vrp_path))[0]
            call_log.append((inst_name, tuple(method_args)))
            if "--scores" in method_args:
                score_path = method_args[method_args.index("--scores") + 1]
                # Đọc CSV để kiểm tra hợp lệ và tạo khoảng cách tất định phụ thuộc tệp điểm.
                with open(score_path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
                assert lines[0] == "i,j,score"
                # Giả lập: nếu là file sanity thì khớp đúng 1000, ngược lại trả 950 cho mọi ứng viên.
                if "sanity_tmp" in score_path:
                    dist = 1000.0
                else:
                    dist = 950.0
                return {
                    "status": "ok",
                    "total_distance": dist,
                    "num_routes": 3,
                    "construct_ms": 0.5,
                    "routes": [[0, 1, 0]],
                }
            return {
                "status": "ok",
                "total_distance": 1000.0,
                "num_routes": 3,
                "construct_ms": 0.4,
                "routes": [[0, 1, 0]],
            }

        summary1 = tw4.run_pipeline(
            instances_dir=inst_dir,
            labels_dir=lbl_dir,
            out_dir=out_dir,
            exe="fake_routecraft",
            jobs=2,
            no_pin=True,
            sanity_count=2,
            importance_repeats=2,
            solver_fn=fake_solver,
        )

        # Tất cả 16 ứng viên đều có objective = 0.95 -> phá hòa chọn clf_d3_i200_p.
        self.assertEqual(summary1["chosen"]["candidate_id"], "clf_d3_i200_p")
        self.assertAlmostEqual(summary1["val_objective"], 0.95, places=12)
        self.assertEqual(summary1["w0_val_objective"], 1.0)
        self.assertEqual(len(summary1["sanity_check"]), 2)
        self.assertTrue(all(x["exact_match"] for x in summary1["sanity_check"]))
        self.assertEqual(len(summary1["feature_importances_val"]["top_10"]), 10)
        self.assertEqual(summary1["scores_written"], {"val": 2, "test": 2})

        # Kiểm tra sự tồn tại của các tệp đầu ra bắt buộc.
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "features_train.npz")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "features_val.npz")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "features_test.npz")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "selection.csv")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "w4.json")))
        self.assertTrue(os.path.isfile(os.path.join(out_dir, "model.pkl")))

        with open(os.path.join(out_dir, "selection.csv"), "r", encoding="utf-8", newline="") as f:
            sel_rows = list(csv.DictReader(f))
        self.assertEqual(len(sel_rows), 16)
        self.assertEqual(sel_rows[0]["candidate_id"], "clf_d3_i200_p")

        with open(os.path.join(out_dir, "model.pkl"), "rb") as f:
            loaded_model = pickle.load(f)
        self.assertTrue(hasattr(loaded_model, "predict_proba"))

        # Kiểm tra resume: chạy lại với sanity_count=0 không được gọi solver thêm bất kỳ lần nào.
        calls_before_resume = len(call_log)
        summary2 = tw4.run_pipeline(
            instances_dir=inst_dir,
            labels_dir=lbl_dir,
            out_dir=out_dir,
            exe="fake_routecraft",
            jobs=2,
            no_pin=True,
            sanity_count=0,
            importance_repeats=2,
            solver_fn=fake_solver,
        )
        self.assertEqual(len(call_log), calls_before_resume)
        self.assertEqual(summary2["chosen"]["candidate_id"], "clf_d3_i200_p")

    def test_real_solver_classic_savings_sanity_on_tiny_instance(self):
        """Nếu đã có routecraft.exe Release, kiểm tra cw-scores với savings cổ điển khớp hệt --method cw."""
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        exe = tw4.resolve_exe_path(os.path.join(repo_root, tw4.DEFAULT_EXE))
        if not os.path.isfile(exe):
            self.skipTest("Chưa build build/Release/bin/Release/routecraft")

        tmp_dir = tempfile.mkdtemp(prefix="test_w4_sanity_")
        inst_dir = os.path.join(tmp_dir, "instances")
        gen.generate_dataset(inst_dir, {"train": 0, "val": 2, "test": 0})
        val_ds = feat.build_split_dataset(inst_dir, "val", labels_dir=None, include_labels=False)
        res = tw4.run_classic_savings_sanity(
            exe=exe,
            instances_dir=inst_dir,
            val_ds=val_ds,
            out_dir=tmp_dir,
            count=2,
            expected_mask=None,
        )
        self.assertEqual(len(res), 2)
        for item in res:
            self.assertTrue(item["exact_match"])
            self.assertEqual(item["cw_distance"], item["cw_scores_distance"])


if __name__ == "__main__":
    unittest.main()
