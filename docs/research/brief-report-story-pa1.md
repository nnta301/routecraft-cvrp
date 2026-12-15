# Brief: phản biện câu chuyện kết quả PA1 thu nhỏ trước buổi báo cáo môn

Ngày 2026-12-15. Người đọc: một người suy luận độc lập, chỉ đọc brief này, không chạy gì. Ghi kết quả ra `docs/research/report-story-pa1.md` (tiếng Việt, tối đa khoảng 2 trang).

## 1. Bối cảnh

- Đề tài: CVRP một depot, dưới 100 khách, khoảng cách EUC_2D làm tròn từng cạnh, không ấn định trước số xe. Heuristic dựng nghiệm Clarke–Wright (CW) parallel.
- PA1 (đã được giảng viên duyệt): giữ CW parallel, chỉ thay điểm xếp thứ tự ghép. Các biến thể:
  - W0: savings gốc s0 = d0i + d0j − dij.
  - W1: savings có tham số d0i + d0j − λ·dij + μ·|d0i − d0j| + ν·(qi + qj)/q̄. W1-grid chạy cả lưới 8.820 bộ (λ 0,1–2; μ, ν 0–2; bước 0,1) và lấy tốt nhất theo từng instance, đóng vai oracle.
  - W2: một bộ (λ, μ, ν) chung, tune bằng random search trên tập huấn luyện. Kết quả: (1,169; 0,165; 1,141).
  - W4: gradient boosting nông (sklearn) học xác suất cạnh p từ nhãn PyVRP, dùng 14 đặc trưng cặp không thứ nguyên. Dạng điểm chọn trên tập kiểm định: s0/d̄ + 0,1·p.
- Giao thức chốt trước (`docs/experiment-protocol.md`):
  - Tiêu chí chính: W4 so với W2 trên A ∪ B ∪ P có trung vị Δ ≤ −0,5%, Holm p < 0,05, thắng ≥ 60% số instance không hòa.
  - Tiêu chí 2: W4 so với W1-grid cùng ngân sách thời gian không quá +0,2%. Nếu không đạt thì kết luận "với dưới 100 khách, chạy cả lưới là đủ".
  - Cổng 1, chỉ trên tập kiểm định sinh: W4 phải hơn W2 với trung vị cải thiện ≥ 0,3%. Nếu không, cho tối đa một vòng thử đặc trưng, rồi khóa mô hình và viết kết quả âm.
- Sprint 3 thu nhỏ vì còn khoảng một tuần tới buổi báo cáo môn (22–23/12):
  - 800 instance sinh kiểu X (n = 20–99, depot C/E/R, khách C/R/RC, nhiều kiểu nhu cầu), chia 500/100/200 thay vì khoảng 2.000/300/500.
  - Nhãn là tần suất cạnh qua 3 seed PyVRP ngắn (2 + 0,05·n giây mỗi seed). Tham chiếu tính gap là chi phí tốt nhất của PyVRP, không phải tối ưu.
  - Không chạy mô hình học trên A/B/P. Không local search.
- Các cấu hình (a), (c), (d) bên dưới được khai báo là "thăm dò sau Cổng 1" trong LOG trước khi chạy, kèm quy tắc chọn trên train/val. Test chạy một lần.

## 2. Số liệu đã có

### 2.1 Tập kiểm định (100 instance)

- **Cổng 1 không đạt.**
  - D/D_W0 trung bình: W2 0,9973; W4 0,9971.
  - W4 so với W2: trung vị Δ 0,000%, thắng/hòa/thua 48/6/46.
  - Oracle W1-grid: 0,9741.
- **Chẩn đoán**, thứ tự ghép đưa qua đúng đường file điểm của W4:
  - Sắp theo cạnh của nghiệm PyVRP tốt nhất cho đúng chi phí PyVRP trên 100/100 instance (bổ đề: cạnh của một nghiệm khả thi xếp trước hết thì CW cho D ≤ D(S)). Vậy đường ống đúng.
  - Kết quả theo precision@(n − m), tỉ lệ cạnh đúng trong số cạnh xếp đầu:

    | Thứ tự ghép | precision@(n − m) | D/D_W0 | D/D_PyVRP |
    |---|---|---|---|
    | freq + 0 | 0,95 | 0,960 | 1,011 |
    | freq + nhiễu σ = 0,1 | 0,945 | 0,970 | — |
    | freq + nhiễu σ = 0,2 | 0,90 | 1,027 | — |
    | freq + nhiễu σ = 0,3 | 0,74 | 1,41 | — |
    | W0 | 0,27 | 1 | 1,054 |
    | chỉ theo p | 0,58 | 1,158 | — |
    | theo −dij | 0,49 | 1,122 | — |
    | hai pha (p ≥ 0,8 theo p, còn lại theo s0) | — | 1,019 | — |

  - AUC của p: gộp 0,977; trung vị theo instance 0,976; trên cặp 10-NN 0,89. AUC của s0/d̄: 0,79 gộp, 0,61 trên 10-NN.
  - Đối chứng s0/d̄ + 0,1·u với u ngẫu nhiên đều cho 1,0077, trong khi W4 tốt nhất (s0/d̄ + 0,1·p) cho 0,9971.
  - Dương giả trong top của p nằm gần depot hơn cạnh đúng: min(d0)/d̄ là 0,94 so với 0,97.
- **(d) Danh mục tĩnh** k bộ, chọn tham lam trên train, luôn chứa W0:

  | k | R | đóng khoảng trống W2 → oracle | thắng/hòa/thua so với W2 |
  |---|---|---|---|
  | 3 | 0,9888 | 37% | 65/12/23 |
  | 10 | 0,9818 | 67% | 77/11/12 |
  | 128 | 0,9754 | 94% | — |

- **(a) Bộ chọn** kNN (k = 20, trên 64 bộ đầu của danh mục, 11 đặc trưng instance, chọn bằng CV 5 phần trên train):
  - top-1: 0,9940, trung vị hơn W2 0%;
  - top-3: 0,9890, ngang danh mục k = 3;
  - theo lớp sinh: 0,9983;
  - lấy bộ tốt nhất của instance train gần nhất: 1,0017; của instance ngẫu nhiên: 1,0077.
  - Trung bình R ở các điểm lưới lân cận ±0,1 quanh điểm oracle là 0,9938, tức kém oracle khoảng 2%: mặt đáp ứng rất gồ ghề.
- **(c) W2 + κ·d̄·p:** κ = 0,1 tốt nhất trên val (trung bình hơn W2 0,22%, Wilcoxon p = 0,071). Không đơn điệu theo κ: κ = 0,05 kém W2 0,08%.

### 2.2 Tập kiểm tra (200 instance, đánh giá một lần, cấu hình đã khóa)

Thời gian là trung vị, bản Release, không tính khởi động tiến trình. Thời gian của W4 gồm trích đặc trưng và suy luận trong Python.

| Phương pháp | Gap so với PyVRP | D/D_W0 | Trung vị Δ so với W2 | Thắng/hòa/thua so với W2 | Holm p | Thời gian |
|---|---|---|---|---|---|---|
| W0 | 5,24% | 1 | 0 | 73/43/84 | 1 | 0,16 ms |
| W2 | 5,11% | 0,9989 | — | — | — | 0,15 ms |
| W4 | 5,28% | 1,0006 | +0,10% | 88/5/107 | 1 | 8,6 ms |
| W2 + 0,1·p | 5,29% | 1,0008 | +0,13% | 84/5/111 | 1 | 8,9 ms |
| danh mục k = 3 | 4,09% | 0,9893 | −0,37% | 130/29/41 | 4e−14 | 0,47 ms |
| danh mục k = 10 | 3,49% | 0,9837 | −0,81% | 160/22/18 | 2e−26 | 1,6 ms |
| bộ chọn top-1 | 5,13% | 0,9992 | +0,01% | 72/27/101 | 1 | 1,2 ms |
| bộ chọn top-3 | 4,47% | 0,9930 | −0,13% | 118/37/45 | 2e−7 | 1,5 ms |
| oracle W1-grid | 2,85% | 0,9778 | −1,35% | 184/16/0 | 2e−31 | 671 ms |

- Danh mục k = 10 đóng 72% khoảng trống W2 → oracle.
- Tách nhóm: danh mục dẫn đầu ở mọi nhóm n, mọi kiểu depot, mọi kiểu khách. W2, W4 và W2 + κ·p kém đi ở depot lệch góc (E) và khách phân cụm (C).
- Đã đọc liên quan: Legrand et al. 2021 (MLP học điểm cạnh, sắp lại savings trong SubLists, bộ X, chỉ so với CW gốc, khoảng 1,5% sau 2-opt); Hamada & Kashima 2026 (điểm học + α·saving, bắt chước HGS rồi REINFORCE). Chưa kiểm chứng: Battarra, Golden & Vigo 2008 và Corominas et al. 2010 (tune CW theo instance); khung chọn thuật toán theo instance (Rice 1976, SATzilla, ISAC).

## 3. Câu hỏi

1. **Câu chuyện:** đề xuất mạch trình bày 12–15 phút cho buổi báo cáo môn. Mở đầu ra sao, kết quả chính là gì, kết thúc thế nào. Kết quả âm về điểm học và kết quả dương về danh mục nên đặt tỉ trọng thế nào, để vẫn trung thực với giao thức chốt trước (các cấu hình (a), (c), (d) là thăm dò sau Cổng 1).
2. **Tuyên bố:** liệt kê câu được nói và câu không được nói, kèm mức chắc chắn. Chú ý các điểm sau:
   - so sánh thời gian giữa W4 (Python) và danh mục (C++);
   - danh mục được chọn trên train cùng phân phối với test;
   - "may mắn theo điểm" của oracle;
   - tham chiếu PyVRP yếu;
   - quy mô thu nhỏ;
   - chỉ một họ mô hình (HGB) và một bộ đặc trưng;
   - κ chọn trên val rồi thất bại trên test.
3. **Mối đe dọa tính hợp lệ:** những gì một giảng viên khó tính sẽ hỏi. Với mỗi câu hỏi, cho câu trả lời ngắn dựa trên số liệu có sẵn, hoặc nói rõ là chưa trả lời được.
4. **Kiểm tra rẻ trước buổi báo cáo** (mỗi việc ≤ 2 giờ, không cần PyVRP mới): việc nào đáng làm nhất để câu chuyện chắc hơn? Xếp hạng tối đa 5 việc. Ví dụ để tham khảo, không bắt buộc:
   - danh mục chọn trên train áp dụng lên A/B/P (ngoài miền, chỉ mô tả);
   - đường cong k theo thời gian;
   - hình cho một instance.
5. **Liên hệ tài liệu:** nên nói gì về tính mới so với Legrand 2021, Hamada & Kashima 2026 và các công trình tune CW theo instance, để không phóng đại.
6. **Dàn ý slide:** 10–14 slide, mỗi slide một dòng nội dung chính, kèm hình hoặc bảng cần có.

Không viết code, không đề xuất chạy PyVRP mới. Đánh dấu [CKC] cho mọi khẳng định về tài liệu chưa kiểm chứng.
