"""Kiểm thử đơn vị cho bộ gán nhãn cạnh PyVRP (experiments/pa1/label_edges.py)."""

import csv
import math
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import generate_instances as gi  # noqa: E402
import label_edges as le  # noqa: E402


class LabelEdgesTest(unittest.TestCase):
    def test_edge_frequency_counting(self):
        """Kiểm tra đếm tần suất cạnh khách-khách vô hướng, bỏ tuyến 1 khách và sắp xếp (i < j)."""
        # Seed 1: tuyến [1, 2, 3] và [4] -> cạnh { (1,2), (2,3) }
        # Seed 2: tuyến [3, 2, 4] và [1] -> cạnh { (2,3), (2,4) } (đảo chiều 3-2 vẫn là (2,3))
        # Seed 3: tuyến [2, 1] và [4, 3] -> cạnh { (1,2), (3,4) }
        seed_routes = [
            [[1, 2, 3], [4]],
            [[3, 2, 4], [1]],
            [[2, 1], [4, 3]],
        ]
        edges = le.compute_edge_frequencies(seed_routes)
        expected = [
            [1, 2, 2 / 3],
            [2, 3, 2 / 3],
            [2, 4, 1 / 3],
            [3, 4, 1 / 3],
        ]
        self.assertEqual(len(edges), len(expected))
        for got, exp in zip(edges, expected):
            self.assertEqual(got[0], exp[0])
            self.assertEqual(got[1], exp[1])
            self.assertLess(got[0], got[1])
            self.assertGreater(got[2], 0.0)
            self.assertAlmostEqual(got[2], exp[2], places=12)

    def test_edge_frequency_single_customer_routes_only(self):
        """Tuyến chỉ có 1 khách hàng không tạo cạnh khách-khách nào."""
        edges = le.compute_edge_frequencies([[[1], [2]], [[2], [1]]])
        self.assertEqual(edges, [])

    def test_cost_recomputation_and_validation(self):
        """Kiểm tra tính lại khoảng cách EUC_2D làm tròn từng cạnh và phát hiện sai lệch."""
        # Depot 0 tại (0, 0); khách 1=(3, 4) -> d=5; khách 2=(3, 0) -> d=3; d(1,2)=4.
        # Khách 3=(1, 1) -> d(0,3)=round(sqrt(2))=1.
        coords = [(0.0, 0.0), (3.0, 4.0), (3.0, 0.0), (1.0, 1.0)]
        demands = [0, 4, 5, 6]
        capacity = 10
        dist = le.build_distance_matrix(coords)

        self.assertEqual(dist[0][1], 5)
        self.assertEqual(dist[0][2], 3)
        self.assertEqual(dist[1][2], 4)
        self.assertEqual(dist[0][3], 1)

        routes = [[1, 2], [3]]
        # Tuyến [1,2]: 0->1 (5) + 1->2 (4) + 2->0 (3) = 12
        # Tuyến [3]: 0->3 (1) + 3->0 (1) = 2; tổng = 14
        recomputed = le.recompute_solution_cost(routes, dist)
        self.assertEqual(recomputed, 14)

        ok, cost, err = le.validate_solution(routes, demands, capacity, dist, 14)
        self.assertTrue(ok)
        self.assertEqual(cost, 14)
        self.assertEqual(err, "")

        # Lệch chi phí với PyVRP phải báo lỗi.
        ok, cost, err = le.validate_solution(routes, demands, capacity, dist, 15)
        self.assertFalse(ok)
        self.assertEqual(cost, 14)
        self.assertIn("lệch chi phí", err)

        # Vượt tải sức chứa phải báo lỗi.
        ok, _, err = le.validate_solution([[1, 2, 3]], demands, capacity, dist, 14)
        self.assertFalse(ok)
        self.assertIn("vượt tải", err)

        # Thiếu hoặc trùng khách phải báo lỗi.
        ok, _, err = le.validate_solution([[1, 2]], demands, capacity, dist, 12)
        self.assertFalse(ok)
        self.assertIn("không phủ đúng", err)

    def test_runtime_limit_formula(self):
        """Kiểm tra công thức thời gian 2 + 0.05 * n."""
        self.assertAlmostEqual(le.runtime_limit_seconds(20), 3.0)
        self.assertAlmostEqual(le.runtime_limit_seconds(60), 5.0)
        self.assertAlmostEqual(le.runtime_limit_seconds(99), 6.95)

    def test_json_roundtrip_and_lf_endings(self):
        """Ghi và đọc lại tệp JSON nhãn cạnh phải giữ đúng toàn bộ trường và dùng LF."""
        result = {
            "status": "ok",
            "customers": 4,
            "seeds": [1, 2, 3],
            "seconds": 2.2,
            "costs": [100, 102, 100],
            "feasible": [True, True, True],
            "best_cost": 100,
            "best_seed": 1,
            "best_routes": [[1, 2], [3, 4]],
            "edges": [[1, 2, 1.0], [3, 4, 2 / 3]],
            "seconds_total": 6.5,
        }
        payload = le.build_instance_payload("G-val-0000-n4-k2", "val", 2, result)
        with tempfile.TemporaryDirectory() as tmp:
            json_path = os.path.join(tmp, "val", "G-val-0000-n4-k2.json")
            le.write_instance_json(json_path, payload)

            with open(json_path, "rb") as f:
                raw = f.read()
            self.assertNotIn(b"\r\n", raw)

            loaded = le.read_instance_json(json_path)
            self.assertEqual(loaded, payload)
            self.assertEqual(loaded["instance"], "G-val-0000-n4-k2")
            self.assertEqual(loaded["split"], "val")
            self.assertEqual(loaded["customers"], 4)
            self.assertEqual(loaded["seeds"], [1, 2, 3])
            self.assertEqual(loaded["costs"], [100, 102, 100])
            self.assertEqual(loaded["feasible"], [True, True, True])
            self.assertEqual(loaded["best_cost"], 100)
            self.assertEqual(loaded["best_seed"], 1)
            self.assertEqual(loaded["best_routes"], [[1, 2], [3, 4]])
            self.assertEqual(loaded["edges"], [[1, 2, 1.0], [3, 4, 2 / 3]])

    def test_summary_csv_and_resume_behavior(self):
        """Chạy lại phải bỏ qua instance đã ok và chạy lại instance bị error."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            out_dir = os.path.join(tmp, "labels")
            gi.generate_dataset(inst_dir, {"train": 0, "val": 3, "test": 0})
            entries = le.discover_instances(inst_dir, ["val"])
            self.assertEqual(len(entries), 3)

            calls = []
            fail_once = {entries[1]["path"]}

            def fake_solve(path, seeds):
                calls.append(os.path.basename(path))
                if path in fail_once:
                    fail_once.remove(path)
                    return {
                        "status": "error",
                        "message": "mô phỏng lệch chi phí",
                        "customers": 20,
                        "seeds": list(seeds),
                        "costs": [500, 505, 500],
                        "feasible": [True, False, True],
                        "seconds_total": 1.2,
                    }
                cap, coords, demands = le.parse_vrp(path)
                n = len(coords) - 1
                routes = [[c] for c in range(1, n + 1)]
                return {
                    "status": "ok",
                    "customers": n,
                    "seeds": list(seeds),
                    "seconds": le.runtime_limit_seconds(n),
                    "costs": [1000, 1010, 1000],
                    "feasible": [True, True, True],
                    "best_cost": 1000,
                    "best_seed": 1,
                    "best_routes": routes,
                    "edges": [[1, 2, 1 / 3]],
                    "seconds_total": 2.5,
                }

            ok1, bad1, skip1 = le.run_labelling(
                entries, out_dir, [1, 2, 3], jobs=1, affinity_mask=0, solve_fn=fake_solve
            )
            self.assertEqual((ok1, bad1, skip1), (2, 1, 0))
            self.assertEqual(len(calls), 3)

            # Kiểm tra tệp JSON tồn tại cho 2 ca ok và không tồn tại cho ca error.
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "val", f"{entries[0]['instance']}.json")))
            self.assertFalse(os.path.isfile(os.path.join(out_dir, "val", f"{entries[1]['instance']}.json")))
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "val", f"{entries[2]['instance']}.json")))

            # Chạy lại: phải bỏ qua 2 ca đã ok và chỉ chạy lại ca thứ 2 bị error.
            ok2, bad2, skip2 = le.run_labelling(
                entries, out_dir, [1, 2, 3], jobs=1, affinity_mask=0, solve_fn=fake_solve
            )
            self.assertEqual((ok2, bad2, skip2), (1, 0, 2))
            self.assertEqual(len(calls), 4)
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "val", f"{entries[1]['instance']}.json")))

            # Kiểm tra summary.csv đúng cột, dùng LF và dòng hiệu lực đều là ok.
            summary_path = os.path.join(out_dir, "summary.csv")
            with open(summary_path, "rb") as f:
                self.assertNotIn(b"\r\n", f.read())
            with open(summary_path, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, le.SUMMARY_COLUMNS)
                rows = list(reader)
            self.assertEqual(len(rows), 4)
            eff = le.effective_rows(rows)
            self.assertEqual(len(eff), 3)
            for row in eff.values():
                self.assertEqual(row["status"], "ok")
                self.assertEqual(row["best_cost"], "1000")
                self.assertEqual(row["cost_seed1"], "1000")
                self.assertEqual(row["cost_seed2"], "1010")
                self.assertEqual(row["cost_seed3"], "1000")
                self.assertAlmostEqual(float(row["spread_pct"]), 1.0, places=4)

    def test_parse_vrp_and_discover_limit(self):
        """Kiểm tra đọc .vrp sinh từ generate_instances và lọc --limit."""
        with tempfile.TemporaryDirectory() as tmp:
            gi.generate_dataset(tmp, {"train": 2, "val": 2, "test": 1})
            entries = le.discover_instances(tmp, ["val", "test"], limit=2)
            self.assertEqual(len(entries), 2)
            self.assertTrue(all(e["split"] == "val" for e in entries))

            cap, coords, demands = le.parse_vrp(entries[0]["path"])
            self.assertGreater(cap, 0)
            self.assertEqual(len(coords) - 1, entries[0]["customers"])
            self.assertEqual(demands[0], 0)
            self.assertEqual(
                math.ceil(sum(demands[1:]) / cap),
                entries[0]["k_min"],
            )


if __name__ == "__main__":
    unittest.main()
