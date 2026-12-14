"""Kiểm thử đơn vị cho bộ sinh instance CVRP kiểu X (experiments/pa1/generate_instances.py)."""

import csv
import math
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "pa1"))

import generate_instances as gi  # noqa: E402


def parse_vrp_text(text):
    """Bộ đọc nhỏ cho tệp .vrp kiểu CVRPLIB để kiểm chứng dữ liệu sinh ra."""
    headers = {}
    coords = {}
    demands = {}
    depots = []
    section = "HEADER"
    saw_eof = False
    depot_terminated = False

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if saw_eof:
            raise ValueError("Có nội dung sau EOF")
        if line == "EOF":
            saw_eof = True
            section = "EOF"
            continue
        if line in ("NODE_COORD_SECTION", "DEMAND_SECTION", "DEPOT_SECTION"):
            section = line
            continue
        if section == "HEADER":
            key, sep, value = line.partition(":")
            if not sep:
                raise ValueError(f"Header thiếu dấu hai chấm: {line}")
            headers[key.strip()] = value.strip()
        elif section == "NODE_COORD_SECTION":
            parts = line.split()
            if len(parts) != 3:
                raise ValueError(f"Dòng tọa độ không hợp lệ: {line}")
            node_id, x, y = int(parts[0]), int(parts[1]), int(parts[2])
            if node_id in coords:
                raise ValueError(f"Trùng node trong NODE_COORD_SECTION: {node_id}")
            coords[node_id] = (x, y)
        elif section == "DEMAND_SECTION":
            parts = line.split()
            if len(parts) != 2:
                raise ValueError(f"Dòng demand không hợp lệ: {line}")
            node_id, demand = int(parts[0]), int(parts[1])
            if node_id in demands:
                raise ValueError(f"Trùng node trong DEMAND_SECTION: {node_id}")
            demands[node_id] = demand
        elif section == "DEPOT_SECTION":
            if line == "-1":
                depot_terminated = True
            else:
                if depot_terminated:
                    raise ValueError("Có dữ liệu sau -1 trong DEPOT_SECTION")
                depots.append(int(line))

    if not saw_eof:
        raise ValueError("Thiếu EOF")
    if not depot_terminated:
        raise ValueError("DEPOT_SECTION thiếu -1")
    return {
        "headers": headers,
        "coords": coords,
        "demands": demands,
        "depots": depots,
    }


def read_tree_bytes(root):
    """Thu thập toàn bộ đường dẫn tương đối và nội dung byte trong thư mục root."""
    files = {}
    for dirpath, _, filenames in os.walk(root):
        for filename in sorted(filenames):
            full_path = os.path.join(dirpath, filename)
            rel_path = os.path.relpath(full_path, root).replace("\\", "/")
            with open(full_path, "rb") as f:
                files[rel_path] = f.read()
    return files


class GenerateInstancesTest(unittest.TestCase):
    def test_determinism_same_seed_same_text(self):
        """Cùng (split, idx) phải cho cùng văn bản .vrp và cùng dòng manifest."""
        first = gi.generate_instance("train", 7)
        second = gi.generate_instance("train", 7)
        self.assertEqual(gi.format_vrp(first), gi.format_vrp(second))
        self.assertEqual(gi.manifest_row(first), gi.manifest_row(second))

    def test_different_seeds_differ(self):
        """Các chỉ số hoặc tập khác nhau phải cho seed và nội dung khác nhau."""
        a = gi.generate_instance("train", 0)
        b = gi.generate_instance("train", 1)
        c = gi.generate_instance("val", 0)
        d = gi.generate_instance("test", 0)

        self.assertEqual(a["seed"], 100000)
        self.assertEqual(b["seed"], 100001)
        self.assertEqual(c["seed"], 200000)
        self.assertEqual(d["seed"], 300000)

        texts = {gi.format_vrp(x) for x in (a, b, c, d)}
        self.assertEqual(len(texts), 4)

    def test_invariants_and_parse_roundtrip(self):
        """Kiểm tra toàn bộ bất biến CVRP và khả năng đọc lại trên 120 instance."""
        seen_depot_modes = set()
        seen_customer_modes = set()
        seen_demand_modes = set()

        for split in gi.SPLITS:
            for idx in range(40):
                inst = gi.generate_instance(split, idx)
                n = inst["customers"]
                q = inst["capacity"]
                total_demand = inst["total_demand"]
                k_min = inst["k_min"]

                seen_depot_modes.add(inst["depot_mode"])
                seen_customer_modes.add(inst["customer_mode"])
                seen_demand_modes.add(inst["demand_mode"])

                self.assertGreaterEqual(n, 20)
                self.assertLessEqual(n, 99)
                self.assertGreaterEqual(inst["r"], 3.0)
                self.assertLessEqual(inst["r"], 15.0)
                self.assertEqual(len(inst["coords"]), n + 1)
                self.assertEqual(len(inst["demands"]), n + 1)
                self.assertEqual(inst["demands"][0], 0)
                self.assertGreaterEqual(q, max(inst["demands"][1:]))
                self.assertEqual(total_demand, sum(inst["demands"][1:]))
                self.assertEqual(k_min, math.ceil(total_demand / q))

                expected_name = f"G-{split}-{idx:04d}-n{n}-k{k_min}"
                self.assertEqual(inst["name"], expected_name)

                # Kiểm tra tọa độ depot theo chế độ.
                depot = inst["coords"][0]
                if inst["depot_mode"] == "C":
                    self.assertEqual(depot, (500, 500))
                elif inst["depot_mode"] == "E":
                    self.assertEqual(depot, (0, 0))

                # Kiểm tra biên tọa độ và không trùng điểm nào (kể cả depot).
                for x, y in inst["coords"]:
                    self.assertIsInstance(x, int)
                    self.assertIsInstance(y, int)
                    self.assertGreaterEqual(x, 0)
                    self.assertLessEqual(x, 1000)
                    self.assertGreaterEqual(y, 0)
                    self.assertLessEqual(y, 1000)
                self.assertEqual(len(set(inst["coords"])), n + 1)

                # Kiểm tra biên nhu cầu theo demand_mode.
                dmode = inst["demand_mode"]
                if dmode == "UNIT":
                    self.assertTrue(all(d == 1 for d in inst["demands"][1:]))
                else:
                    lo, hi = gi.DEMAND_BOUNDS[dmode]
                    self.assertTrue(all(lo <= d <= hi for d in inst["demands"][1:]))

                # Đọc ngược văn bản .vrp và đối chiếu.
                text = gi.format_vrp(inst)
                self.assertNotIn("\r", text)
                parsed = parse_vrp_text(text)
                headers = parsed["headers"]
                self.assertEqual(headers["NAME"], expected_name)
                self.assertIn(expected_name, headers["COMMENT"])
                self.assertEqual(headers["TYPE"], "CVRP")
                self.assertEqual(int(headers["DIMENSION"]), n + 1)
                self.assertEqual(headers["EDGE_WEIGHT_TYPE"], "EUC_2D")
                self.assertEqual(int(headers["CAPACITY"]), q)
                self.assertEqual(parsed["depots"], [1])
                self.assertEqual(sorted(parsed["coords"].keys()), list(range(1, n + 2)))
                self.assertEqual(sorted(parsed["demands"].keys()), list(range(1, n + 2)))
                self.assertEqual(
                    [parsed["coords"][i] for i in range(1, n + 2)],
                    inst["coords"],
                )
                self.assertEqual(
                    [parsed["demands"][i] for i in range(1, n + 2)],
                    inst["demands"],
                )

        self.assertEqual(seen_depot_modes, set(gi.DEPOT_MODES))
        self.assertEqual(seen_customer_modes, set(gi.CUSTOMER_MODES))
        self.assertEqual(seen_demand_modes, set(gi.DEMAND_MODES))

    def test_cli_output_manifest_and_byte_identical_rerun(self):
        """Chạy CLI hai lần phải ra hai cây thư mục giống hệt từng byte và manifest đúng chuẩn."""
        with tempfile.TemporaryDirectory() as tmp:
            out1 = os.path.join(tmp, "run1")
            out2 = os.path.join(tmp, "run2")

            rc1 = gi.main(["--out", out1, "--train", "4", "--val", "2", "--test", "3"])
            rc2 = gi.main(["--out", out2, "--train", "4", "--val", "2", "--test", "3"])
            self.assertEqual(rc1, 0)
            self.assertEqual(rc2, 0)

            tree1 = read_tree_bytes(out1)
            tree2 = read_tree_bytes(out2)
            self.assertEqual(tree1, tree2)
            # 9 tệp .vrp + 1 tệp manifest.csv = 10 tệp.
            self.assertEqual(len(tree1), 10)
            for rel_path, content in tree1.items():
                self.assertNotIn(b"\r\n", content, f"Phát hiện CRLF ở {rel_path}")

            manifest_path = os.path.join(out1, "manifest.csv")
            with open(manifest_path, "r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                self.assertEqual(reader.fieldnames, gi.MANIFEST_COLUMNS)
                rows = list(reader)
            self.assertEqual(len(rows), 9)

            for row in rows:
                self.assertRegex(row["r"], r"^\d+\.\d{4}$")
                vrp_path = os.path.join(out1, row["split"], f"{row['instance']}.vrp")
                self.assertTrue(os.path.isfile(vrp_path))
                with open(vrp_path, "r", encoding="utf-8") as vf:
                    parsed = parse_vrp_text(vf.read())
                self.assertEqual(parsed["headers"]["NAME"], row["instance"])
                self.assertEqual(int(parsed["headers"]["DIMENSION"]) - 1, int(row["customers"]))
                self.assertEqual(int(parsed["headers"]["CAPACITY"]), int(row["capacity"]))
                self.assertEqual(
                    sum(v for k, v in parsed["demands"].items() if k != 1),
                    int(row["total_demand"]),
                )
                self.assertTrue(
                    re.match(r"^G-(train|val|test)-\d{4}-n\d+-k\d+$", row["instance"])
                )


if __name__ == "__main__":
    unittest.main()
