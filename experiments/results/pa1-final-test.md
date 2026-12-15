# Đánh giá chốt tập kiểm tra (`test`, n = 200) cho toàn bộ cấu hình PA1

Trên 200 instance của tập kiểm tra (`test`) được đánh giá đúng một lần bằng mọi cấu hình đã đóng băng trên `train`/`val`, hai đường cơ sở đơn lượt `W0` và `W2` đạt gap trung bình so với tham chiếu PyVRP lần lượt là `5.235%` (`D/D_W0 = 1.0000`) và `5.105%` (`D/D_W0 = 0.9989`), trong khi cận trên oracle theo từng instance `W1-grid` đạt `2.847%` (`D/D_W0 = 0.9778`). Với nhóm học điểm cạnh đơn lượt, `W4` đạt gap TB `5.279%` (`D/D_W0 = 1.0006`, khép `-8.1%` khoảng cách `W2 → oracle`), còn `W2 + 0.1·p` đạt gap TB `5.286%` (`D/D_W0 = 1.0008`, trung vị Δ vs `W2` `+0.125%`, W/T/L `84/5/111`, Holm `p = 1.0000`, khép `-8.6%`, thời gian TV `8.930 ms`). Với danh mục tĩnh tham lam, `portfolio k = 3` (3 lượt CW, `0.468 ms`) đạt gap TB `4.085%` (`D/D_W0 = 0.9893`, trung vị Δ vs `W2` `-0.373%`, W/T/L `130/29/41`, Holm `p = 3.76e-14`, khép `+45.4%` khoảng cách `W2 → oracle`); `portfolio k = 10` (10 lượt CW, `1.562 ms`) đạt gap TB `3.485%` (`D/D_W0 = 0.9837`, trung vị Δ vs `W2` `-0.807%`, W/T/L `160/22/18`, Holm `p = 2.29e-26`, khép `+71.8%`). Bộ chọn theo instance `kNN` (`K = 64`) đạt `selector top-1`: gap TB `5.129%` (`D/D_W0 = 0.9992`, trung vị Δ vs `W2` `+0.006%`, W/T/L `72/27/101`, Holm `p = 1.0000`, khép `-1.4%`, `1.182 ms`) và `selector top-3`: gap TB `4.474%` (`D/D_W0 = 0.9930`, trung vị Δ vs `W2` `-0.132%`, W/T/L `118/37/45`, Holm `p = 2.15e-07`, khép `+27.9%`, `1.473 ms`) — kém hơn nhẹ so với `portfolio k = 3` tĩnh ở cùng ngân sách 3 lượt CW và tốn thêm phụ phí Python.

> **Lưu ý quan trọng:**
> - Đây là **kết quả sơ bộ ở quy mô thu gọn** (`500`/`100`/`200` instance sinh kiểu X cho `train`/`val`/`test`, kích thước `n ∈ [20, 99]`).
> - **Giá trị tham chiếu** là lời giải tốt nhất qua 3 seed ngắn của PyVRP (`2 + 0,05·n` giây mỗi seed); đây **không phải nghiệm tối ưu đã chứng minh** và **không phải BKS** của benchmark công khai.
> - **`W1-grid` (oracle)** chọn cấu hình tốt nhất theo từng instance trên lưới 8.820 bộ `(λ, μ, ν)`; đây là cận trên tham chiếu, **không phải heuristic**.
> - Mọi tham số, mô hình, danh mục và bộ chọn đều được **đóng băng hoàn toàn trên `train`/`val`**; tập `test` (`n = 200`) chỉ được đánh giá đúng một lần, không tinh chỉnh hay chọn lại.
> - Số liệu chất lượng `test` của `W0`, `W2`, `W4`, `W1-grid` được **tái sử dụng nguyên trạng** từ đợt đánh giá [`pa1-scaled.md`](pa1-scaled.md) (`runtime-output/pa1/eval-final/runs.csv`).
> - Thời gian được đo riêng trên bản build **Release**, chạy tuần tự (`--jobs 1`, máy rảnh làn còn lại), ghim CPU mask `0x15` và mức ưu tiên `BelowNormal`; **không tính thời gian khởi động tiến trình** (và thời gian nạp mô hình một lần ở đầu tiến trình Python).

## Bảng tổng hợp chính trên tập `test` (n = 200)

| phương pháp | gap TB (%) | gap trung vị (%) | D/D_W0 TB | số tuyến TB | số tuyến − PyVRP TB | khép khoảng cách W2→oracle (%) | thời gian phương pháp TV (ms) |
|---|---:|---:|---:|---:|---:|---:|---:|
| W0 | 5.235 | 4.744 | 1.0000 | 8.720 | +0.280 | -5.1% | 0.163 |
| W2 | 5.105 | 4.630 | 0.9989 | 8.745 | +0.305 | +0.0% | 0.152 |
| W4 | 5.279 | 4.798 | 1.0006 | 8.815 | +0.375 | -8.1% | 8.556 |
| W2 + 0.1·p | 5.286 | 4.658 | 1.0008 | 8.820 | +0.380 | -8.6% | 8.930 |
| portfolio k = 3 | 4.085 | 3.778 | 0.9893 | 8.710 | +0.270 | +45.4% | 0.468 |
| portfolio k = 10 | 3.485 | 3.172 | 0.9837 | 8.650 | +0.210 | +71.8% | 1.562 |
| selector top-1 | 5.129 | 4.756 | 0.9992 | 8.755 | +0.315 | -1.4% | 1.182 |
| selector top-3 | 4.474 | 4.077 | 0.9930 | 8.735 | +0.295 | +27.9% | 1.473 |
| W1-grid (oracle) | 2.847 | 2.580 | 0.9778 | 8.590 | +0.150 | +100.0% | 670.996 |

## So sánh theo cặp với `W2` (`test`, n = 200)

| cặp (A vs W2) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | W / T / L | Wilcoxon p (1 phía) | Holm p |
|---|---:|---:|---:|:---:|:---:|---:|---:|
| W0 vs W2 | 200 | +0.000 | +0.151 | [+0.000, +0.000] | 73 / 43 / 84 | 0.9550 | 1.0000 |
| W4 vs W2 | 200 | +0.104 | +0.183 | [-0.038, +0.232] | 88 / 5 / 107 | 0.9467 | 1.0000 |
| W2 + 0.1·p vs W2 | 200 | +0.125 | +0.188 | [+0.000, +0.256] | 84 / 5 / 111 | 0.9675 | 1.0000 |
| portfolio k = 3 vs W2 | 200 | -0.373 | -0.934 | [-0.558, -0.139] | 130 / 29 / 41 | 6.27e-15 | 3.76e-14 |
| portfolio k = 10 vs W2 | 200 | -0.807 | -1.494 | [-1.034, -0.682] | 160 / 22 / 18 | 3.27e-27 | 2.29e-26 |
| selector top-1 vs W2 | 200 | +0.006 | +0.054 | [+0.000, +0.059] | 72 / 27 / 101 | 0.9314 | 1.0000 |
| selector top-3 vs W2 | 200 | -0.132 | -0.567 | [-0.269, -0.028] | 118 / 37 / 45 | 4.31e-08 | 2.15e-07 |
| W1-grid (oracle) vs W2 | 200 | -1.346 | -2.092 | [-1.604, -1.070] | 184 / 16 / 0 | 3.02e-32 | 2.41e-31 |

## So sánh theo cặp với `W0` (`test`, n = 200)

| cặp (A vs W0) | n | trung vị Δ (%) | trung bình Δ (%) | CI 95% bootstrap của trung vị (%) | W / T / L | Wilcoxon p (1 phía) | Holm p |
|---|---:|---:|---:|:---:|:---:|---:|---:|
| W2 vs W0 | 200 | +0.000 | -0.107 | [+0.000, +0.000] | 84 / 43 / 73 | 0.0486 | 0.1943 |
| W4 vs W0 | 200 | +0.035 | +0.065 | [-0.146, +0.150] | 91 / 6 / 103 | 0.5043 | 1.0000 |
| W2 + 0.1·p vs W0 | 200 | +0.006 | +0.075 | [-0.160, +0.247] | 98 / 2 / 100 | 0.5544 | 1.0000 |
| portfolio k = 3 vs W0 | 200 | -0.251 | -1.068 | [-0.509, -0.021] | 114 / 86 / 0 | 9.59e-21 | 5.76e-20 |
| portfolio k = 10 vs W0 | 200 | -1.052 | -1.627 | [-1.346, -0.718] | 166 / 34 / 0 | 2.71e-29 | 1.90e-28 |
| selector top-1 vs W0 | 200 | +0.000 | -0.077 | [+0.000, +0.031] | 82 / 29 / 89 | 0.3533 | 1.0000 |
| selector top-3 vs W0 | 200 | -0.203 | -0.699 | [-0.436, -0.021] | 114 / 37 / 49 | 4.93e-09 | 2.46e-08 |
| W1-grid (oracle) vs W0 | 200 | -1.719 | -2.224 | [-2.096, -1.363] | 185 / 15 / 0 | 2.07e-32 | 1.66e-31 |

Chú thích thống kê:
- `gap (%) = (D − ref) / ref × 100%`, với `ref` là `best_cost` PyVRP (3 seed ngắn).
- `Δ (%) = (D_A − D_B) / D_B × 100%` (giá trị **âm** nghĩa là phương pháp A ngắn hơn B).
- `W / T / L` đếm số instance có `D_A < D_B` / `D_A = D_B` / `D_A > D_B`.
- CI 95% bootstrap cho trung vị `Δ` dùng `2.000` lần lấy mẫu lại (`seed = 0`).
- Kiểm định Wilcoxon signed-rank một phía (`H1: Δ < 0`, bỏ hiệu bằng 0); hiệu chỉnh Holm–Bonferroni được tính gộp trên toàn bộ 8 so sánh `vs W2`, và tách riêng trên toàn bộ 8 so sánh `vs W0`.
- Phần khoảng cách `W2 → oracle` khép được = `(mean(D/D_W0)_W2 − mean(D/D_W0)_method) / (mean(D/D_W0)_W2 − mean(D/D_W0)_oracle) × 100%`.

## Phân tách `D/D_W0` trung bình theo nhóm instance (`test`)

### Theo tam phân vị kích thước `n`

Các khoảng kích thước trên tập `test` (`n ∈ [20, 99]`): `20–46`, `47–72`, `73–99`.

| nhóm | n | W0 | W2 | W4 | W2 + 0.1·p | portfolio k = 3 | portfolio k = 10 | selector top-3 | W1-grid (oracle) |
|---|---:| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 20-46 | 68 | 1.0000 | 0.9992 | 1.0008 | 1.0004 | 0.9874 | 0.9811 | 0.9924 | 0.9759 |
| 47-72 | 64 | 1.0000 | 1.0007 | 1.0001 | 1.0031 | 0.9906 | 0.9834 | 0.9947 | 0.9783 |
| 73-99 | 68 | 1.0000 | 0.9970 | 1.0010 | 0.9989 | 0.9901 | 0.9866 | 0.9921 | 0.9791 |

### Theo vị trí kho (`depot_mode`)

C = tâm (central), E = lệch góc (eccentric), R = ngẫu nhiên (random).

| nhóm | n | W0 | W2 | W4 | W2 + 0.1·p | portfolio k = 3 | portfolio k = 10 | selector top-3 | W1-grid (oracle) |
|---|---:| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 66 | 1.0000 | 0.9964 | 0.9985 | 0.9969 | 0.9886 | 0.9833 | 0.9908 | 0.9767 |
| E | 65 | 1.0000 | 1.0060 | 1.0049 | 1.0087 | 0.9908 | 0.9849 | 0.9962 | 0.9788 |
| R | 69 | 1.0000 | 0.9946 | 0.9987 | 0.9969 | 0.9886 | 0.9831 | 0.9921 | 0.9778 |

### Theo phân bố khách hàng (`customer_mode`)

C = gom cụm (clustered), R = ngẫu nhiên (random), RC = hỗn hợp.

| nhóm | n | W0 | W2 | W4 | W2 + 0.1·p | portfolio k = 3 | portfolio k = 10 | selector top-3 | W1-grid (oracle) |
|---|---:| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| C | 67 | 1.0000 | 1.0030 | 1.0093 | 1.0111 | 0.9942 | 0.9860 | 0.9957 | 0.9803 |
| R | 71 | 1.0000 | 0.9938 | 0.9948 | 0.9923 | 0.9860 | 0.9816 | 0.9898 | 0.9748 |
| RC | 62 | 1.0000 | 1.0003 | 0.9980 | 0.9992 | 0.9878 | 0.9837 | 0.9938 | 0.9783 |

## Thời gian thực thi trên bản build Release (`--jobs 1`, `test`, n = 200)

Thời gian mỗi lượt CW lấy trực tiếp từ trường `timings_ms.construct` trong JSON của `routecraft` (không gồm thời gian khởi động tiến trình và đọc/ghi CLI). Phụ phí Python đo bằng `time.perf_counter()` từng instance trên tiến trình đơn luồng (`OMP_NUM_THREADS=1`, `kNN n_jobs=1`), không gồm thời gian khởi động Python và nạp mô hình một lần.

| phương pháp | số lượt CW/instance | tổng CW `construct` TV (ms) | phụ phí Python TV (ms) | thời gian phương pháp TV (ms) | p95 phương pháp (ms) |
|---|---:|---:|---:|---:|---:|
| W0 | 1 | 0.163 | 0.000 | 0.163 | 0.435 |
| W2 | 1 | 0.152 | 0.000 | 0.152 | 0.389 |
| W4 | 1 | 0.155 | 8.376 | 8.556 | 19.499 |
| W2 + 0.1·p | 1 | 0.152 | 8.762 | 8.930 | 19.493 |
| portfolio k = 3 | 3 | 0.468 | 0.000 | 0.468 | 1.230 |
| portfolio k = 10 | 10 | 1.562 | 0.000 | 1.562 | 4.072 |
| selector top-1 | 1 | 0.158 | 1.004 | 1.182 | 1.630 |
| selector top-3 | 3 | 0.474 | 1.004 | 1.473 | 2.472 |
| W1-grid (oracle) | 8820 | 670.996 | 0.000 | 670.996 | 2032.368 |

Phân rã phụ phí Python trung vị theo từng thành phần (`test`, n = 200):
- **`W4`**: tổng `8.376 ms` (trích xuất 14 đặc trưng cạnh `1.097 ms` + suy luận & tính điểm `5.037 ms` + ghi tệp CSV điểm `2.330 ms`).
- **`W2 + 0.1·p`**: tổng `8.762 ms` (đặc trưng & savings W2 `1.413 ms` + suy luận `p` & kết hợp `4.965 ms` + ghi tệp CSV điểm `2.339 ms`).
- **`selector` (`kNN`, `K = 64`)**: tổng `1.004 ms` (11 đặc trưng mức instance `0.467 ms` + chuẩn hóa & suy luận `kNN` `0.513 ms`).

## Kiểm chứng đối chiếu và cách tái lập

- **Đối chiếu danh mục với `matrix.npz` (test):** kiểm tra `2000` cặp `(instance, cấu hình)` — `3` sai lệch quãng đường (`1` sai lệch số tuyến; mức best-of-3: `0`/200 sai lệch, best-of-10: `1`/200 sai lệch). Cả `3/3` trường hợp (`G-test-0060-n74-k11` `col 6258` (CLI `17495` vs ma trận `17799`); `G-test-0029-n58-k8` `col 8146` (CLI `9550` vs ma trận `9564`); `G-test-0021-n29-k5` `col 8542` (CLI `6640` vs ma trận `6622`)) đều có nguyên nhân đã xác minh là sai khác 1-ULP biểu diễn IEEE-754 giữa tham số thập phân 1 chữ số trong `locked.json` (`1.5`, `1.9`, `0.7`) và phép cộng bước lưới `0.1 + k·0.1` trong `cw-grid`/`matrix.npz` (`1.5000000000000002`, `1.9000000000000001`, `0.7000000000000001`), làm đổi thứ tự phá hòa một cặp savings bằng nhau; khi truyền đúng tọa độ `matrix.npz['params']` cho `--method cw`, mọi trường hợp khớp tuyệt đối `0/2000` sai lệch.
- **Đối chiếu bộ chọn với `matrix.npz` (test):** kiểm tra `600` lượt chạy top-3 cấu hình được chọn — `0` sai lệch quãng đường, `0` sai lệch số tuyến.
- **Đối chiếu `eval-final/runs.csv` với `matrix.npz` (test):** `W0` có `0`/200 sai lệch; `W1-grid` có `0`/200 sai lệch; đối chiếu quãng đường giữa lượt đo thời gian và lượt chất lượng: `0` sai lệch.
- **Commit nền:** `ebb5baa` (`ebb5baa6a9017ae98df51863543eca3c8893185c`)
- **Ngày chạy:** `2026-12-15` (UTC: `2026-12-15T05:30:35.763456+00:00`)
- **Môi trường & chính sách CPU:** bản build Release (`build/Release/bin/Release/routecraft.exe`), Python `.venv`, ghim CPU mask `0x15` và mức ưu tiên `BelowNormal` (đã xác minh tiến trình chính và `2200` lượt worker chất lượng ở `--jobs 3`, `3600` lượt worker thời gian ở `--jobs 1`).
- **Dữ liệu từng instance × phương pháp (1.800 dòng):** [`pa1-final-test.csv`](pa1-final-test.csv).

Build Release:

```
cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build/Release
```

Lệnh chạy đánh giá chất lượng (`--jobs 3`), đo thời gian (`--jobs 1`) và tổng hợp:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/final_test.py --phase quality --jobs 3 --affinity 0x15
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/final_test.py --phase timing --jobs 1 --affinity 0x15
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/final_test.py --phase summarize --affinity 0x15
```
