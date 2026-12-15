# Thực nghiệm hàng loạt

Chỉ dùng thư viện chuẩn của Python (tương thích 3.12).

## Build Release

```
cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build/Release
```

## Chạy

```
python experiments/run_benchmark.py --config "nn=--method nn"
python experiments/run_benchmark.py --instances "data/benchmarks/cvrplib/A/*.vrp" \
    --config "nn=--method nn" --config "cw=--method cw --lambda 1 --mu 1 --nu 1" \
    --jobs 6 --timeout 60 --out runtime-output/experiments/results.csv
python experiments/summarize.py runtime-output/experiments/results.csv [--out bang.md]
```

Tham số: `--exe`, `--instances` (glob, lặp được), `--bks`, `--config NAME=ARGS`
(lặp được; ARGS tách bằng `shlex` rồi chèn vào lệnh `solve`), `--out`,
`--jobs` (tối đa 6), `--timeout` (giây mỗi lần chạy), `--no-pin`.
Thiếu `bks.csv` hoặc thiếu dòng của instance thì `bks` và `gap_pct` để trống.

## Cột CSV

`instance, set, customers, k, config, status, total_distance, num_routes, bks,
gap_pct, vehicles_minus_k, construct_ms, total_ms, git_sha, timestamp`

- `status`: `ok`, `error`, `timeout`, `infeasible`.
- `gap_pct` = (total - bks) / bks * 100, làm tròn 4 chữ số.
- `vehicles_minus_k` = `num_routes` - `k`.
- `total_ms` = tổng các pha trong `timings_ms`.
- `git_sha` thêm `-dirty` nếu working tree bẩn; `timestamp` là ISO 8601 UTC.

## Resume

Khóa là (`set`, `instance`, `config`). Khóa đã có dòng `ok` thì bị bỏ qua.
Khóa chỉ có dòng lỗi thì chạy lại và ghi thêm dòng mới; dòng sau cùng của mỗi
khóa là dòng có hiệu lực (`summarize.py` cũng làm vậy). Mỗi dòng được ghi và
flush ngay khi xong, nên ngắt giữa chừng không mất kết quả đã có.

## Ghim CPU

Mặc định ghim vào P-core (CPU logic 0-11, mask `0xFFF`) khi máy có từ 12 CPU
logic trở lên: Windows dùng `SetProcessAffinityMask`, Linux dùng
`os.sched_setaffinity`; tiến trình con kế thừa. Nơi khác chỉ in cảnh báo.
Tắt bằng `--no-pin`.

## Môi trường Python cho học máy

Các script thực nghiệm và unittest hiện có chỉ cần thư viện chuẩn. Phần học máy
(PyVRP, numpy, scikit-learn) dùng venv riêng ở gốc repo (`.venv`, đã bị ignore):

```
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r experiments/requirements.txt   # Linux: .venv/bin/python
```

Smoke test PyVRP (đọc `.vrp` làm tròn từng cạnh, số xe không giới hạn, so chi
phí PyVRP với chi phí tính lại độc lập, kiểm tra nghiệm hợp lệ):

```
.venv/Scripts/python.exe experiments/tools/pyvrp_smoke.py data/benchmarks/cvrplib/A/A-n32-k5.vrp --seconds 5 --seed 1
```

## Sinh bộ dữ liệu PA1 (kiểu X)

Script `experiments/pa1/generate_instances.py` sinh các bộ `train`/`val`/`test`
(mặc định 500 / 100 / 200 instance, 20–99 khách hàng, định dạng `.vrp` tương thích
parser C++) cùng tệp `manifest.csv` theo seed cố định từng instance (chạy lại cho
kết quả giống hệt từng byte):

```
.venv/Scripts/python.exe experiments/pa1/generate_instances.py --out runtime-output/pa1/instances
```

Tham số tùy chọn: `--train`, `--val`, `--test` để chỉnh số lượng mỗi tập.

## Gán nhãn cạnh và chi phí tham chiếu bằng PyVRP

Script `experiments/pa1/label_edges.py` chạy PyVRP (đội xe không giới hạn,
khoảng cách `EUC_2D` làm tròn từng cạnh, giới hạn `2 + 0.05 * n` giây mỗi seed)
qua nhiều seed cho từng instance trong `train`/`val`/`test`, đối chiếu lại chi
phí độc lập bằng ma trận khoảng cách của dự án và ghi:

- `<out>/<split>/<instance>.json`: `instance`, `split`, `customers`, `k_min`,
  `seeds`, `seconds`, `costs`, `feasible`, `best_cost`, `best_seed`,
  `best_routes` (chỉ số nội bộ `1..n`), và `edges` (`[i, j, freq]` với
  `1 <= i < j <= n`, chỉ giữ `freq > 0`).
- `<out>/summary.csv`: ghi và flush ngay sau từng instance (`instance, split,
  customers, k_min, best_cost, num_routes_best, cost_seed1..3, spread_pct,
  seconds_total, status`); chạy lại sẽ tự bỏ qua các instance đã có `status=ok`.

```
.venv/Scripts/python.exe experiments/pa1/label_edges.py \
    --instances runtime-output/pa1/instances \
    --out runtime-output/pa1/labels \
    --seeds 1 2 3 --jobs 3 --affinity 0x015
```

Tham số tùy chọn: `--splits`, `--limit`, `--seeds`, `--jobs` (tối đa 3),
`--affinity` (mặt nạ CPU; worker tự hạ ưu tiên `BelowNormal`).

## Tinh chỉnh tham số toàn cục W2 (PA1)

Script `experiments/pa1/tune_w2.py` tìm kiếm ngẫu nhiên một bộ `(lambda, mu, nu)`
toàn cục tốt nhất cho Clarke–Wright W1 theo mục tiêu `mean(D_t(I) / D_W0(I))`
(nhỏ hơn là tốt hơn; mỗi lần giải đều phải khả thi):

- Vòng 1: 400 bộ ngẫu nhiên (`default_rng(2026)`, `lambda ~ U[0.1, 2.0]`,
  `mu, nu ~ U[0, 2.0]`, làm tròn 3 chữ số) cùng hai bộ cố định `W0 = (1, 0, 0)`
  và `(1, 0.1, 0)` trên 100 instance `train` đầu tiên theo thứ tự tên.
- Vòng 2: 20 bộ tốt nhất của vòng 1 đánh giá trên toàn bộ 500 instance `train`
  (hòa chọn `lambda`, rồi `mu`, rồi `nu` nhỏ hơn).
- Validation: đánh giá bộ được chọn và `W0` trên 100 instance `val`, báo cáo
  mục tiêu và mức cải thiện trung vị theo từng instance so với `W0`.

```
.venv/Scripts/python.exe experiments/pa1/tune_w2.py \
    --instances-dir runtime-output/pa1/instances \
    --out runtime-output/pa1/w2
```

Kết quả ghi vào `--out`: `runs.csv` (ghi và flush ngay từng dòng, chạy lại tự
bỏ qua các dòng đã `ok`) và `w2.json`. Hỗ trợ `--stage1-configs`,
`--stage1-instances`, `--stage2-top-k`, `--stage2-instances`, `--val-instances`
để chạy thử nhanh; mặc định chạy tối đa 3 worker, ghim CPU mask `0x540` và mức
ưu tiên `BelowNormal`.

## Đánh giá các biến thể Clarke–Wright trên tập sinh (PA1)

Script `experiments/pa1/evaluate.py` chạy so sánh `W0` (`--method cw`),
`W1-grid` (`--method cw-grid`, oracle theo từng instance trên lưới mặc định),
`W2` (`--method cw --lambda 1.169 --mu 0.165 --nu 1.141`) và tùy chọn `W4`
(`--method cw-scores --scores <w4-dir>/<split>/<instance>.csv` khi truyền
`--w4-scores`) trên các tập `val`/`test`:

```
.venv/Scripts/python.exe experiments/pa1/evaluate.py \
    --instances runtime-output/pa1/instances \
    --reference runtime-output/pa1/labels/summary.csv \
    --out runtime-output/pa1/eval \
    --splits val test --jobs 3 --affinity 0x540
```

- Đầu ra trong `--out`: `runs.csv` (ghi và flush từng dòng, chạy lại tự bỏ qua
  các khóa `(split, instance, method)` đã `ok` — khi bổ sung `--w4-scores` sau
  này chỉ chạy thêm `W4`), `summary.md` và `summary.json`.
- Nếu tệp tham chiếu PyVRP chưa có hoặc chưa đủ dòng `ok`, script vẫn tính mọi
  chỉ số còn lại (tỷ số `D/D_W0`, so sánh cặp, bootstrap 95% CI trung vị với
  2.000 mẫu `seed=0`, Wilcoxon một phía bỏ hiệu 0 và hiệu chỉnh Holm theo từng
  split, dòng chỉ báo cổng 1 trên `val`); chạy lại với tệp tham chiếu đầy đủ sẽ
  tự điền đủ gap mà không giải lại.

## Học điểm cạnh Clarke–Wright bằng gradient boosting (W4, PA1)

- `experiments/pa1/features.py`: trích xuất 14 đặc trưng cạnh không thứ nguyên
  cho mọi cặp khách hàng ứng viên (`1 <= i < j <= n`, `s0 = d0i + d0j - dij > 0`
  theo khoảng cách `EUC_2D` làm tròn từng cạnh đúng như bộ giải C++), đọc nhãn
  tần suất cạnh PyVRP (`freq`, nhãn nhị phân `freq >= 0.5`), lưu/đọc cache
  `features_<split>.npz` và ghi tệp CSV điểm cặp đúng hợp đồng `cw-scores`
  (cặp không phải ứng viên có điểm `0`).
- `experiments/pa1/train_w4.py`: huấn luyện và chọn trên tập `val` bằng cách chạy
  trực tiếp `routecraft --method cw-scores` với mục tiêu `mean(D / D_W0)` (nhỏ hơn
  là tốt hơn). Mặc định (`--grid score-forms`) huấn luyện lại hai mô hình tốt nhất
  (`HistGradientBoostingClassifier` depth 3 iter 200 và `HistGradientBoostingRegressor`
  depth 5 iter 200, `learning_rate=0.1`, `random_state=0`, `p` chặn về `[0, 1]`)
  và thử 46 dạng điểm kết hợp với savings cổ điển `s0 / dbar`:
  - `hybrid_a`: `(s0 / dbar) * (1 + a * p)` với `a ∈ {0.1, 0.25, 0.5, 1, 2, 4, 8}`.
  - `additive_b`: `s0 / dbar + b * p` với `b ∈ {0.05, 0.1, 0.2, 0.5, 1}`.
  - `sublists_l`: chia các cặp ứng viên đã sắp theo `s0` giảm dần (hòa theo `(i, j)`
    tăng dần) thành khối kích thước `l ∈ {2, 3, 5, 10, 20, 50}`, điểm `(num_blocks - block) * 2 + p`.
  - `prune_t`: `s0 / dbar` nếu `p >= t`, ngược lại `s0 / dbar - 1e6`, với `t ∈ {0.01, 0.02, 0.05, 0.1, 0.2}`.
  Hòa chọn theo thứ tự dạng đơn giản hơn (`prune < sublists < hybrid < additive`),
  tham số nhỏ hơn, rồi classifier trước regressor; mốc `reg_d5_i200_p_s0` được giữ
  trong bảng để đối chiếu (có thể chạy lưới 16 ứng viên gốc bằng `--grid t05`).
  Tập `test` không được chạm trong quá trình chọn và chỉ xuất tệp điểm cho ứng viên thắng cuộc.

```
.venv/Scripts/python.exe experiments/pa1/train_w4.py \
    --instances runtime-output/pa1/instances \
    --labels runtime-output/pa1/labels \
    --out runtime-output/pa1/w4 \
    --exe build/Release/bin/Release/routecraft.exe \
    --jobs 3 --affinity 0x015
```

- Đầu ra trong `--out`: `features_<split>.npz`, `val_runs.csv` (ghi và flush
  ngay từng dòng, chạy lại tự bỏ qua dòng đã `ok`), `selection.csv` (gộp và giữ
  các dòng cũ, kèm cột `form` và `param`), `w4.json` (kèm top 10, tốt nhất từng
  dạng điểm, kết quả kiểm tra sanity `cw-scores == cw` và top 10 độ quan trọng
  đặc trưng bằng permutation trên `val`), `model.pkl`, và `scores/<split>/<instance>.csv`
  cho `val` và `test`.

## Chẩn đoán thứ tự ghép theo điểm cạnh W4 (PA1, tập `val`)

Script `experiments/pa1/diagnose_w4.py` chẩn đoán trên 100 instance `val` lý do
xác suất cạnh `p` có AUC cao nhưng cho thứ tự ghép Clarke–Wright kém hơn `W0`
(kiểm tra chỉ số qua `best_edges`, thang nhiễu `freq_sigma_{0,0.1,0.2,0.3}`,
đối chứng nhiễu đều `s0_unif`, thứ tự khoảng cách `neg_dist`, `p_only`, `w4_best`
và hai pha `two_phase_{0.5,0.8,0.9}`; tự kiểm chứng đồng nhất thức
`D = Σ 2·d0i − Σ s0` trên mọi lượt giải và hỗ trợ resume theo `(variant, seed, instance)`):

```
.venv/Scripts/python.exe experiments/pa1/diagnose_w4.py \
    --instances runtime-output/pa1/instances \
    --labels runtime-output/pa1/labels \
    --w4-dir runtime-output/pa1/w4 \
    --eval-runs runtime-output/pa1/eval-final/runs.csv \
    --out runtime-output/pa1/diag \
    --exe build/Release/bin/Release/routecraft.exe \
    --jobs 3 --affinity 0x15
```

- Đầu ra trong `--out`: `runs.csv` (ghi và flush ngay từng lượt chạy),
  `metrics.csv` (theo `variant × instance`), `fig1_points.csv` (dữ liệu vẽ
  `D/D_W0` theo `precision@(n − m)`), `summary.md` và `summary.json`.
- Bảng tổng hợp và kết luận thăm dò sau Cổng 1 được lưu tại
  `experiments/results/pa1-diagnosis.{csv,md}`.

## Ma trận chi phí trên lưới W1 (PA1)

Script `experiments/pa1/grid_matrix.py` chạy `routecraft solve --method cw-grid --grid-out`
trên toàn bộ instance trong các split (`train`, `val`, `test`) để ghi chi phí mọi cấu hình
`(lambda, mu, nu)` của lưới mặc định (8.820 cấu hình) ra `<out>/<split>/<instance>.csv`
(ghi qua tệp tạm rồi đổi tên nguyên tử; chạy lại tự bỏ qua tệp đã đủ 8.821 dòng), sau đó
ghép thành `<out>/matrix.npz` (`instances`, `splits`, `params` 8820×3 float64 kiểm tra trùng
khớp trên mọi tệp, `cost` N×8820 int64, `routes` N×8820 int16) và `<out>/manifest.csv`:

```
.venv/Scripts/python.exe experiments/pa1/grid_matrix.py \
    --instances runtime-output/pa1/instances \
    --out runtime-output/pa1/grid \
    --jobs 3 --affinity 0x540
```

Truyền thêm `--verify-eval runtime-output/pa1/eval/runs.csv` để đối chiếu `matrix.npz` với
`W1-grid`, `W0` và chạy lại ngẫu nhiên `--method cw`, ghi kết quả ra `<out>/verify.txt`.

## Danh mục tĩnh và bộ chọn cấu hình theo instance (PA1)

Script `experiments/pa1/portfolio.py` đọc ma trận chi phí `matrix.npz` (loại bỏ ngay các hàng
ngoài `train`/`val`), xây dựng danh mục tĩnh `k = 1..128` bằng chọn tham lam tiến trên `train`
(bắt đầu từ `W0 = (1, 0, 0)`, phá hòa theo chỉ số cột nhỏ nhất), huấn luyện và chọn bộ chọn cấu
hình theo instance (`kNN` và `HistGradientBoostingRegressor` trên 11 đặc trưng `.vrp`, 5-fold CV
`seed = 0` trên `train` cho `K ∈ {16, 32, 64, 128}`), đồng thời thực hiện phân tích khả năng dự
đoán (theo lớp, chuyển giao NN/ngẫu nhiên, độ bền vững láng giềng `±0,1` quanh oracle):

```
.venv/Scripts/python.exe experiments/pa1/portfolio.py \
    --matrix runtime-output/pa1/grid/matrix.npz \
    --instances runtime-output/pa1/instances \
    --manifest runtime-output/pa1/instances/manifest.csv \
    --eval-runs runtime-output/pa1/eval/runs.csv \
    --out runtime-output/pa1/portfolio --jobs 3 --affinity 0x540
```

Đầu ra trong `--out`: `curve.csv`, `selector_cv.csv`, `val_rows.csv`, `summary.md`, `locked.json`
(đóng băng danh mục `k = 3`, `k = 10`, thứ tự 128 cấu hình và đặc tả bộ chọn) và `selector.pkl`.

## Lưu kết quả

- Kết quả tạm: `runtime-output/experiments/` (không commit).
- Kết quả đã chọn để tái lập: `experiments/results/` (commit, kèm bảng tổng hợp).

## Kiểm tra kết hợp `W2 + κ·dbar·p` (PA1, tập `val`)

Script `experiments/pa1/w2_kappa.py` tái lập công thức savings tham số hóa `W2` của bộ giải C++ trong Python, cộng số hạng xác suất cạnh `W4` theo dạng `s_W2(i, j) + κ·dbar·p(i, j)` cho `κ ∈ {0; 0,05; 0,1; 0,2; 0,5}`, chạy qua `cw-scores` trên 100 instance `val` (hỗ trợ resume, kiểm chứng sanity `κ = 0` khớp `W2`, ghim worker `0x15` và `BelowNormal`), chọn `κ` theo `argmin mean(D/D_W0)` và khi truyền `--write-test-scores` chỉ ghi tệp điểm cho tập `test` tại `<out>/scores/test/` cùng `<out>/locked.json` mà không chạy solver trên `test`.

```
.venv/Scripts/python.exe experiments/pa1/w2_kappa.py \
    --instances runtime-output/pa1/instances \
    --w4-dir runtime-output/pa1/w4 \
    --eval-runs runtime-output/pa1/eval-final/runs.csv \
    --out runtime-output/pa1/w2_kappa \
    --kappas 0 0.05 0.1 0.2 0.5 \
    --jobs 3 --affinity 0x15 \
    --exe build/Release/bin/Release/routecraft.exe \
    --write-test-scores
```

Bảng kết quả thăm dò trên `val` và phán quyết so với tiêu chí dừng lưu tại `experiments/results/pa1-w2-kappa.{csv,md}`.

## Đánh giá chốt tập kiểm tra `test` (PA1)

Script `experiments/pa1/final_test.py` thực hiện đợt đánh giá chốt duy nhất trên 200 instance tập `test` cho toàn bộ cấu hình đã đóng băng trên `train`/`val` (`W0`, `W2`, `W4`, `W1-grid` tái sử dụng từ `eval-final/runs.csv`; chạy `W2 + 0.1·p` qua `cw-scores`; chạy 10 cấu hình danh mục `portfolio_k3`/`portfolio_k10` qua `cw` và đối chiếu với `matrix.npz`; trích xuất 11 đặc trưng qua `portfolio.py` và dự đoán `selector_top1`/`selector_top3`), kèm pha đo thời gian tuần tự trên bản build Release (`--jobs 1`, ghim `0x15` và `BelowNormal`, không tính thời gian khởi động tiến trình):

```
.venv/Scripts/python.exe experiments/pa1/final_test.py --phase quality --jobs 3 --affinity 0x15
.venv/Scripts/python.exe experiments/pa1/final_test.py --phase timing --jobs 1 --affinity 0x15
.venv/Scripts/python.exe experiments/pa1/final_test.py --phase summarize --affinity 0x15
```

Kết quả chốt theo từng `instance × method` và báo cáo tổng hợp (so sánh cặp vs `W2`/`W0` có hiệu chỉnh Holm riêng, phân tách theo tam phân vị `n`, `depot_mode`, `customer_mode` và bảng thời gian Release) được lưu tại `experiments/results/pa1-final-test.{csv,md}`.

## Đánh giá danh mục đã khóa trên CVRPLIB A/B/P (mô tả) và hình minh họa PA1

- Script `experiments/pa1/abp_portfolio.py` áp dụng danh mục tham số đã khóa trên tập `train` sinh (`k = 3`, `k = 10`, đọc tọa độ `float64` chính xác từ `matrix.npz` để tránh lệch 1-ULP) cùng `W0`, `W2` lên 73 instance CVRPLIB A/B/P (ngoài miền, chỉ mô tả; đối chiếu `W0` khớp 73/73 với `baseline-nn-cw.csv` và sao chép `W1-grid` từ `w1-grid.csv`), đồng thời thống kê cơ cấu thắng cuộc của 10 cấu hình trên các hàng `test` của `matrix.npz`.
- Script `experiments/pa1/figures.py` vẽ hai hình minh họa bằng `matplotlib` (`Agg`, PNG 150 dpi và SVG): `experiments/results/figures/pa1-precision.{png,svg}` (`D/D_W0` theo `precision@(n − m)` từ dữ liệu chẩn đoán `val`) và `experiments/results/figures/pa1-instance.{png,svg}` (bố cục 2 × 2 tuyến đường của `W0`, `W2`, `W4`, `portfolio k = 10` trên một instance `test` có `depot_mode = E` hoặc `customer_mode = C` và `n ≤ 60` với hiệu `D_W4 − D_port10` lớn nhất).

```
.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --jobs 3 --affinity 0x15
.venv/Scripts/python.exe experiments/pa1/figures.py --affinity 0x15
.venv/Scripts/python.exe experiments/pa1/abp_portfolio.py --write-md-only --affinity 0x15
```

Kết quả và bảng tổng hợp lưu tại `experiments/results/pa1-abp-portfolio.{csv,md}`.

## Kiểm tra độ bền vững bổ sung cho danh mục tham số (PA1)

Script `experiments/pa1/portfolio_checks.py` thực hiện 3 kiểm tra độ bền vững bổ sung trực tiếp trên ma trận chi phí `matrix.npz` và kết quả chốt `experiments/results/pa1-final-test.csv` (không tinh chỉnh lại; số liệu trên `test` chỉ mang tính mô tả): (1) đối chứng 200 danh mục ngẫu nhiên chứa `W0` và đường cong `k`–chất lượng–thời gian cho `k ∈ {1, 2, 3, 5, 10, 20, 50, 128}` kèm mốc ngang ngân sách thời gian `W4` (`k = 56`), (2) khoảng tin cậy bootstrap 95% (2.000 mẫu, `seed = 0`) cho `mean D/D_W0` và trung vị `Δ vs W2` cùng kiểm định dấu nhị thức hai phía chính xác cho `W4 vs W2`, và (3) phân tích bề mặt đáp ứng láng giềng `±0,1` quanh oracle kèm 2 cặp hình PNG/SVG:

```
.venv/Scripts/python.exe experiments/pa1/portfolio_checks.py \
    --matrix runtime-output/pa1/grid/matrix.npz \
    --locked runtime-output/pa1/portfolio/locked.json \
    --final-test-csv experiments/results/pa1-final-test.csv \
    --manifest runtime-output/pa1/instances/manifest.csv \
    --out-md experiments/results/pa1-portfolio-checks.md \
    --out-csv experiments/results/pa1-portfolio-checks.csv \
    --figures-dir experiments/results/figures \
    --affinity 0x540
```

Báo cáo, bảng số liệu và hình được lưu tại `experiments/results/pa1-portfolio-checks.{md,csv}` và `experiments/results/figures/pa1-{portfolio-curve,response-surface}.{png,svg}`.
