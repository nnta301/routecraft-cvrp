# Kiểm tra độ bền vững bổ sung cho danh mục tham số Clarke–Wright (PA1)

> **Lưu ý:** **kiểm tra bổ sung, số trên test chỉ mô tả, cấu hình không đổi**. Mọi thứ tự danh mục, mô hình và siêu tham số đều giữ nguyên trạng đã đóng băng trên `train`/`val`; các kiểm tra dưới đây tính trực tiếp từ ma trận chi phí `matrix.npz` và bảng kết quả chốt [`pa1-final-test.csv`](pa1-final-test.csv), không tinh chỉnh lại hay chọn lại bất kỳ cấu hình nào.

## Tóm tắt kết quả

(i) **Danh mục tham lam so với danh mục ngẫu nhiên cùng kích thước:** có — với mọi `k ≥ 2`, danh mục tham lam đóng băng đều tốt hơn rõ rệt trung bình 200 danh mục ngẫu nhiên chứa `W0` trên cả `val` và `test`; trên `test` nó nằm **dưới hẳn phân vị 5%** ở mọi `k ≥ 2` (trên `val` nằm dưới phân vị 5% từ `k ≥ 5` và sát phân vị 5% ở `k = 2, 3`) (trên `test`: tại `k = 3`, tham lam `0.9893` vs ngẫu nhiên TB `0.9949` [5–95%: `0.9909`, `0.9990`]; tại `k = 10`, `0.9837` vs `0.9887` [`0.9860`, `0.9927`]; tại `k = 128`, `0.9790` vs `0.9805` [`0.9800`, `0.9811`]). (ii) **So sánh ngang ngân sách thời gian với `W4` (tiêu chí 2 của giao thức, mô tả trên `test`):** với thời gian đơn lượt CW trung vị `0.1525 ms` (`W2`) so với `W4` trung vị `8.556 ms`, mốc ngang ngân sách là **`k = 56`** (`56 × 0.1525 = 8.540 ms`); ở `k = 56`, danh mục tham lam đạt `mean R = 0.9799`, trung vị `Δ` so với `W4` là `-1.477%` (CI 95% `[-1.673%, -1.228%]`, W/T/L `177/3/20`), còn 200 danh mục ngẫu nhiên ở cùng `k = 56` đạt `mean R = 0.9823` (5–95% `[0.9814, 0.9834]`), trung vị `Δ` vs `W4` trung bình `-1.253%` (W/T/L TB `168.3/3.9/27.8`) — cả hai đều vượt xa `W4` ở cùng ngân sách thời gian. (iii) **Khoảng tin cậy bootstrap 95% trên `test` và kiểm định dấu `W4 vs W2`:** `W4` có `mean D/D_W0 = 1.0006` (CI 95% `[0.9973, 1.0041]`), trung vị `Δ vs W2 = +0.104%` (CI 95% `[-0.038%, +0.232%]`), kiểm định dấu hai phía chính xác trên `195` cặp không hòa (`88` thắng / `107` thua, `5` hòa) cho `p = 0.1973`; mức cải thiện `−0.5%` **nằm ngoài khoảng tin cậy 95%** của trung vị `Δ(W4 vs W2)` (cận dưới CI là `-0.038% > −0.500%`), loại trừ giả thuyết `W4` rút ngắn trung vị `≥ 0.5%` so với `W2`. (iv) **Bề mặt đáp ứng quanh oracle (`±0.1` trên từng trục, tối đa 26 láng giềng):** trên `test`, `mean R` nhảy từ `0.9778` (oracle) lên `0.9955` (suy giảm trung bình `+0.0177`, tương đồng sát với `val`: `0.9741` → `0.9938`); ngay cả một bộ chọn hoàn hảo chỉ sai lệch trong bán kính `±0.1` quanh oracle cũng chỉ thu hồi được **`14.8%`** khoảng cách `W2 → oracle` trên `val` và **`16.3%`** trên `test`.

## 1. Đối chứng danh mục ngẫu nhiên và đường cong `k`–chất lượng–thời gian

Mỗi mốc `k` lấy `200` tập con ngẫu nhiên kích thước `k` luôn chứa `W0 = (1, 0, 0)`, `k − 1` cấu hình còn lại rút đều không hoàn lại từ 8.819 cấu hình lưới còn lại (`seed = 0`). Thời gian ước tính theo `k` tính bằng `k × 0.1525 ms` (trung vị đơn lượt `W2` trên bản build Release trong `pa1-final-test.csv`).

| k | thời gian TV ước tính (ms) | tham lam `val` mean R | ngẫu nhiên `val` TB [5–95%] | tham lam `test` mean R | ngẫu nhiên `test` TB [5–95%] |
|---:|---:|---:|:---:|---:|:---:|
| 1 | 0.152 | 1.0000 | 1.0000 [1.0000, 1.0000] | 1.0000 | 1.0000 [1.0000, 1.0000] |
| 2 | 0.305 | 0.9913 | 0.9961 [0.9907, 1.0000] | 0.9919 | 0.9970 [0.9931, 1.0000] |
| 3 | 0.458 | 0.9888 | 0.9935 [0.9887, 0.9990] | 0.9893 | 0.9949 [0.9909, 0.9990] |
| 5 | 0.762 | 0.9848 | 0.9907 [0.9868, 0.9960] | 0.9863 | 0.9923 [0.9888, 0.9963] |
| 10 | 1.525 | 0.9818 | 0.9868 [0.9836, 0.9911] | 0.9837 | 0.9887 [0.9860, 0.9927] |
| 20 | 3.050 | 0.9783 | 0.9834 [0.9812, 0.9858] | 0.9819 | 0.9856 [0.9839, 0.9876] |
| 50 | 7.625 | 0.9761 | 0.9799 [0.9786, 0.9815] | 0.9801 | 0.9825 [0.9816, 0.9837] |
| 128 | 19.520 | 0.9754 | 0.9774 [0.9765, 0.9783] | 0.9790 | 0.9805 [0.9800, 0.9811] |

### So sánh ngang ngân sách thời gian với `W4` (`test`, n = 200, mô tả)

Chọn `k = round(8.5563 / 0.1525) = 56` (ước tính `8.540 ms` ≈ `W4` `8.556 ms`; nếu chia theo thời gian trung bình mỗi lượt trong `portfolio k = 10` là `0.1563 ms` thì `k = 55`, kết quả gần như trùng khớp).

| phương pháp (ngang ngân sách `W4`) | k | thời gian TV ước tính (ms) | mean R (`test`) | trung vị Δ vs `W4` (%) | dải / CI 95% của trung vị Δ (%) | W / T / L vs `W4` |
|---|---:|---:|---:|---:|:---:|:---:|
| Danh mục tham lam (`k = 56`) | 56 | 8.540 | 0.9799 | -1.477 | CI 95%: [-1.673, -1.228] | 177 / 3 / 20 |
| Danh mục ngẫu nhiên chứa `W0` (200 tập, `k = 56`) | 56 | 8.540 | 0.9823 [0.9814, 0.9834] | -1.253 | 5–95% tập: [-1.388, -1.113] | 168.3 / 3.9 / 27.8 |

Hình đường cong `k`–chất lượng–thời gian: [`figures/pa1-portfolio-curve.png`](figures/pa1-portfolio-curve.png) · [`figures/pa1-portfolio-curve.svg`](figures/pa1-portfolio-curve.svg).

![Đường cong danh mục theo k trên tập test](figures/pa1-portfolio-curve.png)

## 2. Khoảng tin cậy bootstrap 95% trên `test` và kiểm định dấu `W4 vs W2`

Toàn bộ 9 phương pháp trong `pa1-final-test.csv` (`n = 200`), dùng `2000` lần lấy mẫu lại bootstrap (`seed = 0`). Cột kiểm định dấu là kiểm định nhị thức hai phía chính xác (`p_0 = 0.5`) trên các instance không hòa (`W + L`).

| phương pháp | mean D/D_W0 | CI 95% mean D/D_W0 | trung vị Δ vs `W2` (%) | CI 95% trung vị Δ vs `W2` (%) | W / T / L vs `W2` | sign test p (2 phía) |
|---|---:|:---:|---:|:---:|:---:|---:|
| W0 | 1.0000 | [1.0000, 1.0000] | +0.000 | [+0.000, +0.000] | 73 / 43 / 84 | 0.4249 |
| W2 | 0.9989 | [0.9962, 1.0022] | +0.000 | [+0.000, +0.000] | 0 / 200 / 0 | 1.0000 |
| W4 | 1.0006 | [0.9973, 1.0041] | +0.104 | [-0.038, +0.232] | 88 / 5 / 107 | 0.1973 |
| W2 + 0.1·p | 1.0008 | [0.9971, 1.0046] | +0.125 | [+0.000, +0.256] | 84 / 5 / 111 | 0.0623 |
| portfolio k = 3 | 0.9893 | [0.9871, 0.9915] | -0.373 | [-0.558, -0.139] | 130 / 29 / 41 | 5.54e-12 |
| portfolio k = 10 | 0.9837 | [0.9813, 0.9863] | -0.807 | [-1.034, -0.682] | 160 / 22 / 18 | 1.21e-29 |
| selector top-1 | 0.9992 | [0.9964, 1.0019] | +0.006 | [+0.000, +0.059] | 72 / 27 / 101 | 0.0330 |
| selector top-3 | 0.9930 | [0.9905, 0.9955] | -0.132 | [-0.269, -0.028] | 118 / 37 / 45 | 9.74e-09 |
| W1-grid (oracle) | 0.9778 | [0.9751, 0.9806] | -1.346 | [-1.604, -1.070] | 184 / 16 / 0 | 8.16e-56 |

- **Kiểm tra ngưỡng `−0.5%` cho `W4 vs W2`:** trung vị `Δ = +0.104%`, CI 95% bootstrap = `[-0.038%, +0.232%]`. Giá trị `−0.5%` **nằm ngoài khoảng tin cậy 95%** (thấp hơn cận dưới `-0.038%` một khoảng `0.462` điểm phần trăm). Kiểm định dấu hai phía chính xác trên `W/L = 88/107` (`n_không_hòa = 195`, `5` hòa) cho `p = 0.1973`.

## 3. Phân tích bề mặt đáp ứng quanh cấu hình oracle (`±0.1` trên lưới)

Với mỗi instance, tính trung bình `R = D / D_W0` trên các điểm lưới láng giềng cách cấu hình oracle đúng `±0.1` theo mỗi trục `(λ, μ, ν)` (tối đa 26 láng giềng), rồi so với `oracle mean R` và tính tỷ lệ khoảng cách `W2 → oracle` thu hồi được `(mean R_W2 − neighbor_mean_R) / (mean R_W2 − oracle_mean_R) × 100%`.

| tập | n | W2 mean R | oracle mean R | láng giềng ±0.1 mean R | suy giảm TB (+R) | suy giảm TV (+R) | số láng giềng TB (min–max) | phần khoảng cách W2→oracle thu hồi (%) |
|---|---:|---:|---:|---:|---:|---:|:---:|---:|
| val | 100 | 0.9973 | 0.9741 | 0.9938 | +0.0198 | +0.0157 | 16.6 (11–26) | 14.8% |
| test | 200 | 0.9989 | 0.9778 | 0.9955 | +0.0177 | +0.0136 | 17.1 (7–26) | 16.3% |

Hai lát cắt `(λ, μ)` tại `ν_oracle` minh họa trên hai instance `test` có kích thước trung vị trong nhóm chế độ kho/khách (`G-test-0178-n62-k14` — `E/C`, `n = 62`, oracle `(2.0, 1.0, 0.0)`; `G-test-0124-n73-k13` — `R/R`, `n = 73`, oracle `(0.6, 0.7, 0.0)`), dùng chung thang màu cắt ngưỡng trên `1.15` để thấy rõ cấu trúc thung lũng cục bộ gần `R = 1.0`: [`figures/pa1-response-surface.png`](figures/pa1-response-surface.png) · [`figures/pa1-response-surface.svg`](figures/pa1-response-surface.svg).

![Bề mặt đáp ứng R theo (λ, μ) tại ν_oracle](figures/pa1-response-surface.png)

## Kiểm tra sanity và cách tái lập

- `greedy k = 1` mean `R`: `val = 1.000000`, `test = 1.000000` (khớp chính xác `1.0`).
- `greedy k = 3` trên `test` từ `matrix.npz`: `0.989316` vs `pa1-final-test.csv`: `0.989316` (làm tròn 4 chữ số: `0.9893` vs `0.9893`).
- `greedy k = 10` trên `test` từ `matrix.npz`: `0.983740` vs `pa1-final-test.csv`: `0.983733` (làm tròn 4 chữ số: `0.9837` vs `0.9837`; chênh lệch nhỏ do 1 trường hợp 1-ULP đã ghi nhận trong `pa1-final-test.md`).
- `oracle` trên `test`: `0.977755` (làm tròn 4 chữ số: `0.9778`, khớp `0.9778`).
- `val` láng giềng `±0.1`: `0.9938` vs oracle `0.9741` (khớp `0.9938` vs `0.9741` trong `pa1-portfolio.md`).
- **Dữ liệu CSV đầy đủ:** [`pa1-portfolio-checks.csv`](pa1-portfolio-checks.csv).
- **Commit nền:** `88d5d94` (`88d5d940aad62c0b24f586d1843b4ed97dcfa22e`)
- **Ngày chạy:** `2026-12-15` (UTC: `2026-12-15T06:11:19.677623+00:00`)

Lệnh tái lập:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/portfolio_checks.py --matrix runtime-output/pa1/grid/matrix.npz --locked runtime-output/pa1/portfolio/locked.json --final-test-csv experiments/results/pa1-final-test.csv --manifest C:/Users/ADMIN/Documents/routecraft-cvrp-ag1/runtime-output/pa1/instances/manifest.csv --out-md experiments/results/pa1-portfolio-checks.md --out-csv experiments/results/pa1-portfolio-checks.csv --figures-dir experiments/results/figures --affinity 0x540
```
