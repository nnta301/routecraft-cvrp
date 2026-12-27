# Sprint 3 — Học điểm cho Clarke–Wright (bản thu nhỏ)

## Trạng thái

Đã hoàn tất (thực nghiệm 14–15/12/2026; đã hoàn thiện báo cáo viết, bộ slide bảo vệ, ghi chú thuyết trình và script demo cho buổi bảo vệ Project 1 ngày 04/01/2027).

## Bối cảnh

Giảng viên hướng dẫn đã duyệt hướng Clarke–Wright với điểm học được (PA1, xem [phản biện tính mới](../research/novelty-review-learned-cw.md) và [giao thức thực nghiệm](../experiment-protocol.md)). PA1 đầy đủ cần khoảng 10–12 tuần, trong khi còn khoảng một tuần tới buổi báo cáo. Sprint 3 vì vậy chạy toàn bộ chuỗi sinh dữ liệu → gán nhãn → học điểm → đánh giá ở quy mô nhỏ, để có kết quả sơ bộ thật. Bản đầy đủ theo giao thức làm ở các sprint sau.

## Mục tiêu

Có bảng so sánh W0, W1-grid, W2 và W4 trên tập kiểm tra sinh, kèm chỉ báo cổng 1 trên tập kiểm định, đủ để trình bày như kết quả sơ bộ của PA1.

## Phạm vi

- Bộ sinh instance kiểu X, 20–99 khách: 500 huấn luyện, 100 kiểm định, 200 kiểm tra (giao thức: khoảng 2.000 / 300 / 500).
- Nhãn cạnh từ PyVRP: khoảng cách EUC_2D làm tròn, đội xe không giới hạn, 3 seed, thời gian chạy ngắn. Chi phí tốt nhất của PyVRP làm mốc tính gap trên tập sinh.
- W2 thu nhỏ: một bộ (λ, μ, ν) chung cho mọi instance, chọn bằng random search trên tập huấn luyện (giao thức: trọng số tuyến tính trên bộ đặc trưng).
- W4: gradient boosting nông của scikit-learn trên đặc trưng không thứ nguyên, siêu tham số chọn trên tập kiểm định.
- Điểm học được đưa vào Clarke–Wright C++ qua file CSV (`--method cw-scores`), chưa xuất mô hình sang C++.
- Đánh giá trên tập kiểm tra sinh: gap so với PyVRP, Δ theo cặp, Wilcoxon, đếm thắng/hòa/thua.

## Ngoài phạm vi

- Chạy mô hình học trên A, B, P: theo giao thức, chỉ chạy một lần sau cổng 1 với cấu hình đã đóng băng.
- SubLists, PA2 (Clarke–Wright ngẫu nhiên hóa), local search, xuất mô hình sang C++.
- Các issue tồn từ Sprint 1: #21, #22, #24, #25, #49.

## Các issue đã cam kết

| Issue | Nội dung | Phụ thuộc |
| --- | --- | --- |
| [#60](https://github.com/nnta301/routecraft-cvrp/issues/60) | Bộ sinh instance kiểu X | — |
| [#61](https://github.com/nnta301/routecraft-cvrp/issues/61) | Gán nhãn cạnh bằng PyVRP | #60 |
| [#62](https://github.com/nnta301/routecraft-cvrp/issues/62) | Clarke–Wright với điểm đọc từ file (`cw-scores`) | — |
| [#63](https://github.com/nnta301/routecraft-cvrp/issues/63) | Tune W2 trên tập huấn luyện sinh | #60 |
| [#64](https://github.com/nnta301/routecraft-cvrp/issues/64) | Đặc trưng cạnh và huấn luyện W4 | #61, #62 |
| [#65](https://github.com/nnta301/routecraft-cvrp/issues/65) | Đánh giá W0/W1-grid/W2/W4 trên tập kiểm tra sinh | #63, #64 |
| [#66](https://github.com/nnta301/routecraft-cvrp/issues/66) | Kế hoạch Sprint 3 và thống nhất tài liệu PA1 | — |

#60 và #62 làm song song; #61 và #63 làm song song sau #60.

## Tiêu chí hoàn thành

- [x] 800 instance sinh tái lập được từ seed; nhãn PyVRP cho cả ba tập.
- [x] `cw-scores` có test, cho cùng kết quả với `cw` khi điểm bằng savings gốc.
- [x] W2 và W4 được chọn chỉ dựa trên tập huấn luyện và kiểm định.
- [x] Bảng kết quả trên tập kiểm tra sinh được commit ở `experiments/results/` theo quy ước của `data/README.md`, ghi rõ đây là kết quả sơ bộ, quy mô thu nhỏ.

## Kết quả

Toàn bộ là kết quả sơ bộ ở quy mô thu nhỏ. Tham chiếu gap là PyVRP chạy ngắn 3 seed, không phải tối ưu.

| Việc | PR | Kết quả |
| --- | --- | --- |
| Đánh giá W0/W1-grid/W2/W4 | [#76](https://github.com/nnta301/routecraft-cvrp/pull/76) | [pa1-scaled](../../experiments/results/pa1-scaled.md): Cổng 1 không đạt (W4 so với W2 trên val: trung vị Δ 0,000%) |
| Ma trận chi phí trên lưới W1 | [#77](https://github.com/nnta301/routecraft-cvrp/pull/77) | `cw-grid --grid-out`, 800 × 8.820 |
| Chẩn đoán W4 | [#79](https://github.com/nnta301/routecraft-cvrp/pull/79) | [pa1-diagnosis](../../experiments/results/pa1-diagnosis.md): AUC gộp 0,977 (10-NN 0,891), precision@(n − m) 0,581; precision cao chưa đủ (ở σ = 0,2: TV 0,981 / TB 1,027; W0 chỉ 0,274 vẫn thắng xa p_only) |
| Danh mục và bộ chọn (thăm dò sau Cổng 1) | [#81](https://github.com/nnta301/routecraft-cvrp/pull/81) | [pa1-portfolio](../../experiments/results/pa1-portfolio.md) |
| W2 + κ·p (thăm dò) | [#82](https://github.com/nnta301/routecraft-cvrp/pull/82) | [pa1-w2-kappa](../../experiments/results/pa1-w2-kappa.md): lợi trên val không lặp lại trên test |
| Tập kiểm tra một lần | [#84](https://github.com/nnta301/routecraft-cvrp/pull/84) | [pa1-final-test](../../experiments/results/pa1-final-test.md) |
| Kiểm tra bổ sung, hình | [#89](https://github.com/nnta301/routecraft-cvrp/pull/89), [#90](https://github.com/nnta301/routecraft-cvrp/pull/90) | [pa1-portfolio-checks](../../experiments/results/pa1-portfolio-checks.md), [pa1-abp-portfolio](../../experiments/results/pa1-abp-portfolio.md) |

Tập kiểm tra sinh (200 instance), D/D_W0 trung bình:

- W2 0,9989; W4 1,0006; W2 + 0,1·p 1,0008. W4 không hơn W2: trung vị Δ +0,10%, CI [−0,04%; +0,23%].
- Danh mục 10 bộ tham số cố định: 0,9837, tốt hơn W2 với trung vị 0,81% (160/22/18), trong 1,6 ms; đóng 72% khoảng trống tới oracle W1-grid (0,9778). Danh mục tốt hơn tập con ngẫu nhiên cùng cỡ.
- Bộ chọn tham số theo đặc trưng instance (top-1) không hơn W2.

Trên A/B/P (ngoài miền, chỉ mô tả), gap trung bình: W0 5,42%, W2 4,58%, danh mục k = 10 3,00%, W1-grid 2,00%.

Câu chuyện và giới hạn khi trình bày: [report-story-pa1](../research/report-story-pa1.md).

## Tổng kết

### Điều làm tốt

- Cổng 1 và quy tắc chọn được chốt trước. Các cấu hình sau Cổng 1 được đăng ký trong LOG trước khi chạy, và test chỉ chạy một lần.
- Chẩn đoán loại trừ được lỗi đường ống bằng một bổ đề kiểm được: cạnh nghiệm PyVRP xếp trước cho lại đúng chi phí PyVRP trên 100/100 instance.
- Ma trận chi phí tính một lần cho phép thử danh mục, bộ chọn và đối chứng ngẫu nhiên mà không cần chạy lại solver.

### Trở ngại hoặc khó khăn

- AUC cao làm tưởng W4 tốt; chỉ thấy vấn đề khi đo trực tiếp quãng đường.
- Lợi của κ = 0,1 trên val là nhiễu chọn, không lặp lại trên test.
- Tham số làm tròn khi ghi file khóa lệch giá trị lưới một ULP, gây 3/2.000 lần giải khác ma trận.

### Bài học

- Với thủ tục ghép tham lam, đánh giá trực tiếp bằng tổng quãng đường D (do D phụ thuộc tổng savings của toàn bộ phép ghép, không chỉ AUC gộp hay riêng precision).
- Tín hiệu yếu trên val (p ≈ 0,07, không đơn điệu theo tham số) không đáng tin; cần test một lần để xác nhận.
- Ghi tham số dưới dạng chỉ số lưới, không dưới dạng số thực đã làm tròn.
