# Brief: hướng đi cho tuần cuối trước buổi báo cáo (PA1 thu nhỏ)

Ngày 2026-12-14. Tài liệu tự đủ để suy luận; không cần chạy gì. Kết quả ghi vào `docs/research/next-direction-pa1.md`.

## 1. Bối cảnh
- Bài toán: CVRP một depot, 20–99 khách, EUC_2D làm tròn từng cạnh, không ấn định số xe. Đề tài: Clarke–Wright (CW) parallel với điểm học được; PA1 là đánh giá có kiểm soát, không tuyên bố ý tưởng mới (xem `docs/experiment-protocol.md`, `docs/research/novelty-review-learned-cw.md`, `docs/research/lit-learned-savings.md`).
- CW trong dự án: ứng viên là cặp khách (i < j) có savings s0 = d0i + d0j − dij > 0; sắp theo điểm giảm dần (hòa theo (i, j)), một lượt ghép: chỉ ghép khi i, j là đầu mút của hai tuyến khác nhau và tổng tải ≤ Q. Điểm chỉ quyết định thứ tự.
- Giảng viên đã duyệt hướng. Còn khoảng 7 ngày tới buổi báo cáo môn (khoảng 22–23/12/2026); cần 2 ngày cuối để viết báo cáo/slide. Máy: 6 tiến trình CPU song song; CW chạy khoảng 0,15 ms/instance (W1-grid 8.820 bộ khoảng 0,7 s/instance); PyVRP gán nhãn 800 instance mất khoảng 67 phút.

## 2. Dữ liệu sinh (bản thu nhỏ)
- Kiểu X: depot tâm/góc/ngẫu nhiên; khách ngẫu nhiên/cụm/lai; 5 kiểu demand; Q = ceil(r·Σq/n), r ~ U[3, 15]. 500 huấn luyện, 100 kiểm định, 200 kiểm tra.
- Nhãn: PyVRP, đội xe không giới hạn, 3 seed, 2 + 0,05·n giây; nhãn mềm freq = tỉ lệ seed có cạnh (i, j); tỉ lệ dương (freq ≥ 0,5) khoảng 2,5–3,5% số cặp khách. Trung vị độ lệch chi phí giữa 3 seed là 0%.

## 3. Kết quả (mục tiêu: trung bình D/D_W0 trên tập, thấp hơn là tốt hơn)
| Phương pháp | Val | Test | Ghi chú |
|---|---:|---:|---|
| W0 (savings gốc) | 1,0000 | 1,0000 | |
| W2: một bộ (λ, μ, ν) chung cho W1 = d0i + d0j − λdij + μ\|d0i − d0j\| + ν(qi + qj)/q̄, random search trên tập huấn luyện | 0,9973 | 0,9989 | (1,169; 0,165; 1,141); trung vị Δ so với W0 = 0%; thắng/hòa/thua val 44/13/43 |
| W1-grid: chọn bộ tốt nhất theo TỪNG instance (oracle, 8.820 bộ) | 0,974 | 0,978 | không phải phương pháp hợp lệ, chỉ là cận trên của họ W1 |
| W4, chỉ theo p (xác suất cạnh học được) | 1,12–1,16 | | thua 98/100 |
| W4, tốt nhất: s0/dbar + 0,1·p (classifier depth 3) | 0,9971 | chưa chạy | trung vị cải thiện 0,06%, thắng/hòa/thua 52/3/45 |
| W4, SubLists l = 10 | 0,9996 | | |
| W4, hybrid s0·(1 + a·p), tốt nhất a = 0,1 | 0,9984 | | |
| W4, prune (đẩy cặp p < t xuống cuối) | ≥ 1,008 | | |

- Mô hình: HistGradientBoosting của scikit-learn, đặc trưng không thứ nguyên theo cặp (min/max d0/dbar, dij/dbar, s0/dbar, |d0i − d0j|/dbar, góc i–depot–j, (qi + qj)/Q, min/max q/Q, hạng láng giềng chia n, n, Σq/Q, khoảng cách depot tới trọng tâm/dbar). AUC trên tập kiểm định 0,977. Quan trọng nhất theo permutation: hạng láng giềng (rất trội), góc, n.
- Báo cáo của bước huấn luyện nói rằng sắp CW theo đúng freq thật (oracle nhãn) tái tạo được lời giải của PyVRP. Chưa kiểm chứng độc lập; cần xem như giả thuyết.
- Cổng 1 của giao thức: W4 phải hơn W2 với trung vị ≥ 0,3% trên tập kiểm định; nếu không, tối đa một tuần thử đặc trưng rồi khóa mô hình và viết kết quả âm.

## 4. Câu hỏi
1. Vì sao AUC cao nhưng thứ tự ghép theo p lại kém? Cơ chế nào (lỗi ở phần đầu danh sách, cạnh nội tuyến và cạnh nối depot, bản chất tham lam một lượt của CW, sai lệch giữa nhãn "cạnh có trong lời giải" và "nên ghép sớm")? Cách kiểm nhanh nào (dưới 1 giờ) để xác nhận hoặc bác bỏ?
2. Với khoảng 5 ngày làm việc, hướng nào có xác suất cao nhất cho kết quả dương, đo được trên tập sinh, mà không vi phạm giao thức (không chạm A/B/P)? Xếp hạng các ứng viên, mỗi cái có chi phí (giờ), rủi ro và tiêu chí dừng. Gợi ý để đánh giá (không bắt buộc chọn):
   a. Học chọn tham số theo instance: dự đoán (λ, μ, ν) từ đặc trưng instance (hồi quy/kNN/phân loại vào một tập nhỏ bộ tham số) để tiến gần oracle W1-grid 0,974. Nhãn có sẵn bằng cách chạy lưới trên tập huấn luyện.
   b. Mục tiêu học khác cho điểm cặp: learning-to-rank theo thứ tự ghép, bắt chước thứ tự của oracle freq, hoặc nhãn theo "cặp được ghép trong quỹ đạo CW tốt".
   c. Dùng p như một đặc trưng thêm vào W1 (ví dụ thêm hạng tử κ·p vào công thức W1) rồi tune theo từng instance hoặc theo lớp instance.
   d. Chọn top-k bộ tham số dự đoán rồi chạy k lần CW lấy tốt nhất (portfolio nhỏ, chi phí thời gian rõ ràng), so với W1-grid cùng ngân sách thời gian (tiêu chí 2 của giao thức).
3. Hướng nào trong đó trùng với công trình đã có (tự đánh giá mức độ chắc chắn; đánh dấu điểm cần kiểm chứng)? Có tuyên bố trung thực nào được phép trong báo cáo môn?
4. Nếu không còn kết quả dương, nên trình bày kết quả âm thế nào cho có giá trị (phân tích cơ chế, cận trên oracle, khoảng cách W2 → W1-grid)?
5. Đề xuất kế hoạch 5 ngày cụ thể: các bước, thí nghiệm, điểm dừng/đi tiếp, và bảng/hình nên có trong báo cáo.

## 5. Yêu cầu đầu ra
- Tiếng Việt, tối đa khoảng 1.200 từ, có mục: Chẩn đoán; Xếp hạng hướng đi; Rủi ro về tính mới; Kế hoạch 5 ngày; Cách trình bày nếu kết quả âm.
- Mọi khẳng định không suy ra được từ brief thì đánh dấu [CKC] (cần kiểm chứng).
