# Thử nghiệm bổ sung xác suất cạnh W4 vào savings W2 (`s_W2 + κ·dbar·p`) trên tập kiểm định PA1

> **Bối cảnh:** Kết quả **thăm dò sau Cổng 1, chỉ tập kiểm định, quy mô thu nhỏ** (100 instance `val`; không đánh giá trên tập `test`, số lượt chạy solver trên `test` = `0`).

## Tóm tắt

Thử nghiệm kiểm tra liệu xác suất cạnh `p(i, j)` từ mô hình `W4` (`clf_d3_i200`, `HistGradientBoostingClassifier`, `max_depth=3`, `max_iter=200`, chặn về `[0, 1]`) có bổ sung thông tin vượt trên hàm savings tham số hóa `W2` với `(λ, μ, ν) = (1,169; 0,165; 1,141)` hay không, bằng công thức điểm cặp `s_W2(i, j) + κ·dbar·p(i, j)` cho `κ ∈ {0; 0,05; 0,1; 0,2; 0,5}` chạy qua `routecraft --method cw-scores`.

- **Kiểm tra sanity (`κ = 0` so với `W2` trong `eval-final/runs.csv`):** khớp chính xác `100/100` instance `val` (`0` sai lệch về tổng quãng đường).
- **Quy tắc chọn tiền đăng ký (`argmin_κ mean(D / D_W0)` trên `val`, gồm `κ = 0`):** chọn **`κ = 0,1`** với trung bình `D / D_W0 = 0,994970` (thấp hơn `W2 = 0,997274` và `W4 = 0,997129`), trung vị `D / D_W0 = 0,996667`, thắng/hòa/thua `55/6/39` so với `W2`.
- **Phán quyết theo tiêu chí dừng (`< 0,1%` cải thiện trung bình so với `W2`):** **vượt ngưỡng dừng (có cải thiện trên `val`)** — cải thiện trung bình theo từng instance so với `W2` đạt **`+0,2247%`** (giảm tỷ số trung bình `D / D_W0` đạt **`+0,2310%`**), cả hai đều `≥ 0,1%`. Tuy vậy, tín hiệu trên `val` vẫn cần thận trọng: cải thiện trung vị chỉ `+0,0757%`, kiểm định Wilcoxon một phía chưa đạt mức `0,05` (`p = 0,07095`), và đường cong theo `κ` không đơn điệu (`κ = 0,05` kém hơn `W2` `-0,0779%`, còn `κ ≥ 0,2` suy giảm rõ rệt).
- **Chuẩn bị khóa cho đánh giá `test` sau này:** đã ghi đủ `200` tệp điểm cho `κ = 0,1` tại `runtime-output/pa1/w2_kappa/scores/test/` và lưu siêu dữ liệu khóa tại `runtime-output/pa1/w2_kappa/locked.json` với **`0` lượt giải trên tập `test`**.

## Bảng kết quả tập kiểm định (`val`, n = 100)

| κ | D/D_W0 TB | D/D_W0 TV | Cải thiện TB vs W2 (%) | Cải thiện tỷ số TB vs W2 (%) | Cải thiện TV vs W2 (%) | W / T / L vs W2 | Wilcoxon 1 phía vs W2 (`p`) | Số tuyến TB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `0` | `0.997274` | `1.000000` | `+0.0000` | `+0.0000` | `+0.0000` | `0 / 100 / 0` | `1.0000` (`n=0`) | `9.10` |
| `0.05` | `0.997985` | `1.000071` | `-0.0779` | `-0.0714` | `+0.0000` | `43 / 13 / 44` | `0.5337` (`W=1934`) | `9.18` |
| **`0.1`** | **`0.994970`** | **`0.996667`** | **`+0.2247`** | **`+0.2310`** | **`+0.0757`** | **`55 / 6 / 39`** | **`0.07095` (`W=1843`)** | **`9.17`** |
| `0.2` | `1.001740` | `1.003053` | `-0.4562` | `-0.4479` | `-0.3320` | `38 / 1 / 61` | `0.9844` (`W=3092`) | `9.26` |
| `0.5` | `1.021503` | `1.018567` | `-2.4469` | `-2.4296` | `-1.8194` | `24 / 0 / 76` | `1.0000` (`W=4369`) | `9.43` |

Ghi chú:
- Mốc đối chiếu từ `runtime-output/pa1/eval-final/runs.csv` trên cùng 100 instance `val`: `W0` có `D/D_W0 TB = 1,000000`, `W2` có `D/D_W0 TB = 0,997274`, `W4` (`clf_d3_i200_additive_0.1`) có `D/D_W0 TB = 0,997129`.
- Cải thiện theo từng instance được tính là `(D_W2 − D_κ) / D_W2 × 100%` (dương là tốt hơn `W2`). Kiểm định Wilcoxon signed-rank một phía kiểm tra giả thuyết `D_κ < D_W2` trên các hiệu khác 0 (`zero_method="wilcox"`).
- Dữ liệu bảng dạng CSV: [`pa1-w2-kappa.csv`](pa1-w2-kappa.csv).

## Tái lập và kiểm chứng

- **Trạng thái chạy `val`:** `500/500` lượt chạy `cw-scores` đều `ok` và khả thi (`0` lỗi, `0` lượt chạy trên `test`).
- **Commit nền (`feat/80-w2-kappa`):** `5b4f95d` (`5b4f95d28d3817230110736e5f4f2384338908ec`).
- **Ngày chạy:** `2026-12-15` (UTC: `2026-12-15T05:12:04+00:00`, thời gian chạy `6,73s`).
- **Môi trường:** Windows 11, bản build Release `build/Release/bin/Release/routecraft.exe`, Python `.venv`, tối đa 3 worker song song, ghim CPU mask `0x15` và mức ưu tiên `BelowNormal` (đã xác minh tiến trình chính và `500/500` lượt worker).

Lệnh đã chạy:

```
C:/Users/ADMIN/Documents/routecraft-cvrp/.venv/Scripts/python.exe experiments/pa1/w2_kappa.py \
    --instances runtime-output/pa1/instances \
    --w4-dir runtime-output/pa1/w4 \
    --eval-runs runtime-output/pa1/eval-final/runs.csv \
    --out runtime-output/pa1/w2_kappa \
    --kappas 0 0.05 0.1 0.2 0.5 \
    --jobs 3 --affinity 0x15 \
    --exe build/Release/bin/Release/routecraft.exe \
    --write-test-scores
```
