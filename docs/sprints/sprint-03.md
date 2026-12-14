# Sprint 3 — Học điểm cho Clarke–Wright (bản thu nhỏ)

## Trạng thái

Đang thực hiện (bắt đầu 14-12-2026). Mốc: buổi báo cáo môn, dự kiến khoảng 22–23/12/2026.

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

- [ ] 800 instance sinh tái lập được từ seed; nhãn PyVRP cho cả ba tập.
- [ ] `cw-scores` có test, cho cùng kết quả với `cw` khi điểm bằng savings gốc.
- [ ] W2 và W4 được chọn chỉ dựa trên tập huấn luyện và kiểm định.
- [ ] Bảng kết quả trên tập kiểm tra sinh được commit ở `experiments/results/` theo quy ước của `data/README.md`, ghi rõ đây là kết quả sơ bộ, quy mô thu nhỏ.
