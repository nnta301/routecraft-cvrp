# Đánh giá Clarke–Wright có W4 trên bộ instance sinh PA1 (quy mô thu gọn)

Trên 100 instance tập kiểm định (`val`) và 200 instance tập kiểm tra (`test`) của bộ dữ liệu sinh PA1, so với lời giải tham chiếu PyVRP, `W0` đạt gap trung bình/trung vị 5,382% / 4,961% trên `val` và 5,235% / 4,744% trên `test`; `W2` đạt 5,064% / 4,953% (`val`, `D/D_W0` TB = 0,9973, W/T/L so với `W0`: 44/13/43) và 5,105% / 4,630% (`test`, `D/D_W0` TB = 0,9989, W/T/L so với `W0`: 84/43/73); `W4` đạt 5,034% / 4,762% (`val`, `D/D_W0` TB = 0,9971, W/T/L so với `W0`: 52/3/45) và 5,279% / 4,798% (`test`, `D/D_W0` TB = 1,0006, W/T/L so với `W0`: 91/6/103); trong khi oracle theo từng instance `W1-grid` đạt 2,593% / 2,553% (`val`, `D/D_W0` TB = 0,9741) và 2,847% / 2,580% (`test`, `D/D_W0` TB = 0,9778). So sánh trực tiếp `W4` với `W2`, trung vị Δ là 0,000% trên `val` (W/T/L: 48/6/46, Wilcoxon p = 0,2589, Holm p = 0,7759) và +0,104% trên `test` (W/T/L: 88/5/107, Wilcoxon p = 0,9467, Holm p = 1,0000). **Kết luận Cổng 1 (Gate 1) trên `val`**: mức cải thiện trung vị của `W4` so với `W2` là 0,000% (ngưỡng yêu cầu 0,3%) — **KHÔNG ĐẠT (FAIL)**.

> **Lưu ý quan trọng:**
> - Đây là **kết quả sơ bộ ở quy mô thu gọn** (500/100/200 instance sinh cho `train`/`val`/`test`, thay vì quy mô đầy đủ ~2.000/300/500).
> - **Giá trị tham chiếu** là lời giải tốt nhất trong 3 seed chạy PyVRP với giới hạn thời gian ngắn (`2 + 0,05·n` giây mỗi seed); đây **không phải nghiệm tối ưu đã chứng minh** và **không phải BKS** chuẩn của benchmark công khai.
> - **`W1-grid`** chọn bộ tham số tốt nhất riêng cho từng instance trong lưới 8.820 cấu hình `(λ, μ, ν)`; đây là **oracle theo instance** (cận trên tham chiếu), không phải heuristic chạy một lượt.
> - **Thời gian (`construct_ms`)** chỉ mang tính tham khảo (máy có thể chạy song song tác vụ khác trong lúc thực nghiệm), không phải benchmark đo tốc độ.

## Tập `val` (n = 100)

Độ phủ tham chiếu PyVRP: đầy đủ 100/100 instance (`ok`).

### Bảng tổng hợp theo phương pháp (`val`)

| phương pháp | instances | ok | ref | gap TB (%) | gap trung vị (%) | D/D_W0 TB | số tuyến − PyVRP TB | construct_ms trung vị |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W0 | 100 | 100 | 100 | 5.382 | 4.961 | 1.0000 | +0.210 | 0.169 |
| W1-grid (oracle theo instance) | 100 | 100 | 100 | 2.593 | 2.553 | 0.9741 | +0.130 | 708.826 |
| W2 | 100 | 100 | 100 | 5.064 | 4.953 | 0.9973 | +0.270 | 0.152 |
| W4 | 100 | 100 | 100 | 5.034 | 4.762 | 0.9971 | +0.330 | 0.145 |

### So sánh theo cặp (`val`)

| cặp (A vs B) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | W / T / L | Wilcoxon p (1 phía) | Holm p |
|---|---:|---:|---:|---:|:---:|---:|---:|
| W2 vs W0 | 100 | +0.000 | -0.273 | [-0.058, +0.015] | 44 / 13 / 43 | 0.2586 | 0.7759 |
| W4 vs W2 | 100 | +0.000 | -0.006 | [-0.285, +0.088] | 48 / 6 / 46 | 0.2589 | 0.7759 |
| W4 vs W0 | 100 | -0.056 | -0.287 | [-0.427, +0.087] | 52 / 3 / 45 | 0.1304 | 0.5216 |
| W4 vs W1-grid | 100 | +1.780 | +2.378 | [+1.401, +2.199] | 3 / 1 / 96 | 1.0000 | 1.0000 |

**Cổng 1 (Gate 1 — `val`):** mức cải thiện trung vị của `W4` so với `W2` = `0.000%` (ngưỡng `0.3%`) — **KHÔNG ĐẠT (FAIL)**.

## Tập `test` (n = 200)

Độ phủ tham chiếu PyVRP: đầy đủ 200/200 instance (`ok`). Tập `test` chỉ được đánh giá đúng một lần với mô hình `W4` đã đóng băng từ `val`.

### Bảng tổng hợp theo phương pháp (`test`)

| phương pháp | instances | ok | ref | gap TB (%) | gap trung vị (%) | D/D_W0 TB | số tuyến − PyVRP TB | construct_ms trung vị |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| W0 | 200 | 200 | 200 | 5.235 | 4.744 | 1.0000 | +0.280 | 0.161 |
| W1-grid (oracle theo instance) | 200 | 200 | 200 | 2.847 | 2.580 | 0.9778 | +0.150 | 645.589 |
| W2 | 200 | 200 | 200 | 5.105 | 4.630 | 0.9989 | +0.305 | 0.149 |
| W4 | 200 | 200 | 200 | 5.279 | 4.798 | 1.0006 | +0.375 | 0.140 |

### So sánh theo cặp (`test`)

| cặp (A vs B) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | W / T / L | Wilcoxon p (1 phía) | Holm p |
|---|---:|---:|---:|---:|:---:|---:|---:|
| W2 vs W0 | 200 | +0.000 | -0.107 | [+0.000, +0.000] | 84 / 43 / 73 | 0.0486 | 0.1943 |
| W4 vs W2 | 200 | +0.104 | +0.183 | [-0.038, +0.232] | 88 / 5 / 107 | 0.9467 | 1.0000 |
| W4 vs W0 | 200 | +0.035 | +0.065 | [-0.146, +0.150] | 91 / 6 / 103 | 0.5043 | 1.0000 |
| W4 vs W1-grid | 200 | +1.712 | +2.366 | [+1.430, +1.923] | 15 / 3 / 182 | 1.0000 | 1.0000 |

Chú thích công thức:
- `gap (%) = (D − ref) / ref × 100%`, trong đó `ref` là `best_cost` tốt nhất qua 3 seed của PyVRP.
- `Δ (%) = (D_A − D_B) / D_B × 100%` (âm nghĩa là A ngắn hơn B).
- `W / T / L` đếm số instance A thắng (`D_A < D_B`), hòa (`D_A = D_B`), thua (`D_A > D_B`).
- Khoảng tin cậy 95% bootstrap cho trung vị Δ dùng 2.000 lần lấy mẫu lại (`seed = 0`).
- Kiểm định Wilcoxon signed-rank một phía kiểm tra giả thuyết A ngắn hơn B (`Δ < 0`), bỏ các cặp hiệu bằng 0, và hiệu chỉnh Holm–Bonferroni trong phạm vi từng tập (`val` riêng, `test` riêng).

## Cấu hình và cách tái lập

- **Commit nền (`main`)**: `563557a` (`563557a14e5827510ce33ef83ce2a09368ed4aaf`)
- **Ngày chạy**: `2026-12-15` (UTC: `2026-12-15T04:51:39+00:00`)
- **Quy ước khoảng cách**: `EUC_2D`, làm tròn đến số nguyên gần nhất theo từng cạnh trước khi cộng tổng
- **Số xe**: không giới hạn số xe (mô hình CVRP cơ sở)
- **Tham chiếu**: PyVRP tốt nhất trong 3 seed, giới hạn `2 + 0,05·n` giây mỗi seed (800/800 dòng `ok` trong `runtime-output/pa1/labels/summary.csv`: 500 `train`, 100 `val`, 200 `test`), không phải nghiệm tối ưu đã chứng minh hay BKS
- **Các phương pháp**:
  - `W0`: Clarke–Wright song song chuẩn (`--method cw`)
  - `W1-grid`: Clarke–Wright duyệt lưới mặc định 8.820 bộ `(λ, μ, ν)` trên mỗi instance (`--method cw-grid`, oracle theo instance)
  - `W2`: Clarke–Wright với bộ tham số toàn cục cố định `(λ, μ, ν) = (1.169, 0.165, 1.141)` (`--method cw --lambda 1.169 --mu 0.165 --nu 1.141`)
  - `W4`: Clarke–Wright theo thứ tự điểm cạnh (`--method cw-scores --scores <file>`), mô hình đóng băng `clf_d3_i200_additive_0.1` (`HistGradientBoostingClassifier`, `max_depth=3`, `max_iter=200`, `learning_rate=0.1`, `random_state=0`, công thức điểm `s0/dbar + 0.1·p`)
- **Môi trường**: Windows 11 (`10.0.26200`), MinGW-w64 `g++ 14.2.0` (bản build Release), Python `3.14.4`, 3 tiến trình song song (`--jobs 3`), ghim CPU mask `0x15` ở mức ưu tiên `BelowNormal` (đã xác minh cả tiến trình chính và 1.200/1.200 lượt worker)

Build Release:

```
cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build/Release
```

Lệnh đánh giá đã chạy:

```
python experiments/pa1/evaluate.py --instances runtime-output/pa1/instances --reference runtime-output/pa1/labels/summary.csv --w4-scores runtime-output/pa1/w4/scores --out runtime-output/pa1/eval-final --splits val test --jobs 3 --affinity 0x15
```

Dữ liệu chạy thô đầy đủ (1.200 dòng `ok` = 300 instance × 4 phương pháp, 0 lỗi): [`pa1-scaled.csv`](pa1-scaled.csv).
