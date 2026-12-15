# Danh mục tham số đã khóa trên CVRPLIB A, B, P (mô tả) và hình minh họa PA1

> **Phạm vi và diễn giải:** Kết quả trên 73 instance CVRPLIB (set A, B, P) là **ngoài miền, chỉ mô tả; danh mục chọn trên train sinh, không chỉnh trên A/B/P; không phải tiêu chí chính của giao thức**. BKS của CVRPLIB A, B, P là nghiệm tối ưu khi cố định đúng `k` xe; đề tài không giới hạn số xe nên trường hợp dùng ít xe hơn (`m < k`) có thể cho `D < BKS` (gap âm) mà vẫn hợp lệ.

## Tóm tắt

Trên toàn bộ 73 instance CVRPLIB A, B, P (đều hợp lệ `73/73` và khớp `W0` với `baseline-nn-cw.csv` `73/73`), danh mục tham số đã khóa trên tập `train` sinh giảm gap trung bình so với BKS từ `5.42%` (`W0`, trung vị `5.23%`) và `4.58%` (`W2`, trung vị `4.32%`) xuống còn `3.88%` (`portfolio k = 3`, trung vị `3.36%`) và `3.00%` (`portfolio k = 10`, trung vị `2.94%`), so với cận trên oracle `W1-grid` là `2.00%` (trung vị `2.16%`). Theo từng instance trên tổng 73 bài, `portfolio k = 10` đạt W/T/L `60/11/2` so với `W2` (trung vị Δ `-1.13%`) và `65/8/0` so với `W0` (trung vị Δ `-1.81%`, không thua bài nào vì `W0` là cấu hình đầu danh mục).

## Bảng kết quả trên CVRPLIB A, B, P (ngoài miền, chỉ mô tả)

| tập | phương pháp | n | ok | gap TB (%) | gap trung vị (%) | số tuyến TB | m − k TB |
|---|---|---:|---:|---:|---:|---:|---:|
| A | W0 | 27 | 27 | 5.11 | 4.37 | 7.37 | +0.30 |
| A | W2 | 27 | 27 | 3.94 | 4.15 | 7.26 | +0.19 |
| A | portfolio k = 3 | 27 | 27 | 3.40 | 3.13 | 7.37 | +0.30 |
| A | portfolio k = 10 | 27 | 27 | 2.90 | 2.77 | 7.33 | +0.26 |
| A | W1-grid (oracle) | 27 | 27 | 2.16 | 2.12 | 7.15 | +0.07 |
| B | W0 | 23 | 23 | 4.10 | 3.36 | 7.52 | +0.35 |
| B | W2 | 23 | 23 | 3.81 | 3.30 | 7.43 | +0.26 |
| B | portfolio k = 3 | 23 | 23 | 3.49 | 2.97 | 7.48 | +0.30 |
| B | portfolio k = 10 | 23 | 23 | 2.62 | 2.74 | 7.39 | +0.22 |
| B | W1-grid (oracle) | 23 | 23 | 1.87 | 1.83 | 7.35 | +0.17 |
| P | W0 | 23 | 23 | 7.11 | 7.65 | 7.83 | +0.39 |
| P | W2 | 23 | 23 | 6.11 | 6.31 | 8.00 | +0.57 |
| P | portfolio k = 3 | 23 | 23 | 4.84 | 4.89 | 7.91 | +0.48 |
| P | portfolio k = 10 | 23 | 23 | 3.48 | 3.79 | 7.87 | +0.43 |
| P | W1-grid (oracle) | 23 | 23 | 1.94 | 2.30 | 7.74 | +0.30 |
| **tổng** | **W0** | **73** | **73** | **5.42** | **5.23** | **7.56** | **+0.34** |
| **tổng** | **W2** | **73** | **73** | **4.58** | **4.32** | **7.55** | **+0.33** |
| **tổng** | **portfolio k = 3** | **73** | **73** | **3.88** | **3.36** | **7.58** | **+0.36** |
| **tổng** | **portfolio k = 10** | **73** | **73** | **3.00** | **2.94** | **7.52** | **+0.30** |
| **tổng** | **W1-grid (oracle)** | **73** | **73** | **2.00** | **2.16** | **7.40** | **+0.18** |

Ghi chú: số liệu `W1-grid (oracle)` sao chép nguyên trạng từ [`w1-grid.csv`](w1-grid.csv) (`config=cw-grid`). Quy tắc chọn `best-of-k` cho danh mục: quãng đường nhỏ nhất, hòa chọn ít tuyến hơn, rồi cấu hình đứng trước trong danh mục. Mọi bộ tham số danh mục được đọc theo đúng tọa độ `float64` của `matrix.npz` để tránh sai khác 1-ULP.

### So sánh theo cặp trên A, B, P

`Δ (%) = (D_A − D_B) / D_B × 100%` (âm là A ngắn hơn B); `W / T / L` đếm thắng / hòa / thua theo tổng quãng đường.

| cặp (A vs B) | tập | n | W / T / L | trung vị Δ (%) | trung bình Δ (%) |
|---|---|---:|:---:|---:|---:|
| portfolio k = 10 vs W2 | A | 27 | 21/4/2 | -0.65 | -0.98 |
| portfolio k = 10 vs W2 | B | 23 | 19/4/0 | -0.63 | -1.14 |
| portfolio k = 10 vs W2 | P | 23 | 20/3/0 | -2.04 | -2.44 |
| **portfolio k = 10 vs W2** | **tổng** | **73** | **60/11/2** | **-1.13** | **-1.49** |
| portfolio k = 10 vs W0 | A | 27 | 26/1/0 | -1.83 | -2.08 |
| portfolio k = 10 vs W0 | B | 23 | 18/5/0 | -0.59 | -1.39 |
| portfolio k = 10 vs W0 | P | 23 | 21/2/0 | -2.97 | -3.31 |
| **portfolio k = 10 vs W0** | **tổng** | **73** | **65/8/0** | **-1.81** | **-2.25** |
| portfolio k = 3 vs W2 | A | 27 | 17/4/6 | -0.17 | -0.51 |
| portfolio k = 3 vs W2 | B | 23 | 12/4/7 | -0.16 | -0.32 |
| portfolio k = 3 vs W2 | P | 23 | 17/4/2 | -1.02 | -1.19 |
| **portfolio k = 3 vs W2** | **tổng** | **73** | **46/12/15** | **-0.50** | **-0.66** |
| portfolio k = 3 vs W0 | A | 27 | 21/6/0 | -1.09 | -1.61 |
| portfolio k = 3 vs W0 | B | 23 | 8/15/0 | +0.00 | -0.57 |
| portfolio k = 3 vs W0 | P | 23 | 18/5/0 | -1.18 | -2.07 |
| **portfolio k = 3 vs W0** | **tổng** | **73** | **47/26/0** | **-0.69** | **-1.43** |

## Cơ cấu đóng góp của danh mục k = 10 trên tập `test` (n = 200, mô tả)

Đếm số instance trong `matrix.npz` (các hàng `split = test`, chỉ mô tả; 10 cấu hình đã khóa từ `train`) mà từng cấu hình `(λ, μ, ν)` đạt `best-of-10` (hòa chọn cấu hình đứng trước trong thứ tự danh mục).

| thứ tự (rank) | col_idx | λ | μ | ν | số instance tốt nhất | tỷ lệ (%) |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3969 | 1.0 | 0.0 | 0.0 | 34 | 17.0% |
| 2 | 6258 | 1.5 | 0.4 | 0.0 | 32 | 16.0% |
| 3 | 5746 | 1.4 | 0.0 | 1.3 | 21 | 10.5% |
| 4 | 4460 | 1.1 | 0.2 | 0.8 | 19 | 9.5% |
| 5 | 8146 | 1.9 | 0.9 | 1.9 | 27 | 13.5% |
| 6 | 3088 | 0.8 | 0.0 | 0.1 | 15 | 7.5% |
| 7 | 8542 | 2.0 | 0.7 | 1.6 | 13 | 6.5% |
| 8 | 1819 | 0.5 | 0.2 | 1.3 | 2 | 1.0% |
| 9 | 4410 | 1.1 | 0.0 | 0.0 | 22 | 11.0% |
| 10 | 5004 | 1.2 | 0.7 | 0.6 | 15 | 7.5% |

Kiểm tra độ nhạy phá hòa: dùng `(quãng đường, thứ tự)` và `(quãng đường, số tuyến, thứ tự)` cho kết quả trùng nhau trên cả `200/200` instance `test`.

## Hình minh họa

- **Độ chính xác cạnh so với chi phí ghép (chẩn đoán trên `val`, n = 100):** [`figures/pa1-precision.png`](figures/pa1-precision.png) ([SVG](figures/pa1-precision.svg)). Minh họa đường nhiễu `freq + noise` theo `σ ∈ {0; 0,1; 0,2; 0,3}` cùng các mốc `best_edges`, `W0`, `w4_best`, `s0_unif`, `neg_dist`, `p_only` và đường tham chiếu `D / D_W0 = 1,0`.
- **Minh họa tuyến trên một instance `test` (`G-test-0094-n49-k13`, `n = 49`, `depot_mode = R`, `customer_mode = RC`):** [`figures/pa1-instance.png`](figures/pa1-instance.png) ([SVG](figures/pa1-instance.svg)). Chọn tất định trong nhóm `test` có `n ≤ 60`, cấu hình tốt nhất của `portfolio k = 10` khác `W0 = (1, 0, 0)`, `D_W4 > D_port10` và `D_W2 > D_port10`, sao cho `(D_W4 − D_port10) / D_W0` gần trung vị nhất trên toàn bộ instance `test` có `D_W4 > D_port10` (trung vị `0.0146` trên `166` instance; instance chọn đạt `0.0147`, hòa chọn chỉ số instance nhỏ hơn). Bốn quãng đường: `W0` (`D = 21316`, `13` tuyến), `W2` (`D = 21244`, `13` tuyến), `W4` (`D = 21341`, `13` tuyến; đánh dấu `16` cạnh dương tính giả nét đứt xám trong top-`36` cặp theo `p` ngoài nghiệm PyVRP tốt nhất), `portfolio k = 10` (`D = 21028`, `13` tuyến; cấu hình thắng rank `2`, `λ = 1.5, μ = 0.4, ν = 0.0`).

## Kiểm chứng và cách tái lập

- **Đối chiếu `W0` với `baseline-nn-cw.csv`:** khớp tuyệt đối `73/73` instance (quãng đường, số tuyến và `gap_pct`).
- **Số lượt giải A/B/P:** `803` lượt (`73 × 11`: 10 cấu hình danh mục + `W2`), toàn bộ `ok` và qua bộ kiểm chứng độc lập của CLI.
- **Tham số `W2`:** `λ = 1.169, μ = 0.165, ν = 1.141`.
- **Dữ liệu chi tiết (365 dòng = 73 instance × 5 phương pháp):** [`pa1-abp-portfolio.csv`](pa1-abp-portfolio.csv).
- **Commit nền:** `88d5d94` (`88d5d940aad62c0b24f586d1843b4ed97dcfa22e`).
- **Ngày chạy:** `2026-12-15` (UTC: `2026-12-15T06:06:05.396085+00:00`).
- **Môi trường & CPU:** bản build Release (`build/Release/bin/Release/routecraft.exe`), ghim CPU mask `0x15` và ưu tiên `BelowNormal` (xác minh tiến trình chính và `803` lượt worker).

Build Release:

```
cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build/Release
```

Chạy đánh giá A/B/P và vẽ hình minh họa:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --jobs 3 --affinity 0x15
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/figures.py --affinity 0x15
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --write-md-only --affinity 0x15
```
