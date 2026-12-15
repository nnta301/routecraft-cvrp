"""Kiểm thử đơn vị cho script danh mục tĩnh và bộ chọn cấu hình (experiments/pa1/portfolio.py)."""

import csv
import json
import os
import pickle
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import features as feat_mod  # noqa: E402
import portfolio as pf  # noqa: E402


def _make_vrp_text(name, coords, demands, capacity):
    """Tạo nội dung tệp .vrp chuẩn EUC_2D từ danh sách tọa độ và nhu cầu (chỉ số 0 là kho)."""
    dim = len(coords)
    lines = [
        f"NAME : {name}",
        "TYPE : CVRP",
        f"DIMENSION : {dim}",
        "EDGE_WEIGHT_TYPE : EUC_2D",
        f"CAPACITY : {capacity}",
        "NODE_COORD_SECTION",
    ]
    for idx, (x, y) in enumerate(coords, start=1):
        lines.append(f"{idx} {x} {y}")
    lines.append("DEMAND_SECTION")
    for idx, q in enumerate(demands, start=1):
        lines.append(f"{idx} {q}")
    lines.extend(["DEPOT_SECTION", "1", "-1", "EOF"])
    return "\n".join(lines) + "\n"


class PortfolioUnitTest(unittest.TestCase):
    def test_greedy_selection_order_tie_break_and_best_of_k(self):
        """Kiểm tra thứ tự chọn tham lam, phá hòa theo chỉ số cột nhỏ nhất, và toán học best-of-k."""
        # 3 instance train, 5 cấu hình: cột 2 là W0=(1,0,0) có chi phí 100 ở mọi instance.
        # Cột 0 và cột 1 đều giảm R xuống [0.8, 1.0, 1.0] (mean=0.9333...) -> phá hòa chọn cột 0.
        # Sau khi chọn [2, 0]:
        # - thêm cột 1: không giảm thêm (mean=0.9333...)
        # - thêm cột 3: [0.8, 0.9, 1.0] (mean=0.90)
        # - thêm cột 4: [0.8, 0.95, 0.95] (mean=0.90) -> hòa với cột 3, chọn cột 3.
        # Tiếp theo thêm cột 4: [0.8, 0.9, 0.95] (mean=0.88333...).
        # Cuối cùng thêm cột 1: [0.8, 0.9, 0.95] (mean=0.88333...).
        cost = np.array(
            [
                [80, 80, 100, 100, 100],
                [100, 100, 100, 90, 95],
                [100, 100, 100, 100, 95],
            ],
            dtype=np.int64,
        )
        r = cost.astype(np.float64) / cost[:, 2:3].astype(np.float64)

        order, means = pf.greedy_forward_selection(r, w0_col=2, max_k=5)
        self.assertEqual(order, [2, 0, 3, 4, 1])
        self.assertAlmostEqual(means[0], 1.0, places=12)
        self.assertAlmostEqual(means[1], (0.8 + 1.0 + 1.0) / 3.0, places=12)
        self.assertAlmostEqual(means[2], (0.8 + 0.9 + 1.0) / 3.0, places=12)
        self.assertAlmostEqual(means[3], (0.8 + 0.9 + 0.95) / 3.0, places=12)
        self.assertAlmostEqual(means[4], (0.8 + 0.9 + 0.95) / 3.0, places=12)

        # Kiểm tra best-of-k khớp oracle khi k = tổng số cấu hình.
        best_cost_k3, best_r_k3 = pf.evaluate_portfolio_k(cost, r, order, k=3)
        np.testing.assert_array_equal(best_cost_k3, np.array([80.0, 90.0, 100.0]))
        np.testing.assert_allclose(best_r_k3, np.array([0.8, 0.9, 1.0]))

        best_cost_all, best_r_all = pf.evaluate_portfolio_k(cost, r, order, k=5)
        np.testing.assert_array_equal(best_cost_all, np.min(cost, axis=1).astype(np.float64))
        np.testing.assert_allclose(best_r_all, np.min(r, axis=1))

        curve = pf.evaluate_portfolio_curve(r, order)
        np.testing.assert_allclose(curve, means)

    def test_load_matrix_drops_test_rows_immediately(self):
        """Các hàng split='test' phải bị loại ngay sau khi nạp ma trận."""
        with tempfile.TemporaryDirectory() as tmp:
            npz_path = os.path.join(tmp, "matrix.npz")
            params = np.array([[0.5, 0.0, 0.0], [1.0, 0.0, 0.0], [1.2, 0.1, 0.0]], dtype=np.float64)
            instances = np.array(["tr0", "tr1", "va0", "te0", "te1"])
            splits = np.array(["train", "train", "val", "test", "test"])
            # Đặt giá trị âm/bất thường ở hàng test: nếu bị giữ lại sẽ làm hỏng tính toán.
            cost = np.array(
                [
                    [95, 100, 90],
                    [105, 100, 98],
                    [99, 100, 92],
                    [-999, 0, -1],
                    [-999, 0, -1],
                ],
                dtype=np.int64,
            )
            routes = np.ones_like(cost, dtype=np.int16)
            np.savez(npz_path, instances=instances, splits=splits, params=params, cost=cost, routes=routes)

            loaded = pf.load_matrix_train_val(npz_path)
            self.assertEqual(loaded["train_instances"], ["tr0", "tr1"])
            self.assertEqual(loaded["val_instances"], ["va0"])
            self.assertEqual(loaded["cost_train"].shape, (2, 3))
            self.assertEqual(loaded["cost_val"].shape, (1, 3))
            self.assertEqual(loaded["w0_col"], 1)
            self.assertNotIn("te0", loaded["train_instances"] + loaded["val_instances"])
            self.assertNotIn("te1", loaded["train_instances"] + loaded["val_instances"])

    def test_cv_folds_deterministic(self):
        """Chia 5-fold CV với seed=0 phải hoàn toàn tất định và phủ đúng toàn bộ chỉ số."""
        folds_a = pf.make_cv_folds(25, n_splits=5, seed=0)
        folds_b = pf.make_cv_folds(25, n_splits=5, seed=0)
        self.assertEqual(len(folds_a), 5)
        seen_val = []
        for (tr_a, va_a), (tr_b, va_b) in zip(folds_a, folds_b):
            np.testing.assert_array_equal(tr_a, tr_b)
            np.testing.assert_array_equal(va_a, va_b)
            self.assertEqual(len(set(tr_a.tolist()) & set(va_a.tolist())), 0)
            seen_val.extend(va_a.tolist())
        self.assertEqual(sorted(seen_val), list(range(25)))

    def test_topk_selection_and_tie_break(self):
        """Kiểm tra chọn top-1 và top-3 (phá hòa ưu tiên chỉ số nhỏ hơn) và lấy chi phí tốt nhất."""
        # Hàng 0: cột 1 và cột 2 hòa dự đoán 0.90 -> top-1 chọn cột 1; top-3 chọn [1, 2, 0].
        # Hàng 1: cột 3 nhỏ nhất (0.85), tiếp theo cột 0 (0.91), cột 2 (0.95).
        pred_r = np.array(
            [
                [0.95, 0.90, 0.90, 0.99],
                [0.91, 0.98, 0.95, 0.85],
            ],
            dtype=np.float64,
        )
        cost_sub = np.array(
            [
                [92, 98, 88, 100],
                [90, 80, 95, 96],
            ],
            dtype=np.int64,
        )
        r_sub = cost_sub.astype(np.float64) / 100.0

        c1, r1, idx1 = pf.evaluate_topk_predictions(pred_r, cost_sub, r_sub, top_k=1)
        np.testing.assert_array_equal(idx1, np.array([[1], [3]]))
        np.testing.assert_array_equal(c1, np.array([98.0, 96.0]))
        np.testing.assert_allclose(r1, np.array([0.98, 0.96]))

        c3, r3, idx3 = pf.evaluate_topk_predictions(pred_r, cost_sub, r_sub, top_k=3)
        np.testing.assert_array_equal(idx3, np.array([[1, 2, 0], [3, 0, 2]]))
        np.testing.assert_array_equal(c3, np.array([88.0, 90.0]))
        np.testing.assert_allclose(r3, np.array([0.88, 0.90]))

    def test_instance_features_count_and_scale_invariance(self):
        """Bộ đặc trưng mức instance có đúng 11 giá trị và bất biến khi nhân đều tọa độ & nhu cầu."""
        coords = [(500, 500), (100, 100), (150, 120), (800, 200), (850, 250), (300, 800), (320, 840)]
        demands = [0, 3, 5, 4, 6, 2, 8]
        inst1 = feat_mod.parse_vrp_text(_make_vrp_text("S1", coords, demands, capacity=20))
        # Nhân đôi tọa độ và nhân 5 nhu cầu + sức chứa: mọi đặc trưng không thứ nguyên phải giữ nguyên.
        coords2 = [(x * 2, y * 2) for x, y in coords]
        demands2 = [q * 5 for q in demands]
        inst2 = feat_mod.parse_vrp_text(_make_vrp_text("S2", coords2, demands2, capacity=100))

        f1 = pf.extract_instance_scalar_features(inst1)
        f2 = pf.extract_instance_scalar_features(inst2)
        self.assertEqual(f1.shape, (len(pf.INSTANCE_FEATURE_NAMES),))
        self.assertEqual(f1[0], 6.0)
        # Sai số làm tròn nguyên EUC_2D rất nhỏ khi nhân đôi tọa độ lớn -> kiểm tra gần bằng.
        np.testing.assert_allclose(f1, f2, rtol=1e-2, atol=1e-3)

    def test_end_to_end_pipeline_synthetic_and_no_test_leakage(self):
        """Chạy trọn quy trình trên ma trận tổng hợp nhỏ và kiểm tra đầy đủ tệp đầu ra, không rò rỉ test."""
        rng = np.random.default_rng(123)
        n_train, n_val, n_test = 15, 5, 4
        # Tạo lưới 3x2x2 = 12 cấu hình chứa W0=(1.0, 0.0, 0.0).
        grid = []
        for lam in (0.9, 1.0, 1.1):
            for mu in (0.0, 0.1):
                for nu in (0.0, 0.1):
                    grid.append((lam, mu, nu))
        params = np.array(grid, dtype=np.float64)
        w0_col = pf.find_w0_column(params)
        num_cfg = params.shape[0]

        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            out_dir = os.path.join(tmp, "out")
            os.makedirs(os.path.join(inst_dir, "train"), exist_ok=True)
            os.makedirs(os.path.join(inst_dir, "val"), exist_ok=True)

            all_names, all_splits = [], []
            manifest_rows = []
            eval_rows = []
            costs = []

            def _gen_split(split_name, count, base_offset):
                for i in range(count):
                    name = f"SYN-{split_name}-{i:02d}"
                    all_names.append(name)
                    all_splits.append(split_name)
                    # Tạo tệp .vrp cho train và val (không cần cho split thứ ba).
                    if split_name in ("train", "val"):
                        coords = [(500, 500)] + [
                            (int(rng.integers(50, 950)), int(rng.integers(50, 950)))
                            for _ in range(8)
                        ]
                        demands = [0] + [int(rng.integers(1, 8)) for _ in range(8)]
                        vrp_path = os.path.join(inst_dir, split_name, f"{name}.vrp")
                        with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
                            f.write(_make_vrp_text(name, coords, demands, capacity=20))
                    manifest_rows.append(
                        {
                            "instance": name,
                            "split": split_name,
                            "seed": str(base_offset + i),
                            "customers": "8",
                            "capacity": "20",
                            "total_demand": "30",
                            "k_min": "2",
                            "depot_mode": ("C", "E", "R")[i % 3],
                            "customer_mode": ("R", "C", "RC")[(i // 3) % 3],
                            "demand_mode": "U1-10",
                            "r": f"{4.0 + i * 0.5:.4f}",
                        }
                    )
                    w0_c = 1000
                    row_c = rng.integers(950, 1030, size=num_cfg)
                    row_c[w0_col] = w0_c
                    costs.append(row_c)
                    if split_name == "val":
                        eval_rows.append(
                            {
                                "split": "val",
                                "instance": name,
                                "method": "W0",
                                "total_distance": str(w0_c),
                                "num_routes": "3",
                                "construct_ms": "0.1",
                                "status": "ok",
                            }
                        )
                        eval_rows.append(
                            {
                                "split": "val",
                                "instance": name,
                                "method": "W2",
                                "total_distance": str(w0_c - 5),
                                "num_routes": "3",
                                "construct_ms": "0.1",
                                "status": "ok",
                            }
                        )

            _gen_split("train", n_train, 100)
            _gen_split("val", n_val, 200)
            _gen_split("test", n_test, 300)

            matrix_path = os.path.join(tmp, "matrix.npz")
            cost_arr = np.vstack(costs).astype(np.int64)
            np.savez(
                matrix_path,
                instances=np.array(all_names),
                splits=np.array(all_splits),
                params=params,
                cost=cost_arr,
                routes=np.ones_like(cost_arr, dtype=np.int16),
            )

            manifest_path = os.path.join(tmp, "manifest.csv")
            with open(manifest_path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(manifest_rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(manifest_rows)

            eval_path = os.path.join(tmp, "runs.csv")
            with open(eval_path, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(eval_rows[0].keys()), lineterminator="\n")
                w.writeheader()
                w.writerows(eval_rows)

            res = pf.run_pipeline(
                matrix_path=matrix_path,
                instances_dir=inst_dir,
                manifest_path=manifest_path,
                eval_runs_path=eval_path,
                out_dir=out_dir,
                jobs=1,
                max_portfolio_k=8,
                k_grid=(4, 8),
                knn_k_grid=(1, 3),
                knn_weights_grid=("uniform", "distance"),
                hgbr_depth_grid=(2,),
                hgbr_iter_grid=(10,),
                n_splits=5,
                cv_seed=0,
                random_seeds=5,
            )

            for key, path in res["paths"].items():
                self.assertTrue(os.path.isfile(path), msg=f"Thiếu tệp đầu ra {key}: {path}")

            with open(res["paths"]["locked"], "r", encoding="utf-8") as f:
                locked = json.load(f)
            self.assertEqual(locked["n_train"], n_train)
            self.assertEqual(locked["n_val"], n_val)
            self.assertTrue(locked["sanity_checks"]["portfolio_k1_equals_1_exact"])
            self.assertTrue(locked["sanity_checks"]["train_all_configs_equals_oracle"])
            self.assertEqual(len(locked["greedy_order"]), 8)
            self.assertEqual(len(locked["portfolio_k3"]), 3)

            # Kiểm tra selector.pkl tải lại và dự đoán đúng dạng (n_val, K).
            with open(res["paths"]["selector_pkl"], "rb") as f:
                art = pickle.load(f)
            x_val = pf.build_feature_matrix(inst_dir, "val", [f"SYN-val-{i:02d}" for i in range(n_val)])
            preds = pf.predict_selector_artifact(art, x_val)
            self.assertEqual(preds.shape, (n_val, locked["selector"]["K"]))

            # Kiểm tra không có bất kỳ từ 'test' nào xuất hiện trong các tệp văn bản đầu ra.
            for text_key in ("curve", "selector_cv", "val_rows", "locked", "summary"):
                with open(res["paths"][text_key], "r", encoding="utf-8") as f:
                    content = f.read().lower()
                self.assertNotIn("test", content, msg=f"Phát hiện chữ 'test' trong {text_key}")


if __name__ == "__main__":
    unittest.main()
