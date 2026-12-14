#!/usr/bin/env python3
"""Kiểm thử đơn vị cho quy trình huấn luyện và chọn dạng điểm W4 trong train_w4.py."""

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


def _sorted_pairs_by_score(pairs, scores):
    """Mô phỏng đúng thứ tự sắp cặp của bộ giải C++: score giảm dần, hòa theo (i, j) tăng dần."""
    idx_order = sorted(
        range(len(scores)),
        key=lambda k: (-float(scores[k]), int(pairs[k][0]), int(pairs[k][1])),
    )
    return [(int(pairs[k][0]), int(pairs[k][1])) for k in idx_order]


class TrainW4Test(unittest.TestCase):
    """Kiểm thử lưới dạng điểm W4, phá hòa, từng dạng điểm, gộp selection.csv, resume và pipeline mini."""

    def test_score_form_grid_has_46_candidates_and_tie_break_order(self):
        """Lưới T05b có đúng 46 ứng viên (47 khi kèm mốc T05) và phá hòa đúng thứ tự quy định."""
        grid = tw4.build_score_form_candidate_grid(include_t05_reference=False)
        self.assertEqual(len(grid), 46)
        self.assertEqual(len({c.candidate_id for c in grid}), 46)
        self.assertEqual({c.model_key for c in grid}, {"clf_d3_i200", "reg_d5_i200"})

        grid_with_ref = tw4.build_score_form_candidate_grid(include_t05_reference=True)
        self.assertEqual(len(grid_with_ref), 47)
        self.assertEqual(grid_with_ref[-1].candidate_id, "reg_d5_i200_p_s0")

        # Kiểm tra lưới T05 cũ vẫn còn đúng 16 ứng viên.
        t05_grid = tw4.build_t05_candidate_grid()
        self.assertEqual(len(t05_grid), 16)

        # Khi toàn bộ val_objective bằng nhau, thứ tự phá hòa phải là:
        # prune < sublists < hybrid < additive < p_s0; tham số nhỏ hơn; classifier trước regressor.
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
            for spec in reversed(grid_with_ref)
        ]
        ranked = tw4.rank_candidates(tied)
        ids = [item["spec"].candidate_id for item in ranked]

        # Ứng viên đứng đầu phải là prune, t nhỏ nhất (0.01), classifier trước regressor.
        self.assertEqual(ids[0], "clf_d3_i200_prune_0.01")
        self.assertEqual(ids[1], "reg_d5_i200_prune_0.01")
        self.assertEqual(ids[2], "clf_d3_i200_prune_0.02")
        # Sau 10 ứng viên prune là sublists với l=2.
        self.assertEqual(ids[10], "clf_d3_i200_sublists_2")
        self.assertEqual(ids[11], "reg_d5_i200_sublists_2")
        # Sau 10 prune + 12 sublists = 22 ứng viên là hybrid với a=0.1.
        self.assertEqual(ids[22], "clf_d3_i200_hybrid_0.1")
        self.assertEqual(ids[23], "reg_d5_i200_hybrid_0.1")
        # Sau 22 + 14 hybrid = 36 ứng viên là additive với b=0.05.
        self.assertEqual(ids[36], "clf_d3_i200_additive_0.05")
        self.assertEqual(ids[37], "reg_d5_i200_additive_0.05")
        # Mốc T05 đứng cuối khi hòa điểm.
        self.assertEqual(ids[-1], "reg_d5_i200_p_s0")

    def test_hybrid_score_form_values_clipping_and_ordering(self):
        """Kiểm tra dạng hybrid_a = s0/dbar * (1 + a * clip(p, 0, 1)) trên ví dụ nhỏ."""
        pairs = np.array([[1, 2], [1, 3], [2, 3], [2, 4]], dtype=np.int32)
        s0_norm = np.array([2.0, 1.5, 1.0, 1.8], dtype=np.float64)
        # Cố tình đưa giá trị regressor vượt ngoài [0, 1] để kiểm tra chặn đoạn.
        raw_p = np.array([-0.2, 0.9, 1.4, 0.1], dtype=np.float64)

        scores = tw4.compute_instance_pair_scores(raw_p, s0_norm, form="hybrid", param=2.0)
        # clip(raw_p) = [0.0, 0.9, 1.0, 0.1]
        # scores = [2.0*(1+0), 1.5*(1+1.8), 1.0*(1+2.0), 1.8*(1+0.2)] = [2.0, 4.2, 3.0, 2.16]
        expected = np.array([2.0, 4.2, 3.0, 2.16], dtype=np.float64)
        np.testing.assert_allclose(scores, expected, rtol=1e-12, atol=1e-12)
        self.assertEqual(
            _sorted_pairs_by_score(pairs, scores),
            [(1, 3), (2, 3), (2, 4), (1, 2)],
        )

    def test_additive_score_form_values_clipping_and_ordering(self):
        """Kiểm tra dạng additive_b = s0/dbar + b * clip(p, 0, 1) trên ví dụ nhỏ."""
        pairs = np.array([[1, 2], [1, 3], [2, 3], [3, 4]], dtype=np.int32)
        s0_norm = np.array([1.25, 1.00, 0.75, 1.125], dtype=np.float64)
        raw_p = np.array([-0.5, 0.75, 1.5, 0.25], dtype=np.float64)

        scores = tw4.compute_instance_pair_scores(raw_p, s0_norm, form="additive", param=0.5)
        # clip(raw_p) = [0.0, 0.75, 1.0, 0.25]
        # scores = [1.25, 1.375, 1.25, 1.25] -> dùng số nhị phân chính xác để kiểm tra phá hòa (i, j)
        expected = np.array([1.25, 1.375, 1.25, 1.25], dtype=np.float64)
        np.testing.assert_allclose(scores, expected, rtol=1e-12, atol=1e-12)
        # (1, 3) đứng đầu (1.375); ba cặp hòa 1.25 xếp theo (i, j) tăng dần: (1, 2), (2, 3), (3, 4).
        self.assertEqual(
            _sorted_pairs_by_score(pairs, scores),
            [(1, 3), (1, 2), (2, 3), (3, 4)],
        )

    def test_sublists_score_form_blocks_tie_break_and_split_independence(self):
        """Kiểm tra toán học khối sublists_l, phá hòa s0 theo (i, j), và tính độc lập theo từng instance."""
        # Cố tình xáo trộn thứ tự đầu vào và đặt hai cặp hòa s0 = 10: (2, 3) và (1, 4).
        pairs = np.array([[3, 4], [2, 3], [1, 4], [1, 2], [2, 4]], dtype=np.int32)
        savings = np.array([5, 10, 10, 20, 8], dtype=np.int64)
        s0_norm = savings.astype(np.float64) / 10.0
        # Giá trị p có cả vượt biên [-0.1, 1.2] để kiểm tra không gây đảo khối.
        raw_p = np.array([1.2, 0.9, 0.2, 0.1, -0.1], dtype=np.float64)

        # Thứ tự theo s0 giảm dần, hòa theo (i, j) tăng dần:
        # rank 0: (1, 2) s0=20, p=0.1 -> block 0
        # rank 1: (1, 4) s0=10, p=0.2 -> block 0
        # rank 2: (2, 3) s0=10, p=0.9 -> block 1
        # rank 3: (2, 4) s0=8,  p=0.0 -> block 1
        # rank 4: (3, 4) s0=5,  p=1.0 -> block 2
        # Với l=2, m=5 -> num_blocks = 3.
        # score = (3 - block) * 2 + clip(p, 0, 1):
        # idx 0 (3,4): block 2 -> 2 + 1.0 = 3.0
        # idx 1 (2,3): block 1 -> 4 + 0.9 = 4.9
        # idx 2 (1,4): block 0 -> 6 + 0.2 = 6.2
        # idx 3 (1,2): block 0 -> 6 + 0.1 = 6.1
        # idx 4 (2,4): block 1 -> 4 + 0.0 = 4.0
        scores = tw4.compute_instance_pair_scores(
            raw_p, s0_norm, form="sublists", param=2, pairs=pairs, savings=savings
        )
        expected = np.array([3.0, 4.9, 6.2, 6.1, 4.0], dtype=np.float64)
        np.testing.assert_allclose(scores, expected, rtol=1e-12, atol=1e-12)

        # Khối 0 ((1,4) rồi (1,2) vì p=0.2 > 0.1) luôn trước khối 1 ((2,3) rồi (2,4)), rồi khối 2 ((3,4)).
        self.assertEqual(
            _sorted_pairs_by_score(pairs, scores),
            [(1, 4), (1, 2), (2, 3), (2, 4), (3, 4)],
        )

        # Kiểm tra compute_split_pair_scores tính độc lập cho từng instance (không trộn block giữa các instance).
        X_split = np.zeros((7, feat.NUM_FEATURES), dtype=np.float64)
        X_split[:, feat.S0_OVER_DBAR_INDEX] = np.concatenate([s0_norm, np.array([1.0, 2.0])])
        split_ds = {
            "X": X_split,
            "pairs": np.vstack([pairs, np.array([[1, 2], [1, 3]], dtype=np.int32)]),
            "savings": np.concatenate([savings, np.array([10, 20], dtype=np.int64)]),
            "offsets": np.array([0, 5, 7], dtype=np.int64),
        }
        raw_split = np.concatenate([raw_p, np.array([0.8, 0.3])])
        split_scores = tw4.compute_split_pair_scores(raw_split, split_ds, form="sublists", param=2)
        np.testing.assert_allclose(split_scores[:5], expected, rtol=1e-12, atol=1e-12)
        # Instance 2 có m=2, l=2 -> num_blocks=1, cả hai cặp ở block 0 -> score = 2 + p.
        np.testing.assert_allclose(split_scores[5:], np.array([2.8, 2.3]), rtol=1e-12, atol=1e-12)

    def test_prune_score_form_two_tiers_and_boundary(self):
        """Kiểm tra dạng prune_t: tầng p >= t giữ s0/dbar, tầng p < t trừ 1e6, biên p == t thuộc tầng trên."""
        pairs = np.array([[1, 2], [1, 3], [2, 3], [2, 4], [3, 4]], dtype=np.int32)
        s0_norm = np.array([3.0, 2.5, 2.0, 1.5, 1.0], dtype=np.float64)
        raw_p = np.array([0.04, 0.05, 0.0499, 0.30, -0.10], dtype=np.float64)

        scores = tw4.compute_instance_pair_scores(raw_p, s0_norm, form="prune", param=0.05)
        expected = np.array(
            [3.0 - 1e6, 2.5, 2.0 - 1e6, 1.5, 1.0 - 1e6],
            dtype=np.float64,
        )
        np.testing.assert_allclose(scores, expected, rtol=1e-12, atol=1e-12)

        # Tầng trên: (1,3) [p==0.05, s0=2.5], (2,4) [p=0.30, s0=1.5].
        # Tầng dưới: (1,2) [s0=3.0], (2,3) [s0=2.0], (3,4) [s0=1.0].
        self.assertEqual(
            _sorted_pairs_by_score(pairs, scores),
            [(1, 3), (2, 4), (1, 2), (2, 3), (3, 4)],
        )

    def test_compute_pair_scores_legacy_t05_forms(self):
        """Kiểm tra hai dạng điểm T05 cũ p và p * s0/dbar vẫn hoạt động đúng."""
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

    def test_selection_csv_append_upgrades_legacy_t05_schema(self):
        """Gộp selection.csv mới vào tệp T05 cũ (chưa có cột form/param) phải giữ dòng cũ và khử trùng."""
        tmp_dir = tempfile.mkdtemp(prefix="test_sel_merge_")
        csv_path = os.path.join(tmp_dir, "selection.csv")
        legacy_header = [
            "rank", "candidate_id", "model_type", "max_depth", "max_iter",
            "learning_rate", "score_form", "val_objective",
            "mean_improvement_pct", "median_improvement_pct",
            "wins_vs_w0", "ties_vs_w0", "losses_vs_w0", "fit_seconds",
        ]
        with open(csv_path, "w", encoding="utf-8", newline="\n") as f:
            writer = csv.DictWriter(f, fieldnames=legacy_header, lineterminator="\n")
            writer.writeheader()
            writer.writerow({
                "rank": 1, "candidate_id": "reg_d5_i200_p_s0", "model_type": "regressor",
                "max_depth": 5, "max_iter": 200, "learning_rate": "0.1", "score_form": "p_s0",
                "val_objective": "1.118954", "mean_improvement_pct": "-11.8954",
                "median_improvement_pct": "-10.5190", "wins_vs_w0": 2, "ties_vs_w0": 0,
                "losses_vs_w0": 98, "fit_seconds": "1.685",
            })
            writer.writerow({
                "rank": 2, "candidate_id": "clf_d3_i200_p", "model_type": "classifier",
                "max_depth": 3, "max_iter": 200, "learning_rate": "0.1", "score_form": "p",
                "val_objective": "1.158711", "mean_improvement_pct": "-15.8711",
                "median_improvement_pct": "-15.2318", "wins_vs_w0": 0, "ties_vs_w0": 0,
                "losses_vs_w0": 100, "fit_seconds": "4.424",
            })

        existing = tw4.read_selection_csv(csv_path)
        self.assertEqual(len(existing), 2)
        new_spec = tw4.CandidateSpec(
            candidate_id="clf_d3_i200_hybrid_0.5",
            model_key="clf_d3_i200",
            model_type="classifier",
            max_depth=3,
            max_iter=200,
            learning_rate=0.1,
            random_state=0,
            score_form="hybrid_0.5",
            form="hybrid",
            param=0.5,
        )
        new_entries = [
            {
                "spec": new_spec,
                "val_objective": 0.995,
                "mean_improvement_pct": 0.5,
                "median_improvement_pct": 0.4,
                "wins_vs_w0": 60,
                "ties_vs_w0": 10,
                "losses_vs_w0": 30,
                "fit_seconds": 3.2,
            },
            # Trùng reg_d5_i200_p_s0 với fit_seconds=0.0 -> phải giữ fit_seconds cũ 1.685.
            {
                "spec": tw4.build_t05_winner_spec(),
                "val_objective": 1.118954,
                "mean_improvement_pct": -11.8954,
                "median_improvement_pct": -10.5190,
                "wins_vs_w0": 2,
                "ties_vs_w0": 0,
                "losses_vs_w0": 98,
                "fit_seconds": 0.0,
            },
        ]
        merged = tw4.merge_selection_results(existing, new_entries)
        tw4.write_selection_csv(csv_path, merged)

        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["candidate_id"], "clf_d3_i200_hybrid_0.5")
        self.assertEqual(rows[0]["form"], "hybrid")
        self.assertEqual(rows[0]["param"], "0.5")
        self.assertEqual(rows[1]["candidate_id"], "reg_d5_i200_p_s0")
        self.assertEqual(rows[1]["form"], "p_s0")
        self.assertEqual(rows[1]["param"], "")
        self.assertEqual(rows[1]["fit_seconds"], "1.685")

    def test_mini_pipeline_score_forms_resume_and_test_labels_untouched(self):
        """Chạy pipeline T05b với solver giả lập: kiểm tra 47 ứng viên, form/param, resume và không đọc nhãn test."""
        tmp_dir = tempfile.mkdtemp(prefix="test_train_w4_")
        inst_dir = os.path.join(tmp_dir, "instances")
        lbl_dir = os.path.join(tmp_dir, "labels")
        out_dir = os.path.join(tmp_dir, "w4_out")

        gen.generate_dataset(inst_dir, {"train": 3, "val": 2, "test": 2})

        # Chỉ tạo nhãn cho train và val; không tạo labels/test để đảm bảo không đọc nhãn test.
        for split in ("train", "val"):
            os.makedirs(os.path.join(lbl_dir, split), exist_ok=True)
            for inst_name, vrp_path in feat.list_split_vrp_files(inst_dir, split):
                inst = feat.parse_vrp_file(vrp_path)
                out_f = feat.extract_instance_features(inst)
                pairs = out_f["pairs"]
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
                with open(score_path, "r", encoding="utf-8") as f:
                    lines = f.read().splitlines()
                assert lines[0] == "i,j,score"
                dist = 1000.0 if "sanity_tmp" in score_path else 950.0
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
            grid="score-forms",
            solver_fn=fake_solver,
        )

        # Mọi ứng viên hòa ở 0.95 -> phá hòa chọn prune, t nhỏ nhất (0.01), classifier.
        self.assertEqual(summary1["chosen"]["candidate_id"], "clf_d3_i200_prune_0.01")
        self.assertEqual(summary1["chosen"]["form"], "prune")
        self.assertEqual(summary1["chosen"]["param"], 0.01)
        self.assertAlmostEqual(summary1["val_objective"], 0.95, places=12)
        self.assertEqual(summary1["w0_val_objective"], 1.0)
        self.assertEqual(len(summary1["top_10"]), 10)
        self.assertEqual(set(summary1["best_per_form"].keys()), {"prune", "sublists", "hybrid", "additive", "p_s0"})
        self.assertEqual(summary1["scores_written"], {"val": 2, "test": 2})

        with open(os.path.join(out_dir, "selection.csv"), "r", encoding="utf-8", newline="") as f:
            sel_rows = list(csv.DictReader(f))
        self.assertEqual(len(sel_rows), 47)
        self.assertEqual(sel_rows[0]["candidate_id"], "clf_d3_i200_prune_0.01")
        self.assertEqual(sel_rows[0]["form"], "prune")
        self.assertEqual(sel_rows[0]["param"], "0.01")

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
            grid="score-forms",
            solver_fn=fake_solver,
        )
        self.assertEqual(len(call_log), calls_before_resume)
        self.assertEqual(summary2["chosen"]["candidate_id"], "clf_d3_i200_prune_0.01")

    def test_real_solver_classic_savings_and_new_score_forms_on_tiny_instance(self):
        """Nếu đã có routecraft.exe Release, kiểm tra sanity cw-scores == cw và tính khả thi của 4 dạng điểm mới."""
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

        # Kiểm tra bộ giải C++ đọc và giải hợp lệ cả 4 dạng điểm mới (gồm điểm âm -1e6 của prune).
        val_items = dict(feat.list_split_vrp_files(inst_dir, "val"))
        inst_name = str(val_ds["instance_names"][0])
        start, end = int(val_ds["offsets"][0]), int(val_ds["offsets"][1])
        rng = np.random.default_rng(0)
        raw_p = rng.uniform(-0.1, 1.1, size=end - start)
        for form, param in (("hybrid", 1.0), ("additive", 0.2), ("sublists", 5), ("prune", 0.1)):
            scores = tw4.compute_instance_pair_scores(
                raw_p=raw_p,
                s0_over_dbar=val_ds["X"][start:end, feat.S0_OVER_DBAR_INDEX],
                form=form,
                param=param,
                pairs=val_ds["pairs"][start:end],
                savings=val_ds["savings"][start:end],
            )
            csv_path = os.path.join(tmp_dir, f"{inst_name}_{form}.csv")
            feat.write_score_csv(
                csv_path,
                num_customers=int(val_ds["num_customers"][0]),
                candidate_pairs=val_ds["pairs"][start:end],
                candidate_scores=scores,
            )
            solve_res = tw4.run_solver(
                exe,
                val_items[inst_name],
                ["--method", "cw-scores", "--scores", csv_path],
                expected_mask=None,
            )
            self.assertEqual(solve_res["status"], "ok", f"Dạng {form} thất bại: {solve_res}")


if __name__ == "__main__":
    unittest.main()
