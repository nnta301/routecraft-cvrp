# Danh mục tĩnh và bộ chọn cấu hình Clarke–Wright trên lưới W1 (PA1)

> **Lưu ý:** **thăm dò sau Cổng 1, chỉ tập kiểm định, quy mô thu nhỏ** (`train = 500`, `val = 100` instance sinh kiểu X). Mọi cấu hình danh mục, bộ chọn và phân tích dưới đây được xây dựng hoàn toàn trên tập `train` và chỉ đánh giá trên tập kiểm định (`val`).

Trên 100 instance của tập kiểm định (`val`), danh mục tĩnh chọn tham lam từ ma trận chi phí lưới 8.820 cấu hình `(λ, μ, ν)` khép được phần lớn khoảng cách từ `W2` (`mean R = 0.9973`) tới cận trên oracle `W1-grid` (`mean R = 0.9741`, khoảng cách `0.02320`): chỉ với `k = 3` lượt chạy Clarke–Wright mỗi instance, `portfolio_k3` đạt `mean R = 0.9888` (cải thiện trung vị `+0.511%` so với `W2`, W/T/L = `65/12/23`, khép `36.7%` khoảng cách `W2 → oracle`); với `k = 10`, `portfolio_k10` đạt `mean R = 0.9818` (`+0.817%` so với `W2`, `77/11/12`, khép `66.6%`); và với `k = 128` (`1.45%` lưới), `portfolio_k128` đạt `mean R = 0.9754` (`+1.609%`, `93/6/1`, khép `94.4%`). Ở hướng chọn cấu hình theo đặc trưng instance, ứng viên tốt nhất theo 5-fold CV trên `train` là `kNN` (`k = 20`, `weights = uniform`, `K = 64`, `cv mean R top-1 = 0.9977`): trên `val`, `selector_top1` đạt `mean R = 0.9940` (cải thiện trung vị `0.000%` so với `W2`, `46/10/44`, khép `14.1%`), còn `selector_top3` (3 lượt CW) đạt `mean R = 0.9890` (`+0.278%`, `61/12/27`, khép `35.6%`) — nhỉnh kém nhẹ so với `portfolio_k3` tĩnh ở cùng ngân sách 3 lượt chạy. Phân tích khả năng dự đoán lý giải rõ nguyên nhân: chỉ cần dịch `±0.1` trên lưới quanh cấu hình oracle của từng instance `val`, `mean R` đã tăng từ `0.9741` lên `0.9938` (`+0.0198`, mất phần lớn lợi ích của oracle), còn chuyển giao theo láng giềng gần nhất (`nn_transfer`, `1.0017`) hay chọn 1 cấu hình tốt nhất theo 27 lớp (`per_class`, `0.9983`) đều không vượt được `W2`. Như vậy, bề mặt chi phí CW theo `(λ, μ, ν)` rất gồ ghề theo từng instance, nên chạy một danh mục tĩnh nhỏ gồm vài cấu hình bổ trợ hiệu quả hơn rõ rệt so với cố dự đoán một cấu hình đơn lẻ.

## Bảng so sánh trên tập kiểm định (`val`, n = 100)

| phương pháp | mean R | cải thiện TV vs W0 (%) | cải thiện TV vs W2 (%) | W/T/L vs W2 | số lượt CW/instance | phần khoảng cách W2→oracle khép được (%) |
|---|---:|---:|---:|:---:|---:|---:|
| W0 | 1.0000 | +0.000 | +0.000 | 43/13/44 | 1 | -11.8% |
| W2 | 0.9973 | +0.000 | +0.000 | 0/100/0 | 1 | +0.0% |
| W4 | 0.9971 | +0.056 | +0.000 | 48/6/46 | 1 | +0.6% |
| portfolio_k1 | 1.0000 | +0.000 | +0.000 | 43/13/44 | 1 | -11.8% |
| **portfolio_k3** | **0.9888** | **+0.177** | **+0.511** | **65/12/23** | **3** | **+36.7%** |
| **portfolio_k10** | **0.9818** | **+1.102** | **+0.817** | **77/11/12** | **10** | **+66.6%** |
| portfolio_k128 | 0.9754 | +2.231 | +1.609 | 93/6/1 | 128 | +94.4% |
| per_class | 0.9983 | +0.000 | +0.000 | 43/10/47 | 1 | -4.4% |
| nn_transfer | 1.0017 | +0.000 | -0.042 | 40/4/56 | 1 | -19.2% |
| random_transfer (TB 20 seed) | 1.0077 | -0.323 | -0.440 | 32.9/5.8/61.4 | 1 | -45.1% |
| **selector_top1** | **0.9940** | **+0.057** | **+0.000** | **46/10/44** | **1** | **+14.1%** |
| **selector_top3** | **0.9890** | **+0.406** | **+0.278** | **61/12/27** | **3** | **+35.6%** |
| oracle_w1_grid | 0.9741 | +2.333 | +1.827 | 94/6/0 | 8820 | +100.0% |

Chú thích công thức:
- `R = D / D_W0` (nhỏ hơn là tốt hơn).
- Cải thiện trung vị (TV) so với `B` (`W0` hoặc `W2`) = trung vị của `(D_B − D) / D_B × 100%` (dương nghĩa là ngắn hơn `B`).
- `W/T/L vs W2`: số instance có `D < D_W2` / `D = D_W2` / `D > D_W2`.
- Phần khoảng cách `W2 → oracle` khép được = `(mean R_W2 − mean R) / (mean R_W2 − mean R_oracle) × 100%`.
- Dòng `W4` lấy từ kết quả đánh giá tập kiểm định (`eval-final/runs.csv`, mô hình đóng băng `clf_d3_i200_additive_0.1`).

## Đường cong danh mục tĩnh theo kích thước `k`

| k | train mean R | val mean R | phần khoảng cách W2→oracle khép được trên val (%) |
|---:|---:|---:|---:|
| 1 | 1.000000 | 1.000000 | -11.8% |
| 2 | 0.992043 | 0.991290 | +25.8% |
| 3 | 0.989182 | 0.988759 | +36.7% |
| 5 | 0.985940 | 0.984803 | +53.8% |
| 10 | 0.982703 | 0.981828 | +66.6% |
| 20 | 0.979965 | 0.978259 | +82.0% |
| 50 | 0.977462 | 0.976131 | +91.1% |
| 128 | 0.976489 | 0.975369 | +94.4% |

Danh mục đóng băng `k = 3` (ba cấu hình đầu thứ tự tham lam):
1. `col 3969`: `(1.0, 0.0, 0.0)` (`W0`)
2. `col 6258`: `(1.5, 0.4, 0.0)`
3. `col 5746`: `(1.4, 0.0, 1.3)`

Bảy cấu hình bổ sung cho danh mục `k = 10`:
4. `col 4460`: `(1.1, 0.2, 0.8)`
5. `col 8146`: `(1.9, 0.9, 1.9)`
6. `col 3088`: `(0.8, 0.0, 0.1)`
7. `col 8542`: `(2.0, 0.7, 1.6)`
8. `col 1819`: `(0.5, 0.2, 1.3)`
9. `col 4410`: `(1.1, 0.0, 0.0)`
10. `col 5004`: `(1.2, 0.7, 0.6)`

## Bộ chọn theo instance (5-fold CV trên `train`, seed = 0)

- Không gian khảo sát: 64 ứng viên gồm `kNN` (`k ∈ {1, 3, 5, 10, 20, 40}`, `weights ∈ {uniform, distance}`, `K ∈ {16, 32, 64, 128}`) và `HistGradientBoostingRegressor` một mô hình cho mỗi cấu hình trong `P_K` (`max_depth ∈ {2, 3}`, `max_iter ∈ {100, 200}`, `K ∈ {16, 32, 64, 128}`), sử dụng 11 đặc trưng mức instance trích xuất hoàn toàn từ tệp `.vrp` và chuẩn hóa z-score trong từng fold huấn luyện.
- Ứng viên thắng CV (mục tiêu `mean R top-1`): **`knn`**, `n_neighbors = 20`, `weights = "uniform"`, `K = 64` (`cv mean R top-1 = 0.997684 ± 0.001534`, `cv mean R top-3 = 0.991409`).
- So sánh nhóm mô hình trên CV: `kNN` trơn (`k = 20..40`) dẫn đầu toàn bộ top 10 ứng viên (`0.9977–0.9982`), trong khi `HistGradientBoostingRegressor` tốt nhất chỉ đạt `0.999441` (`max_depth = 3, max_iter = 100, K = 16`), cho thấy cấu trúc tín hiệu yếu và dễ quá khớp.

## Phân tích khả năng dự đoán (`train → val`)

- **Theo lớp (`depot_mode × customer_mode × tam phân vị r` trên `train`, chỉ dùng `manifest.csv` cho phân tích này)**: ngưỡng tam phân vị `r` trên `train` là `q1 = 7.1654`, `q2 = 11.2458` (27 lớp đầy đủ, 11–31 instance `train`/lớp). Áp dụng cấu hình đơn tốt nhất của từng lớp sang `val` đạt `mean R = 0.9983` (khép `-4.4%` khoảng cách `W2 → oracle`, W/T/L vs `W2` = `43/10/47`).
- **Chuyển giao (Transfer)**:
  - Láng giềng gần nhất trong không gian đặc trưng chuẩn hóa (`nn_transfer`): `mean R = 1.0017` (khép `-19.2%`, W/T/L vs `W2` = `40/4/56`).
  - Chuyển giao ngẫu nhiên qua 20 hạt giống (`random_transfer`): `mean R = 1.0077 ± 0.0029` (khép `-45.1%`, W/T/L TB vs `W2` = `32.9/5.8/61.4`).
- **Độ bền vững quanh oracle (Robustness)**: trung bình trên các điểm láng giềng `±0.1` quanh cấu hình oracle của từng instance `val` (trung bình `16.6` láng giềng, từ `11` đến `26`), `mean R` tăng từ `0.974073` (oracle) lên `0.993841` — suy giảm trung bình `+0.019767` (`+2.037%` so với oracle; suy giảm trung vị `+0.015654`). Độ nhạy cục bộ rất cao này giải thích vì sao ngay cả sai lệch nhỏ khi dự đoán `(λ, μ, ν)` cũng làm mất gần hết lợi ích của oracle.

## Kiểm tra sanity và cách tái lập

- Kiểm tra sanity: `portfolio_k1` trên `val` cho `mean R = 1.000000` (bằng `1.0` chính xác); toàn bộ 8.820 cấu hình trên `train` trùng khớp `train oracle` (`0.976445`); `val oracle` bằng `0.974073` (làm tròn 4 chữ số: `0.9741`).
- Chính sách CPU đã xác minh: tiến trình Python (`PID 35076`) ghim mask `0x540`, mức ưu tiên `BelowNormal`, `--jobs 3`, tổng thời gian chạy `1m43s`.
- **Commit nền**: `981f973` (`981f973645e8f02b452b40d1f35c72b10e90782b`)
- **Ngày chạy**: `2026-12-15` (UTC: `2026-12-15T05:09:46+00:00`)
- Dữ liệu bảng đầy đủ: [`pa1-portfolio.csv`](pa1-portfolio.csv).
- Lệnh tái lập:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/portfolio.py --matrix runtime-output/pa1/grid/matrix.npz --instances C:/Users/ADMIN/Documents/routecraft-cvrp-ag1/runtime-output/pa1/instances --manifest C:/Users/ADMIN/Documents/routecraft-cvrp-ag1/runtime-output/pa1/instances/manifest.csv --eval-runs runtime-output/pa1/eval/runs.csv --w4-runs C:/Users/ADMIN/Documents/routecraft-cvrp-ag1/runtime-output/pa1/eval-final/runs.csv --out runtime-output/pa1/portfolio --jobs 3 --affinity 0x540
```
