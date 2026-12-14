#!/usr/bin/env python3
"""Trích xuất đặc trưng cạnh (cặp khách hàng) cho mô hình học điểm Clarke-Wright W4.

Mỗi hàng tương ứng với một cặp khách hàng ứng viên (i, j) theo chỉ số nội bộ
(1 <= i < j <= n, với 0 là depot) có savings cổ điển s0 = d(0, i) + d(0, j) - d(i, j) > 0,
trong đó mọi khoảng cách được làm tròn theo từng cạnh đúng như bộ giải C++ EUC_2D.

Đặt dbar = trung bình khoảng cách từ depot đến n khách hàng. Bộ 14 đặc trưng
không thứ nguyên (đối xứng theo cặp (i, j)) gồm:

1.  min_d0_over_dbar: min(d0i, d0j) / dbar — khoảng cách nhỏ hơn tới depot đã chuẩn hóa.
2.  max_d0_over_dbar: max(d0i, d0j) / dbar — khoảng cách lớn hơn tới depot đã chuẩn hóa.
3.  dij_over_dbar: dij / dbar — khoảng cách giữa hai khách hàng đã chuẩn hóa.
4.  s0_over_dbar: s0 / dbar — savings cổ điển (d0i + d0j - dij) đã chuẩn hóa.
5.  abs_d0_diff_over_dbar: |d0i - d0j| / dbar — chênh lệch bán kính tới depot đã chuẩn hóa.
6.  angle_i_depot_j: góc i-depot-j theo radian trong [0, pi] tính từ hai vector (i - depot) và (j - depot).
7.  sum_q_over_Q: (qi + qj) / Q — tổng nhu cầu cặp chia cho sức chứa xe Q.
8.  min_q_over_Q: min(qi, qj) / Q — nhu cầu nhỏ hơn trong cặp chia cho Q.
9.  max_q_over_Q: max(qi, qj) / Q — nhu cầu lớn hơn trong cặp chia cho Q.
10. rank_min_over_n: min(rank(j trong láng giềng của i), rank(i trong láng giềng của j)) / n,
    với thứ hạng láng giềng bắt đầu từ 1 (trung bình khi hòa khoảng cách) trên n - 1 khách còn lại.
11. rank_max_over_n: max(rank(j trong láng giềng của i), rank(i trong láng giềng của j)) / n.
12. n_customers: n — số lượng khách hàng của instance (đặc trưng mức instance).
13. total_demand_over_Q: sum(q) / Q — tổng nhu cầu toàn instance chia cho sức chứa xe Q.
14. depot_to_centroid_over_dbar: khoảng cách Euclid từ depot tới trọng tâm tọa độ khách hàng chia cho dbar.
"""

from dataclasses import dataclass
import json
import math
import os

import numpy as np

FEATURE_SCHEMA_VERSION = 1

FEATURE_NAMES = (
    "min_d0_over_dbar",
    "max_d0_over_dbar",
    "dij_over_dbar",
    "s0_over_dbar",
    "abs_d0_diff_over_dbar",
    "angle_i_depot_j",
    "sum_q_over_Q",
    "min_q_over_Q",
    "max_q_over_Q",
    "rank_min_over_n",
    "rank_max_over_n",
    "n_customers",
    "total_demand_over_Q",
    "depot_to_centroid_over_dbar",
)

FEATURE_DESCRIPTIONS = {
    "min_d0_over_dbar": "min(d0i, d0j) / dbar: khoảng cách nhỏ hơn tới depot đã chuẩn hóa theo dbar.",
    "max_d0_over_dbar": "max(d0i, d0j) / dbar: khoảng cách lớn hơn tới depot đã chuẩn hóa theo dbar.",
    "dij_over_dbar": "dij / dbar: khoảng cách giữa i và j đã chuẩn hóa theo dbar.",
    "s0_over_dbar": "s0 / dbar: savings cổ điển (d0i + d0j - dij) đã chuẩn hóa theo dbar.",
    "abs_d0_diff_over_dbar": "|d0i - d0j| / dbar: độ lệch khoảng cách tới depot giữa i và j chia cho dbar.",
    "angle_i_depot_j": "Góc i-depot-j theo radian trong [0, pi].",
    "sum_q_over_Q": "(qi + qj) / Q: tổng nhu cầu của cặp chia cho sức chứa Q.",
    "min_q_over_Q": "min(qi, qj) / Q: nhu cầu nhỏ hơn trong cặp chia cho sức chứa Q.",
    "max_q_over_Q": "max(qi, qj) / Q: nhu cầu lớn hơn trong cặp chia cho sức chứa Q.",
    "rank_min_over_n": "min(rank(i->j), rank(j->i)) / n: thứ hạng láng giềng gần hơn (bắt đầu từ 1, trung bình khi hòa) chia cho n.",
    "rank_max_over_n": "max(rank(i->j), rank(j->i)) / n: thứ hạng láng giềng xa hơn (bắt đầu từ 1, trung bình khi hòa) chia cho n.",
    "n_customers": "n: số lượng khách hàng của instance.",
    "total_demand_over_Q": "sum(q) / Q: tổng nhu cầu toàn bộ khách hàng chia cho sức chứa Q.",
    "depot_to_centroid_over_dbar": "Khoảng cách Euclid từ depot tới trọng tâm các khách hàng chia cho dbar.",
}

S0_OVER_DBAR_INDEX = FEATURE_NAMES.index("s0_over_dbar")
NUM_FEATURES = len(FEATURE_NAMES)


@dataclass(frozen=True)
class VrpInstance:
    """Biểu diễn nội bộ một instance CVRP khớp thứ tự chỉ số nội bộ của bộ giải C++."""

    name: str
    capacity: int
    coords: np.ndarray   # shape (n + 1, 2), float64; chỉ số 0 là depot
    demands: np.ndarray  # shape (n + 1,), int64; chỉ số 0 là depot

    @property
    def num_customers(self):
        """Số lượng khách hàng n (không tính depot)."""
        return int(self.coords.shape[0] - 1)


def parse_vrp_text(text):
    """Đọc nội dung .vrp chuẩn CVRPLIB (EUC_2D) sang VrpInstance theo chỉ số nội bộ của C++."""
    metadata = {}
    coord_map = {}
    coord_order = []
    demand_map = {}
    depot_ids = []
    section = "header"
    depot_terminated = False

    for line_no, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        upper = line.upper()
        if upper == "EOF":
            section = "finished"
            continue
        if section == "finished":
            raise ValueError(f"Dòng {line_no}: không được có nội dung sau EOF")
        if upper in ("NODE_COORD_SECTION", "DEMAND_SECTION", "DEPOT_SECTION"):
            section = upper
            continue

        if section == "header":
            if ":" not in line:
                raise ValueError(f"Dòng {line_no}: dòng header thiếu dấu ':'")
            key, value = line.split(":", 1)
            metadata[key.strip().upper()] = value.strip()
        elif section == "NODE_COORD_SECTION":
            parts = line.split()
            if len(parts) != 3:
                raise ValueError(f"Dòng {line_no}: NODE_COORD_SECTION cần đúng 3 trường")
            node_id = parts[0]
            if node_id in coord_map:
                raise ValueError(f"Dòng {line_no}: trùng node {node_id} trong NODE_COORD_SECTION")
            coord_map[node_id] = (float(parts[1]), float(parts[2]))
            coord_order.append(node_id)
        elif section == "DEMAND_SECTION":
            parts = line.split()
            if len(parts) != 2:
                raise ValueError(f"Dòng {line_no}: DEMAND_SECTION cần đúng 2 trường")
            node_id = parts[0]
            if node_id in demand_map:
                raise ValueError(f"Dòng {line_no}: trùng node {node_id} trong DEMAND_SECTION")
            demand_map[node_id] = int(parts[1])
        elif section == "DEPOT_SECTION":
            if depot_terminated:
                raise ValueError(f"Dòng {line_no}: dữ liệu thừa sau -1 trong DEPOT_SECTION")
            if line == "-1":
                depot_terminated = True
                continue
            depot_ids.append(line)

    if metadata.get("EDGE_WEIGHT_TYPE", "").upper() != "EUC_2D":
        raise ValueError(f"Chỉ hỗ trợ EDGE_WEIGHT_TYPE: EUC_2D, nhận {metadata.get('EDGE_WEIGHT_TYPE')!r}")
    if "DIMENSION" not in metadata or "CAPACITY" not in metadata:
        raise ValueError("Thiếu DIMENSION hoặc CAPACITY trong tệp .vrp")

    dimension = int(metadata["DIMENSION"])
    capacity = int(metadata["CAPACITY"])
    if capacity <= 0:
        raise ValueError(f"CAPACITY phải dương: {capacity}")
    if len(coord_order) != dimension or len(demand_map) != dimension:
        raise ValueError("Số node trong tọa độ hoặc nhu cầu không khớp DIMENSION")
    if len(depot_ids) != 1:
        raise ValueError(f"Instance phải có đúng 1 depot, nhận {len(depot_ids)}")

    depot_id = depot_ids[0]
    if depot_id not in coord_map or depot_id not in demand_map:
        raise ValueError(f"Depot {depot_id} thiếu tọa độ hoặc nhu cầu")

    # Chỉ số nội bộ 0 là depot; 1..n giữ đúng thứ tự NODE_COORD_SECTION như vrp_parser.cpp.
    ordered_ids = [depot_id] + [nid for nid in coord_order if nid != depot_id]
    coords = np.array([coord_map[nid] for nid in ordered_ids], dtype=np.float64)
    demands = np.array([demand_map[nid] for nid in ordered_ids], dtype=np.int64)

    if np.any(demands[1:] < 0) or np.any(demands[1:] > capacity):
        raise ValueError("Có khách hàng có nhu cầu âm hoặc vượt CAPACITY")

    name = metadata.get("NAME", "unnamed")
    return VrpInstance(name=name, capacity=capacity, coords=coords, demands=demands)


def parse_vrp_file(path):
    """Đọc một tệp .vrp từ đường dẫn path."""
    with open(path, "r", encoding="utf-8") as f:
        return parse_vrp_text(f.read())


def compute_distance_matrix(coords):
    """Tính ma trận khoảng cách EUC_2D làm tròn nguyên từng cạnh (khớp std::llround(std::hypot))."""
    coords_arr = np.asarray(coords, dtype=np.float64)
    if coords_arr.ndim != 2 or coords_arr.shape[1] != 2:
        raise ValueError("coords phải có dạng (num_nodes, 2)")
    dx = coords_arr[:, 0:1] - coords_arr[None, :, 0]
    dy = coords_arr[:, 1:2] - coords_arr[None, :, 1]
    raw = np.hypot(dx, dy)
    # Với khoảng cách không âm, floor(x + 0.5) trùng khớp std::llround(x) (làm tròn 0.5 ra xa 0).
    dist = np.floor(raw + 0.5).astype(np.int64)
    np.fill_diagonal(dist, 0)
    return dist


def compute_neighbor_ranks(dist_matrix):
    """Tính ma trận thứ hạng láng giềng chuẩn hóa rank(a -> b) / n cho các khách 1..n.

    Với mỗi khách a (chỉ số 0..n-1 tương ứng node nội bộ 1..n), xếp hạng n - 1 khách còn lại
    theo khoảng cách tăng dần (thứ hạng bắt đầu từ 1, lấy trung bình khi bằng khoảng cách)
    rồi chia cho n.
    """
    cust_dist = np.asarray(dist_matrix[1:, 1:], dtype=np.int64)
    n = int(cust_dist.shape[0])
    ranks = np.zeros((n, n), dtype=np.float64)
    if n <= 1:
        return ranks

    all_idx = np.arange(n)
    for a in range(n):
        mask = all_idx != a
        row = cust_dist[a, mask]
        sorted_row = np.sort(row)
        left = np.searchsorted(sorted_row, row, side="left")
        right = np.searchsorted(sorted_row, row, side="right")
        # Thứ hạng trung bình bắt đầu từ 1: 1 + left + 0.5 * (right - left - 1) = 0.5 * (left + right + 1).
        ranks[a, mask] = 0.5 * (left + right + 1.0) / float(n)
    return ranks


def extract_instance_features(instance):
    """Trích xuất ma trận đặc trưng 14 chiều cho mọi cặp ứng viên (i < j, s0 > 0) của instance."""
    n = instance.num_customers
    if n < 2:
        return {
            "X": np.empty((0, NUM_FEATURES), dtype=np.float64),
            "pairs": np.empty((0, 2), dtype=np.int32),
            "savings": np.empty((0,), dtype=np.int64),
            "dbar": 0.0,
            "num_customers": n,
        }

    dist_matrix = compute_distance_matrix(instance.coords)
    d0 = dist_matrix[0, 1:].astype(np.float64)
    dbar = float(np.mean(d0))
    if not math.isfinite(dbar) or dbar <= 0.0:
        raise ValueError(f"Khoảng cách trung bình tới depot dbar phải dương cho {instance.name}: {dbar}")

    # Sinh toàn bộ cặp 1 <= i < j <= n theo thứ tự từ điển (i tăng dần, rồi j tăng dần).
    iu, ju = np.triu_indices(n, k=1)
    i_nodes = iu + 1
    j_nodes = ju + 1

    d0i_int = dist_matrix[0, i_nodes]
    d0j_int = dist_matrix[0, j_nodes]
    dij_int = dist_matrix[i_nodes, j_nodes]
    s0_int = d0i_int + d0j_int - dij_int

    cand_mask = s0_int > 0
    iu = iu[cand_mask]
    ju = ju[cand_mask]
    i_nodes = i_nodes[cand_mask]
    j_nodes = j_nodes[cand_mask]
    s0_int = s0_int[cand_mask]

    num_cands = int(i_nodes.shape[0])
    pairs = np.column_stack((i_nodes, j_nodes)).astype(np.int32)
    if num_cands == 0:
        return {
            "X": np.empty((0, NUM_FEATURES), dtype=np.float64),
            "pairs": pairs,
            "savings": s0_int.astype(np.int64),
            "dbar": dbar,
            "num_customers": n,
        }

    d0i = d0i_int[cand_mask].astype(np.float64)
    d0j = d0j_int[cand_mask].astype(np.float64)
    dij = dij_int[cand_mask].astype(np.float64)
    s0 = s0_int.astype(np.float64)

    # Góc i-depot-j trong [0, pi] dùng atan2(|cross|, dot) để chính xác số học gần 0 và pi.
    depot_xy = instance.coords[0]
    rel_xy = instance.coords[1:] - depot_xy
    vi = rel_xy[iu]
    vj = rel_xy[ju]
    cross = np.abs(vi[:, 0] * vj[:, 1] - vi[:, 1] * vj[:, 0])
    dot = vi[:, 0] * vj[:, 0] + vi[:, 1] * vj[:, 1]
    angles = np.arctan2(cross, dot)
    zero_vec = ((vi[:, 0] == 0.0) & (vi[:, 1] == 0.0)) | ((vj[:, 0] == 0.0) & (vj[:, 1] == 0.0))
    angles = np.where(zero_vec, 0.0, angles)

    # Đặc trưng nhu cầu chuẩn hóa theo sức chứa Q.
    cap = float(instance.capacity)
    cust_demands = instance.demands[1:].astype(np.float64)
    qi = cust_demands[iu]
    qj = cust_demands[ju]

    # Thứ hạng láng giềng đối xứng (min và max của hai chiều).
    ranks = compute_neighbor_ranks(dist_matrix)
    r_ij = ranks[iu, ju]
    r_ji = ranks[ju, iu]
    rank_min = np.minimum(r_ij, r_ji)
    rank_max = np.maximum(r_ij, r_ji)

    # Đặc trưng mức instance.
    n_feat = np.full(num_cands, float(n), dtype=np.float64)
    total_demand_norm = np.full(num_cands, float(np.sum(cust_demands)) / cap, dtype=np.float64)
    centroid = np.mean(instance.coords[1:], axis=0)
    depot_centroid_dist = math.hypot(float(centroid[0] - depot_xy[0]), float(centroid[1] - depot_xy[1]))
    depot_centroid_norm = np.full(num_cands, depot_centroid_dist / dbar, dtype=np.float64)

    X = np.column_stack((
        np.minimum(d0i, d0j) / dbar,
        np.maximum(d0i, d0j) / dbar,
        dij / dbar,
        s0 / dbar,
        np.abs(d0i - d0j) / dbar,
        angles,
        (qi + qj) / cap,
        np.minimum(qi, qj) / cap,
        np.maximum(qi, qj) / cap,
        rank_min,
        rank_max,
        n_feat,
        total_demand_norm,
        depot_centroid_norm,
    )).astype(np.float64)

    return {
        "X": X,
        "pairs": pairs,
        "savings": s0_int.astype(np.int64),
        "dbar": dbar,
        "num_customers": n,
    }


def load_edge_labels(label_path):
    """Đọc nhãn tần suất cạnh từ tệp JSON nhãn PyVRP, trả về dict {(i, j): freq} với i < j."""
    with open(label_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    edge_map = {}
    for entry in data.get("edges", []):
        if len(entry) != 3:
            raise ValueError(f"Mục cạnh không hợp lệ trong {label_path}: {entry}")
        a, b, freq = int(entry[0]), int(entry[1]), float(entry[2])
        if a == b or a <= 0 or b <= 0:
            raise ValueError(f"Chỉ số cạnh không hợp lệ trong {label_path}: ({a}, {b})")
        key = (a, b) if a < b else (b, a)
        edge_map[key] = freq
    return edge_map


def list_split_vrp_files(instances_dir, split):
    """Liệt kê (instance_name, vrp_path) theo thứ tự tên tăng dần trong <instances_dir>/<split>."""
    split_dir = os.path.join(instances_dir, split)
    if not os.path.isdir(split_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục split: {split_dir}")
    names = sorted(fname for fname in os.listdir(split_dir) if fname.lower().endswith(".vrp"))
    if not names:
        raise ValueError(f"Không có tệp .vrp nào trong {split_dir}")
    return [(os.path.splitext(fname)[0], os.path.join(split_dir, fname)) for fname in names]


def build_split_dataset(instances_dir, split, labels_dir=None, include_labels=True):
    """Xây dựng bộ đặc trưng gộp cho toàn bộ instance thuộc một split.

    Khi include_labels=False (ví dụ tập test), không bao giờ đọc nhãn từ labels_dir.
    """
    items = list_split_vrp_files(instances_dir, split)
    x_chunks = []
    pair_chunks = []
    savings_chunks = []
    y_freq_chunks = []
    instance_names = []
    num_customers_list = []
    offsets = [0]

    for inst_name, vrp_path in items:
        inst = parse_vrp_file(vrp_path)
        feat = extract_instance_features(inst)
        x_chunks.append(feat["X"])
        pair_chunks.append(feat["pairs"])
        savings_chunks.append(feat["savings"])
        instance_names.append(inst_name)
        num_customers_list.append(feat["num_customers"])
        offsets.append(offsets[-1] + int(feat["X"].shape[0]))

        if include_labels:
            if not labels_dir:
                raise ValueError("Cần cung cấp labels_dir khi include_labels=True")
            label_path = os.path.join(labels_dir, split, f"{inst_name}.json")
            if not os.path.isfile(label_path):
                raise FileNotFoundError(f"Thiếu tệp nhãn: {label_path}")
            edge_map = load_edge_labels(label_path)
            pairs = feat["pairs"]
            freqs = np.array(
                [edge_map.get((int(i), int(j)), 0.0) for i, j in pairs],
                dtype=np.float64,
            )
            y_freq_chunks.append(freqs)

    X = np.vstack(x_chunks) if x_chunks else np.empty((0, NUM_FEATURES), dtype=np.float64)
    pairs = np.vstack(pair_chunks) if pair_chunks else np.empty((0, 2), dtype=np.int32)
    savings = np.concatenate(savings_chunks) if savings_chunks else np.empty((0,), dtype=np.int64)

    dataset = {
        "schema_version": np.int64(FEATURE_SCHEMA_VERSION),
        "feature_names": np.array(FEATURE_NAMES),
        "split": str(split),
        "X": X,
        "pairs": pairs,
        "savings": savings,
        "instance_names": np.array(instance_names),
        "num_customers": np.array(num_customers_list, dtype=np.int32),
        "offsets": np.array(offsets, dtype=np.int64),
        "has_labels": np.bool_(include_labels),
    }
    if include_labels:
        y_freq = np.concatenate(y_freq_chunks) if y_freq_chunks else np.empty((0,), dtype=np.float64)
        dataset["y_freq"] = y_freq
        dataset["y_bin"] = (y_freq >= 0.5).astype(np.int8)
    return dataset


def save_dataset_npz(path, dataset):
    """Lưu bộ đặc trưng split ra tệp .npz nén để tái sử dụng nhanh."""
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    np.savez_compressed(path, **dataset)


def load_dataset_npz(path):
    """Đọc bộ đặc trưng từ tệp .npz và chuyển về dict Python."""
    with np.load(path, allow_pickle=False) as data:
        result = {key: data[key] for key in data.files}
    if int(result.get("schema_version", -1)) != FEATURE_SCHEMA_VERSION:
        raise ValueError(f"Phiên bản schema cache không khớp trong {path}")
    saved_names = tuple(str(x) for x in result["feature_names"].tolist())
    if saved_names != FEATURE_NAMES:
        raise ValueError(f"Danh sách đặc trưng cache không khớp trong {path}")
    result["split"] = str(result["split"].item()) if hasattr(result["split"], "item") else str(result["split"])
    result["has_labels"] = bool(result["has_labels"].item())
    return result


def write_score_csv(path, num_customers, candidate_pairs, candidate_scores):
    """Ghi tệp điểm cặp CSV chuẩn data-contract cho cw-scores (kết thúc dòng LF).

    Mọi cặp 1 <= i < j <= num_customers đều xuất hiện đúng một lần; các cặp không phải
    ứng viên (savings <= 0) nhận điểm 0.
    """
    if num_customers < 2:
        raise ValueError(f"Instance phải có ít nhất 2 khách hàng để ghi CSV điểm: {num_customers}")
    pairs_arr = np.asarray(candidate_pairs, dtype=np.int64)
    scores_arr = np.asarray(candidate_scores, dtype=np.float64)
    if pairs_arr.shape[0] != scores_arr.shape[0]:
        raise ValueError("Số lượng cặp ứng viên và số lượng điểm không khớp")

    score_table = np.zeros((num_customers + 1, num_customers + 1), dtype=np.float64)
    for (i, j), val in zip(pairs_arr, scores_arr):
        fval = float(val)
        if not math.isfinite(fval):
            raise ValueError(f"Điểm không hữu hạn tại cặp ({i}, {j}): {fval}")
        if fval == 0.0:
            fval = 0.0
        score_table[int(i), int(j)] = fval

    lines = ["i,j,score"]
    for i in range(1, num_customers):
        row_scores = score_table[i]
        for j in range(i + 1, num_customers + 1):
            val = float(row_scores[j])
            score_str = "0" if val == 0.0 else f"{val:.12g}"
            lines.append(f"{i},{j},{score_str}")

    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
