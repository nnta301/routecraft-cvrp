"""Kiểm thử đơn vị cho script tạo ma trận chi phí lưới W1 (experiments/pa1/grid_matrix.py)."""

import csv
import json
import os
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import grid_matrix as gm  # noqa: E402


def _make_dummy_vrps(root, splits_spec):
    """Tạo các tệp .vrp nhỏ có trường DIMENSION cho kiểm thử."""
    for split, inst_list in splits_spec.items():
        split_dir = os.path.join(root, split)
        os.makedirs(split_dir, exist_ok=True)
        for name, customers in inst_list:
            vrp_path = os.path.join(split_dir, f"{name}.vrp")
            with open(vrp_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(
                    f"NAME : {name}\n"
                    f"TYPE : CVRP\n"
                    f"DIMENSION : {customers + 1}\n"
                    f"EDGE_WEIGHT_TYPE : EUC_2D\n"
                    f"CAPACITY : 10\n"
                    f"EOF\n"
                )


def _write_grid_csv(path, rows):
    """Ghi tệp CSV lưới mẫu đúng định dạng."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(gm.CSV_HEADER + "\n")
        for lam, mu, nu, dist, routes in rows:
            f.write(f"{lam:.17g},{mu:.17g},{nu:.17g},{dist},{routes}\n")


class GridMatrixTest(unittest.TestCase):
    def test_resume_skips_complete_csv_and_reruns_partial(self):
        """Tệp CSV đủ dòng được bỏ qua; tệp thiếu dòng hoặc chưa có sẽ được chạy lại."""
        expected_configs = 3
        grid_params = [(0.5, 0.0, 0.0), (1.0, 0.0, 0.0), (1.5, 0.0, 0.0)]

        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            out_dir = os.path.join(tmp, "out")
            _make_dummy_vrps(
                inst_dir,
                {
                    "train": [("I0", 20), ("I1", 25)],
                    "val": [("V0", 30)],
                },
            )

            # Tạo sẵn I0 đủ 4 dòng (header + 3 cấu hình), và I1 bị thiếu 1 dòng (tệp dở dang).
            _write_grid_csv(
                os.path.join(out_dir, "train", "I0.csv"),
                [(lam, mu, nu, 100 + idx, 3) for idx, (lam, mu, nu) in enumerate(grid_params)],
            )
            _write_grid_csv(
                os.path.join(out_dir, "train", "I1.csv"),
                [(lam, mu, nu, 200 + idx, 4) for idx, (lam, mu, nu) in enumerate(grid_params[:2])],
            )

            called = []

            def fake_run(_vrp_path, csv_path, split, inst_name):
                called.append((split, inst_name))
                base = 300 if inst_name == "I1" else 400
                _write_grid_csv(
                    csv_path,
                    [
                        (lam, mu, nu, base + idx, 5)
                        for idx, (lam, mu, nu) in enumerate(grid_params)
                    ],
                )
                return {"status": "ok"}

            instances_by_split = {
                sp: gm.list_split_instances(inst_dir, sp) for sp in ("train", "val")
            }
            stats = gm.run_grid_matrix(
                instances_by_split=instances_by_split,
                out_dir=out_dir,
                run_fn=fake_run,
                jobs=1,
                expected_configs=expected_configs,
            )

            self.assertEqual(stats["skipped"], 1)
            self.assertEqual(stats["ok"], 2)
            self.assertEqual(stats["failed"], 0)
            self.assertEqual(sorted(called), [("train", "I1"), ("val", "V0")])

            # Kiểm tra manifest.csv.
            with open(stats["manifest_path"], "r", encoding="utf-8", newline="") as f:
                manifest = list(csv.DictReader(f))
            self.assertEqual(
                manifest,
                [
                    {"split": "train", "instance": "I0", "customers": "20", "status": "ok"},
                    {"split": "train", "instance": "I1", "customers": "25", "status": "ok"},
                    {"split": "val", "instance": "V0", "customers": "30", "status": "ok"},
                ],
            )

            # Kiểm tra matrix.npz.
            with np.load(stats["npz_path"]) as mat:
                self.assertEqual(list(mat["instances"]), ["I0", "I1", "V0"])
                self.assertEqual(list(mat["splits"]), ["train", "train", "val"])
                self.assertEqual(mat["params"].shape, (3, 3))
                self.assertEqual(mat["cost"].shape, (3, 3))
                self.assertEqual(mat["cost"].dtype, np.int64)
                self.assertEqual(mat["routes"].shape, (3, 3))
                self.assertEqual(mat["routes"].dtype, np.int16)
                np.testing.assert_array_equal(
                    mat["cost"],
                    np.array([[100, 101, 102], [300, 301, 302], [400, 401, 402]], dtype=np.int64),
                )
                np.testing.assert_array_equal(
                    mat["routes"],
                    np.array([[3, 3, 3], [5, 5, 5], [5, 5, 5]], dtype=np.int16),
                )

    def test_params_mismatch_raises(self):
        """Ghép ma trận phải báo lỗi nếu hai tệp CSV có bộ tham số khác nhau."""
        with tempfile.TemporaryDirectory() as tmp:
            inst_dir = os.path.join(tmp, "instances")
            out_dir = os.path.join(tmp, "out")
            _make_dummy_vrps(inst_dir, {"train": [("A", 10), ("B", 10)]})

            _write_grid_csv(
                os.path.join(out_dir, "train", "A.csv"),
                [(0.5, 0.0, 0.0, 100, 2), (1.0, 0.0, 0.0, 95, 2)],
            )
            _write_grid_csv(
                os.path.join(out_dir, "train", "B.csv"),
                [(0.5, 0.0, 0.0, 110, 3), (1.1, 0.0, 0.0, 105, 3)],
            )

            items = [("train", "A", ""), ("train", "B", "")]
            with self.assertRaises(ValueError):
                gm.assemble_matrix(items, out_dir, expected_configs=2)

    def test_run_grid_instance_with_fake_exe_atomic_write(self):
        """Kiểm tra run_grid_instance với bộ giải giả lập: ghi tệp tạm rồi đổi tên, xóa tệp tạm khi lỗi."""
        with tempfile.TemporaryDirectory() as tmp:
            fake_py = os.path.join(tmp, "fake_solver.py")
            with open(fake_py, "w", encoding="utf-8", newline="\n") as f:
                f.write(
                    "import json, sys\n"
                    "args = sys.argv[1:]\n"
                    "grid_out = args[args.index('--grid-out') + 1]\n"
                    "inp = args[args.index('--input') + 1]\n"
                    "if 'bad' in inp:\n"
                    "    with open(grid_out, 'w', encoding='utf-8', newline='\\n') as fp:\n"
                    "        fp.write('lambda,mu,nu,total_distance,num_routes\\n0.5,0,0,10,1\\n')\n"
                    "    sys.stderr.write('Lỗi: giả lập lỗi\\n')\n"
                    "    sys.exit(1)\n"
                    "with open(grid_out, 'w', encoding='utf-8', newline='\\n') as fp:\n"
                    "    fp.write('lambda,mu,nu,total_distance,num_routes\\n')\n"
                    "    fp.write('0.5,0,0,120,3\\n')\n"
                    "    fp.write('1,0,0,115,3\\n')\n"
                    "print(json.dumps({'feasible': True, 'total_distance': 115, 'num_routes': 3}))\n"
                )

            if os.name == "nt":
                wrapper = os.path.join(tmp, "fake_solver.cmd")
                with open(wrapper, "w", encoding="utf-8", newline="\r\n") as f:
                    f.write(f'@"{sys.executable}" "{fake_py}" %*\r\n')
            else:
                wrapper = os.path.join(tmp, "fake_solver.sh")
                with open(wrapper, "w", encoding="utf-8", newline="\n") as f:
                    f.write(f'#!/bin/sh\nexec "{sys.executable}" "{fake_py}" "$@"\n')
                os.chmod(wrapper, 0o755)

            good_csv = os.path.join(tmp, "out", "train", "good.csv")
            res_ok = gm.run_grid_instance(
                exe=wrapper,
                vrp_path=os.path.join(tmp, "good.vrp"),
                csv_path=good_csv,
                expected_configs=2,
            )
            self.assertEqual(res_ok["status"], "ok")
            self.assertTrue(gm.is_grid_csv_complete(good_csv, expected_configs=2))
            # Không còn tệp .tmp sót lại.
            leftover = [
                fn for fn in os.listdir(os.path.dirname(good_csv)) if ".tmp." in fn
            ]
            self.assertEqual(leftover, [])

            bad_csv = os.path.join(tmp, "out", "train", "bad.csv")
            res_err = gm.run_grid_instance(
                exe=wrapper,
                vrp_path=os.path.join(tmp, "bad.vrp"),
                csv_path=bad_csv,
                expected_configs=2,
            )
            self.assertEqual(res_err["status"], "error")
            self.assertFalse(os.path.exists(bad_csv))
            leftover_bad = [
                fn for fn in os.listdir(os.path.dirname(bad_csv)) if ".tmp." in fn
            ]
            self.assertEqual(leftover_bad, [])


if __name__ == "__main__":
    unittest.main()
