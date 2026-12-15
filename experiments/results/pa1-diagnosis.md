# Chẩn đoán thứ tự ghép theo điểm cạnh W4 trên tập kiểm định PA1

> **Bối cảnh:** Kết quả **thăm dò sau Cổng 1, tập kiểm định, quy mô thu nhỏ** (100 instance `val`, không chạm tập `test`). Giá trị tham chiếu `D_PyVRP` là `best_cost` tốt nhất trong 3 seed chạy PyVRP với giới hạn thời gian ngắn (`2 + 0,05·n` giây mỗi seed), không phải nghiệm tối ưu đã chứng minh hay BKS.

## Tóm tắt

Kiểm chứng pipeline bằng `best_edges` tái lập chính xác `best_cost` trên toàn bộ `100/100` instance `val` (`0` instance có `D > best_cost`, `0/5.275` cạnh lời giải tốt nhất có `s0 ≤ 0`, `D/D_PyVRP = 1,0000`), loại trừ hoàn toàn nguy cơ lệch chỉ số giữa Python và C++; đồng nhất thức `D = Σ 2·d0i − Σ s0` khớp tuyệt đối với sai số lớn nhất bằng `0` trên toàn bộ `2.800/2.800` lượt chạy khả thi. Dù xác suất cạnh `p` của mô hình `W4` đạt AUC gộp `0,9768` và `precision@(n − m) = 0,5813` (gấp `2,1×` so với `W0` là `0,2736`), xếp thứ tự ghép chỉ theo `p` (`p_only`) tệ hơn `W0` tới `+15,82%` (`D/D_W0 = 1,1582`, nhiều hơn `+1,11` tuyến và mất `2.104,8` đơn vị `Σ s0`). Nguyên nhân hội tụ ở cả bốn cơ chế: AUC gộp bị thổi phồng bởi các cặp xa dễ loại (AUC `10-NN` tụt còn `0,8905`), `p` hành xử gần với thứ tự khoảng cách `neg_dist` (`D/D_W0 = 1,1220`) và bỏ sót số hạng depot nên đưa nhiều cặp gần depot vào top `(n − m)`, phần đuôi của `p` thiếu thông tin savings (thay bằng `s0` ở `two_phase_0.8` cắt `88%` phần vượt chi phí), và Clarke–Wright một lượt tham lam không thể sửa lỗi ghép sớm (ngay cả khi `freq_sigma_0.2` đạt `precision@(n − m) = 0,9001` và AUC `0,9898`, trung bình `D/D_W0` đã tăng lên `1,0266`, tệ hơn `W0`). Vì vậy mọi dạng kết hợp buộc phải thu nhỏ trọng số của `p` về nhiễu nhẹ quanh `s0` (`w4_best`: `D/D_W0 = 0,9971`, vượt đối chứng nhiễu đều `s0_unif = 1,0077` nhưng chỉ hòa `W2 = 0,9973`).

## Bảng tổng hợp theo biến thể (`val`, n = 100)

| biến thể | seeds | D/D_W0 TB | D/D_W0 TV | D/D_PyVRP TB | D/D_PyVRP TV | prec@(n − m) TB | prec@(n − m) TV | m TB | m TV | Σ s0 TB | Σ s0 TV |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `best_edges` | 1 | 0.9497 | 0.9527 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 8.83 | 8.00 | 56469.3 | 48573.0 |
| `w0` | 1 | 1.0000 | 1.0000 | 1.0538 | 1.0496 | 0.2736 | 0.2523 | 9.04 | 8.00 | 55805.6 | 47940.0 |
| `freq_sigma_0` | 1 | 0.9598 | 0.9564 | 1.0108 | 1.0000 | 0.9460 | 1.0000 | 8.91 | 8.00 | 56304.5 | 48573.0 |
| `freq_sigma_0.1` | 3 | 0.9699 | 0.9605 | 1.0215 | 1.0000 | 0.9451 | 1.0000 | 8.93 | 8.00 | 56143.4 | 48573.0 |
| `freq_sigma_0.2` | 3 | 1.0266 | 0.9808 | 1.0815 | 1.0049 | 0.9001 | 0.9502 | 9.10 | 8.00 | 55220.1 | 48060.3 |
| `freq_sigma_0.3` | 3 | 1.4096 | 1.3930 | 1.4867 | 1.4435 | 0.7367 | 0.7667 | 9.58 | 8.33 | 50184.5 | 42817.7 |
| `s0_unif` | 10 | 1.0077 | 1.0058 | 1.0616 | 1.0590 | 0.2729 | 0.2601 | 9.05 | 8.00 | 55696.3 | 47987.5 |
| `neg_dist` | 1 | 1.1220 | 1.1191 | 1.1819 | 1.1684 | 0.4863 | 0.4907 | 9.86 | 8.50 | 54202.9 | 46567.5 |
| `p_only` | 1 | 1.1582 | 1.1523 | 1.2202 | 1.2078 | 0.5813 | 0.5882 | 10.15 | 9.00 | 53700.8 | 45719.0 |
| `w4_best` | 1 | 0.9971 | 0.9994 | 1.0503 | 1.0476 | 0.2929 | 0.2789 | 9.16 | 8.00 | 55812.8 | 48061.5 |
| `two_phase_0.5` | 1 | 1.0489 | 1.0354 | 1.1047 | 1.0852 | 0.5136 | 0.5241 | 9.30 | 8.00 | 55192.8 | 47037.0 |
| `two_phase_0.8` | 1 | 1.0187 | 1.0000 | 1.0733 | 1.0557 | 0.3252 | 0.3130 | 9.03 | 8.00 | 55586.5 | 47728.0 |
| `two_phase_0.9` | 1 | 1.0190 | 1.0000 | 1.0739 | 1.0558 | 0.2743 | 0.2623 | 9.03 | 8.00 | 55570.5 | 47789.0 |

Ghi chú: với mỗi biến thể nhiều seed (`freq_sigma_*`: 3 seed; `s0_unif`: 10 seed), các chỉ số được tính trung bình theo từng instance trước rồi lấy trung bình (`TB`) và trung vị (`TV`) trên 100 instance. Dữ liệu tổng hợp dạng CSV: [`pa1-diagnosis.csv`](pa1-diagnosis.csv); điểm vẽ đồ thị `D/D_W0` theo `precision@(n − m)` cho từng `(variant, seed)` nằm tại `runtime-output/pa1/diag/fig1_points.csv`.

## Bảng AUC (nhãn dương = 5.275 cạnh khách-khách của lời giải tốt nhất PyVRP)

| điểm xếp hạng | AUC gộp (pooled) | AUC theo instance (TB) | AUC theo instance (TV) | AUC 10-NN (gộp) | AUC 10-NN theo instance (TV) |
|---|---:|---:|---:|---:|---:|
| `p` (`p_only`, W4) | 0.9768 | 0.9704 | 0.9760 | 0.8905 | 0.8924 |
| `s0` (`s0/dbar`, W0) | 0.7901 | 0.8126 | 0.7959 | 0.6070 | 0.6219 |
| `freq_sigma_0` | 0.9997 | 0.9995 | 1.0000 | 0.9982 | 1.0000 |
| `freq_sigma_0.1` | 0.9990 | 0.9989 | 1.0000 | 0.9976 | 1.0000 |
| `freq_sigma_0.2` | 0.9898 | 0.9917 | 0.9993 | 0.9886 | 0.9992 |
| `freq_sigma_0.3` | 0.9696 | 0.9740 | 0.9858 | 0.9682 | 0.9848 |

Ghi chú: tập cặp `10-NN` gồm `37.210 / 211.510` (`17,6%`) cặp ứng viên trong đó `j` thuộc 10 láng giềng gần nhất của `i` hoặc ngược lại.

## Kiểm định các giả thuyết M1–M4

- **M1 (AUC gộp bị chi phối bởi các cặp xa dễ phân biệt) — Ủng hộ:** AUC của `p` giảm mạnh từ `0,9768` (gộp) xuống `0,8905` trên tập `10-NN` (`-0,0863`) và `precision@(n − m)` chỉ đạt `0,5813` (`2.201/5.275` dương tính giả trong top `(n − m)`).
- **M2 (`p` gần với thứ tự khoảng cách `λ → ∞`, đánh mất số hạng depot) — Ủng hộ:** `neg_dist` (`D/D_W0 = 1,1220`, `m = 9,86`, `Σ s0 = 54.202,9`) tái tạo cùng mẫu suy giảm với `p_only` (`D/D_W0 = 1,1582`, `m = 10,15`, `Σ s0 = 53.700,8`), và trung bình `min(d0i, d0j)/dbar` của dương tính giả trong top `(n − m)` của `p_only` thấp hơn cạnh đúng (`0,9417` so với `0,9676` gộp; `0,9206` so với `0,9636` trung bình theo instance), cho thấy `p` ưu tiên ghép các cặp gần depot có savings nhỏ.
- **M3 (sau các cặp tự tin, thứ tự theo `p` không còn mang thông tin savings) — Ủng hộ:** thay phần đuôi `p < τ` bằng `s0` giảm mạnh `D/D_W0` từ `1,1582` (`p_only`) xuống `1,0489` (`two_phase_0.5`), `1,0187` (`two_phase_0.8`, trung vị `1,0000`) và `1,0190` (`two_phase_0.9`, trung vị `1,0000`), xóa tới `88%` phần thiệt hại so với `W0` dù vẫn không thắng được `W0` ở trung bình.
- **M4 (tham lam một lượt không thể sửa vài phép ghép sai ban đầu) — Ủng hộ mạnh:** ngay khi thêm nhiễu nhỏ vào nhãn thật `freq`, `freq_sigma_0.2` đạt `precision@(n − m) = 0,9001` và AUC `0,9898` nhưng trung bình `D/D_W0` đã vọt lên `1,0266` (`freq_sigma_0.3` ở `precision@(n − m) = 0,7367` vọt lên `1,4096`), và ngay cả `two_phase_0.9` (chỉ đưa trung bình `1,4` cặp/instance có `p ≥ 0,9` lên trước `s0`) vẫn chịu trung bình `D/D_W0 = 1,0190`.

## Kiểm tra pipeline và tái lập

- **Kiểm tra `best_edges`**: `0/100` instance có `D > best_cost`, `0/5.275` cạnh lời giải tốt nhất có `s0 ≤ 0`, độ lệch trung vị `+0,0000%`.
- **Kiểm tra đồng nhất thức `D = Σ 2·d0i − Σ s0`**: sai số tuyệt đối lớn nhất = `0` trên toàn bộ `2.800/2.800` lượt chạy `ok`.
- **Commit nền (`feat/75-diagnose-w4`)**: `3d830be` (`3d830be13707d404566690f01ad86cfc1f1cdb9b`).
- **Ngày chạy**: `2026-12-15` (UTC: `2026-12-15T05:02:00+00:00`, thời gian chạy `31,8s`).
- **Môi trường**: Windows 11, bản build Release `build/Release/bin/Release/routecraft.exe`, Python `.venv` (`numpy 2.5.5`, `scikit-learn 1.9.1`), 3 worker song song, ghim CPU mask `0x15` và mức ưu tiên `BelowNormal` (đã xác minh tiến trình chính và `2.800/2.800` lượt worker).

Lệnh đã chạy:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/diagnose_w4.py \
    --instances runtime-output/pa1/instances \
    --labels runtime-output/pa1/labels \
    --w4-dir runtime-output/pa1/w4 \
    --eval-runs runtime-output/pa1/eval-final/runs.csv \
    --out runtime-output/pa1/diag \
    --exe build/Release/bin/Release/routecraft.exe \
    --jobs 3 --affinity 0x15
```
