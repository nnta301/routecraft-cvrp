#!/usr/bin/env python3
"""Kiểm thử đơn vị cho trích xuất đặc trưng cạnh trong experiments/pa1/features.py."""

import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pa1"))

import features as feat  # noqa: E402


TINY_VRP = """\
NAME : tiny-test
COMMENT : (Instance nho tu tao de kiem thu tay)
TYPE : CVRP
DIMENSION : 5
EDGE_WEIGHT_TYPE : EUC_2D
CAPACITY : 10
NODE_COORD_SECTION
1 0 0
2 3 4
3 -3 -4
4 0 10
5 10 0
DEMAND_SECTION
1 0
2 2
3 3
4 4
5 5
DEPOT_SECTION
1
-1
EOF
"""


class FeaturesTest(unittest.TestCase):
    """Kiểm thử toàn bộ công thức khoảng cách, lọc savings, góc, thứ hạng và số đặc trưng."""

    def test_hand_made_instance_distances_savings_filter_ranks_angle_and_count(self):
        """Kiểm tra khớp hoàn toàn giá trị tính tay trên instance 4 khách nhỏ."""
        inst = feat.parse_vrp_text(TINY_VRP)
        self.assertEqual(inst.name, "tiny-test")
        self.assertEqual(inst.capacity, 10)
        self.assertEqual(inst.num_customers, 4)

        # Khoảng cách EUC_2D làm tròn nguyên từng cạnh:
        # 0=(0,0), 1=(3,4), 2=(-3,-4), 3=(0,10), 4=(10,0)
        # d(0,1)=5, d(0,2)=5, d(0,3)=10, d(0,4)=10
        # d(1,2)=hypot(6,8)=10  -> s0(1,2)=5+5-10=0 (BỊ LỌC!)
        # d(1,3)=hypot(3,6)=6.708 -> 7 -> s0(1,3)=5+10-7=8
        # d(1,4)=hypot(7,4)=8.062 -> 8 -> s0(1,4)=5+10-8=7
        # d(2,3)=hypot(3,14)=14.318 -> 14 -> s0(2,3)=5+10-14=1
        # d(2,4)=hypot(13,4)=13.601 -> 14 -> s0(2,4)=5+10-14=1
        # d(3,4)=hypot(10,10)=14.142 -> 14 -> s0(3,4)=10+10-14=6
        dist = feat.compute_distance_matrix(inst.coords)
        expected_dist = np.array(
            [
                [0, 5, 5, 10, 10],
                [5, 0, 10, 7, 8],
                [5, 10, 0, 14, 14],
                [10, 7, 14, 0, 14],
                [10, 8, 14, 14, 0],
            ],
            dtype=np.int64,
        )
        np.testing.assert_array_equal(dist, expected_dist)

        out = feat.extract_instance_features(inst)
        X = out["X"]
        pairs = out["pairs"]
        savings = out["savings"]

        # Cặp (1, 2) có s0 = 0 phải bị loại, còn 5 cặp ứng viên.
        self.assertEqual(X.shape, (5, 14))
        self.assertEqual(X.shape[1], len(feat.FEATURE_NAMES))
        expected_pairs = np.array([[1, 3], [1, 4], [2, 3], [2, 4], [3, 4]], dtype=np.int32)
        np.testing.assert_array_equal(pairs, expected_pairs)
        np.testing.assert_array_equal(savings, np.array([8, 7, 1, 1, 6], dtype=np.int64))

        # dbar = (5 + 5 + 10 + 10) / 4 = 7.5
        dbar = 7.5
        self.assertAlmostEqual(out["dbar"], dbar, places=12)

        # Kiểm tra trọng tâm khách: ((3-3+0+10)/4, (4-4+10+0)/4) = (2.5, 2.5)
        centroid_dist_norm = math.hypot(2.5, 2.5) / dbar

        # Kiểm tra thứ hạng láng giềng tính tay (n = 4):
        # Khách 1: d tới (2,3,4) = (10, 7, 8) -> rank: 3->1, 4->2, 2->3 -> /4: (0.75, 0.25, 0.5)
        # Khách 2: d tới (1,3,4) = (10, 14, 14) -> rank: 1->1, 3->2.5, 4->2.5 -> /4: (0.25, 0.625, 0.625)
        # Khách 3: d tới (1,2,4) = (7, 14, 14) -> rank: 1->1, 2->2.5, 4->2.5 -> /4: (0.25, 0.625, 0.625)
        # Khách 4: d tới (1,2,3) = (8, 14, 14) -> rank: 1->1, 2->2.5, 3->2.5 -> /4: (0.25, 0.625, 0.625)
        ranks = feat.compute_neighbor_ranks(dist)
        self.assertAlmostEqual(ranks[0, 2], 0.25, places=12)  # 1 -> 3
        self.assertAlmostEqual(ranks[0, 3], 0.50, places=12)  # 1 -> 4
        self.assertAlmostEqual(ranks[1, 2], 0.625, places=12)  # 2 -> 3 (hòa với 4)
        self.assertAlmostEqual(ranks[2, 0], 0.25, places=12)  # 3 -> 1

        # Kiểm tra từng đặc trưng của cặp (3, 4) (hàng chỉ số 4):
        # 3=(0,10), 4=(10,0) -> góc 3-depot-4 chính xác bằng pi/2!
        row_34 = X[4]
        expected_34 = np.array(
            [
                10.0 / dbar,               # min_d0 / dbar
                10.0 / dbar,               # max_d0 / dbar
                14.0 / dbar,               # dij / dbar
                6.0 / dbar,                # s0 / dbar
                0.0 / dbar,                # |d0i - d0j| / dbar
                math.pi / 2.0,             # angle 3-0-4
                (4.0 + 5.0) / 10.0,        # (qi + qj) / Q
                4.0 / 10.0,                # min(qi, qj) / Q
                5.0 / 10.0,                # max(qi, qj) / Q
                0.625,                     # rank_min / n
                0.625,                     # rank_max / n
                4.0,                       # n
                (2.0 + 3.0 + 4.0 + 5.0) / 10.0,  # sum(q) / Q = 1.4
                centroid_dist_norm,        # depot-centroid / dbar
            ],
            dtype=np.float64,
        )
        np.testing.assert_allclose(row_34, expected_34, rtol=1e-12, atol=1e-12)

        # Kiểm tra góc của cặp (1, 3): v1=(3,4), v3=(0,10) -> cos = 40 / (5*10) = 0.8
        row_13 = X[0]
        self.assertAlmostEqual(row_13[5], math.acos(0.8), places=12)
        self.assertAlmostEqual(row_13[9], 0.25, places=12)   # min(r(1->3)=0.25, r(3->1)=0.25)
        self.assertAlmostEqual(row_13[10], 0.25, places=12)  # max

        # Kiểm tra cặp (1, 4): r(1->4)=0.5, r(4->1)=0.25 -> min=0.25, max=0.5
        row_14 = X[1]
        self.assertAlmostEqual(row_14[9], 0.25, places=12)
        self.assertAlmostEqual(row_14[10], 0.50, places=12)

    def test_non_first_depot_index_mapping_matches_cpp(self):
        """Depot không phải node đầu tiên trong file vẫn phải được ánh xạ về chỉ số nội bộ 0."""
        vrp = """\
NAME : depot-mid
TYPE : CVRP
DIMENSION : 4
EDGE_WEIGHT_TYPE : EUC_2D
CAPACITY : 10
NODE_COORD_SECTION
10 3 4
20 0 0
30 0 10
40 10 0
DEMAND_SECTION
10 2
20 0
30 4
40 5
DEPOT_SECTION
20
-1
EOF
"""
        inst = feat.parse_vrp_text(vrp)
        # 20 là depot (internal 0); các khách theo thứ tự xuất hiện là 10, 30, 40 -> internal 1, 2, 3.
        np.testing.assert_array_equal(inst.coords[0], np.array([0.0, 0.0]))
        np.testing.assert_array_equal(inst.coords[1], np.array([3.0, 4.0]))
        np.testing.assert_array_equal(inst.coords[2], np.array([0.0, 10.0]))
        np.testing.assert_array_equal(inst.coords[3], np.array([10.0, 0.0]))
        np.testing.assert_array_equal(inst.demands, np.array([0, 2, 4, 5], dtype=np.int64))

    def test_build_split_dataset_cache_and_score_csv(self):
        """Kiểm tra build_split_dataset (có và không nhãn), cache .npz và ghi CSV điểm."""
        tmp_dir = tempfile.mkdtemp(prefix="test_features_")
        inst_dir = os.path.join(tmp_dir, "instances")
        lbl_dir = os.path.join(tmp_dir, "labels")
        os.makedirs(os.path.join(inst_dir, "val"), exist_ok=True)
        os.makedirs(os.path.join(lbl_dir, "val"), exist_ok=True)

        vrp_path = os.path.join(inst_dir, "val", "tiny-test.vrp")
        with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(TINY_VRP)

        label_path = os.path.join(lbl_dir, "val", "tiny-test.json")
        with open(label_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"edges": [[1, 3, 1.0], [3, 4, 0.6667], [2, 3, 0.3333]]}, f)

        ds = feat.build_split_dataset(inst_dir, "val", labels_dir=lbl_dir, include_labels=True)
        self.assertTrue(ds["has_labels"])
        self.assertEqual(ds["X"].shape, (5, 14))
        np.testing.assert_allclose(ds["y_freq"], np.array([1.0, 0.0, 0.3333, 0.0, 0.6667]))
        np.testing.assert_array_equal(ds["y_bin"], np.array([1, 0, 0, 0, 1], dtype=np.int8))

        # Lưu và đọc lại cache .npz phải giữ nguyên toàn bộ mảng.
        npz_path = os.path.join(tmp_dir, "features_val.npz")
        feat.save_dataset_npz(npz_path, ds)
        loaded = feat.load_dataset_npz(npz_path)
        self.assertTrue(loaded["has_labels"])
        np.testing.assert_array_equal(loaded["X"], ds["X"])
        np.testing.assert_array_equal(loaded["y_bin"], ds["y_bin"])

        # include_labels=False không đọc labels_dir.
        ds_nolbl = feat.build_split_dataset(inst_dir, "val", labels_dir=None, include_labels=False)
        self.assertFalse(ds_nolbl["has_labels"])
        self.assertNotIn("y_freq", ds_nolbl)

        # Ghi score CSV: cặp (1, 2) bị lọc phải có điểm 0, đủ 6 cặp của 4 khách.
        csv_path = os.path.join(tmp_dir, "tiny-test.csv")
        feat.write_score_csv(
            csv_path,
            num_customers=4,
            candidate_pairs=ds["pairs"],
            candidate_scores=np.array([0.9, 0.8, 0.2, 0.1, 0.7]),
        )
        with open(csv_path, "rb") as f:
            raw = f.read()
        self.assertNotIn(b"\r\n", raw)
        lines = raw.decode("utf-8").splitlines()
        self.assertEqual(lines[0], "i,j,score")
        self.assertEqual(len(lines), 1 + 6)
        self.assertEqual(lines[1], "1,2,0")
        self.assertEqual(lines[2], "1,3,0.9")
        self.assertEqual(lines[6], "3,4,0.7")

        # Dọn các tệp đơn lẻ vừa tạo.
        for path in (vrp_path, label_path, npz_path, csv_path):
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
