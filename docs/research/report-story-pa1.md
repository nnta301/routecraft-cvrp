# Phản biện câu chuyện kết quả PA1 thu nhỏ trước buổi báo cáo môn

Ngày 2026-12-15. Trả lời mục 3 của `brief-report-story-pa1.md`, chỉ suy luận trên số liệu trong brief. Ký hiệu: [CKC] là khẳng định về tài liệu chưa kiểm chứng; mức chắc chắn C = cao, TB = trung bình, T = thấp.

## 1. Mạch câu chuyện (12–15 phút)

**Thông điệp một câu:** điểm cạnh học được phân biệt cạnh tốt rất giỏi nhưng không làm Clarke–Wright tốt hơn savings đã tune; chẩn đoán cho thấy vì sao; thăm dò sau đó cho thấy với CW rẻ thì "đo" (chạy vài bộ tham số, lấy nghiệm tốt nhất) hơn "đoán" (dự đoán bộ tham số).

- **Mở đầu, 2 phút, bằng nghịch lý:** AUC của p là 0,977 nhưng CW không tốt hơn. Nêu ngay:
  - câu hỏi chốt trước: W4 có hơn W2 không;
  - tiêu chí và Cổng 1;
  - các điểm thu nhỏ: chia 500/100/200, nhãn 3 seed PyVRP ngắn, không chạy A/B/P, không local search.

  Nói thu nhỏ ngay từ đầu, không dồn xuống cuối.
- **Kết quả chính đã chốt trước, 4 phút:**
  - Cổng 1 không đạt (val: trung vị Δ 0,000%, 48/6/46), mô hình khóa theo giao thức.
  - Test chạy một lần xác nhận: W4 không hơn W2 (+0,10%, 88/5/107, Holm p = 1). W2 + 0,1·p cũng vậy.
  - Kết luận dự phòng của tiêu chí 2 ("dưới 100 khách, chạy cả lưới là đủ") gần như chắc được kích hoạt: lưới cho gap 2,85%, W4 cho 5,28%.
- **Chẩn đoán, 3–4 phút:**
  - Đường ống đúng (bổ đề, 100/100).
  - Muốn hơn W0 thì precision@(n − m) phải khoảng 0,9 trở lên, p chỉ đạt 0,58.
  - Quyết định khó nằm ở cặp lân cận: AUC trên 10-NN chỉ 0,89.
  - Dương giả nằm gần depot.
  - Bài học: với CW, cái cần là thứ hạng đúng ở đầu danh sách, AUC gộp không nói lên điều đó.
- **Thăm dò sau Cổng 1, 3 phút, mở bằng một slide ranh giới:**
  - Khoảng trống tới oracle lớn nhưng mặt đáp ứng gồ ghề. Đoán trúng điểm oracle với sai số ±0,1 chỉ thu khoảng 15% khoảng trống (val: (0,9973 − 0,9938)/(0,9973 − 0,9741)).
  - Vì vậy bộ chọn top-1 chỉ ngang W2, còn danh mục tĩnh k = 10 đóng 72% khoảng trống trên test với 1,6 ms.
  - Nói rõ: cấu hình được khai báo trong LOG trước khi chạy, test chạy một lần, nằm ngoài giao thức gốc.
- **Kết, 1–2 phút:** ba điều rút ra, những gì không tuyên bố, bước tiếp. Ba điều rút ra:
  - thứ hạng ở đầu danh sách quan trọng hơn AUC;
  - tune theo instance khó đoán từ đặc trưng;
  - danh mục nhỏ là baseline rẻ mà mọi phương pháp học cho CW nên so.

**Tỉ trọng:** khoảng 60% cho kết quả âm chốt trước và chẩn đoán, 25% cho thăm dò, 15% cho giới hạn và tài liệu. Tiêu đề và slide kết luận đặt kết quả âm lên trước; danh mục là "phát hiện thăm dò", không phải "phương pháp đề xuất". Cách này trung thực với giao thức mà vẫn không giấu kết quả dương.

## 2. Tuyên bố

**Được nói**

| # | Câu | Mức | Điều kiện |
|---|---|---|---|
| 1 | Trên 200 instance test sinh kiểu X (n 20–99), W4 không tốt hơn W2. | C | Không nói "kém hơn": 88/107 chưa đủ (kiểm định dấu hai phía, ước tính tay p ≈ 0,2). |
| 2 | Cổng 1 không đạt; mô hình đã khóa; tiêu chí chính trên A ∪ B ∪ P chưa chạy. | C | |
| 3 | Đường ống điểm đúng: sắp theo cạnh nghiệm PyVRP cho lại đúng chi phí PyVRP trên 100/100 instance val. | C | |
| 4 | Khi sắp thuần theo điểm, cần precision@(n − m) khoảng ≥ 0,9 mới hơn W0; p đạt 0,58. | TB | Chỉ một tập val. Nhiễu ngẫu nhiên khác lỗi có cấu trúc của mô hình, nên ngưỡng chỉ là chỉ dấu. |
| 5 | AUC gộp cao phần lớn nhờ cặp xa dễ phân biệt; trên cặp 10-NN chỉ 0,89. | TB–C | |
| 6 | Một bộ tham số chung (W2) gần như không hơn W0 (0,9989; 84 thắng, 73 thua). | C | |
| 7 | Lợi ích của việc chọn một bộ riêng cho từng instance phần lớn không đoán được từ đặc trưng, chỉ lấy được bằng cách chạy nhiều bộ. | TB | Số lân cận ±0,1 mới đo trên val. Bộ của instance train gần nhất (1,0017) còn kém W0. |
| 8 | (Thăm dò, test một lần) Danh mục tĩnh k = 10: D/D_W0 0,9837, trung vị −0,81% so với W2, 160/22/18, Holm p ≈ 2e−26, đóng 72% khoảng trống W2 → oracle. | C, trong phân phối sinh | Luôn kèm nhãn "thăm dò sau Cổng 1". Nếu áp ngưỡng của tiêu chí chính để mô tả thì k = 10 vượt cả ba, k = 3 thì không (−0,37%). |
| 9 | Bộ chọn kNN top-1 không hơn W2 (+0,01%). | C | |
| 10 | Trong cùng cài đặt C++, danh mục k = 10 tốn khoảng 10 lần một lần CW, lưới đầy đủ khoảng 4.000 lần. | C | |
| 11 | Gap so với PyVRP là cận dưới của gap so với tối ưu. | C | Vì tối ưu ≤ chi phí PyVRP. |
| 12 | κ = 0,1 chọn trên val không lặp lại trên test. | C | Tín hiệu val vốn yếu: p = 0,071, không đơn điệu theo κ. |

**Không được nói**

| Câu | Lý do |
|---|---|
| "Học điểm cạnh không giúp được CW." | Chỉ một họ mô hình (HGB), một bộ 14 đặc trưng, nhãn 3 seed ngắn, hai dạng ghép điểm, không local search, một phân phối. Chỉ được nói "cấu hình này không hơn W2". |
| "W4 chậm hơn danh mục 5 lần." | 8,6 ms gồm trích đặc trưng và suy luận bằng Python, còn danh mục chạy C++. Kết luận cũng không cần đến thời gian: về chất lượng, W4 đã không hơn W2. |
| "Danh mục là phương pháp mới, đã được xác nhận, dùng tốt cho bộ chuẩn." | Đây là thăm dò sau Cổng 1, chọn trên train cùng phân phối với test. Chạy CW với nhiều bộ tham số là ý tưởng đã có [CKC]. |
| "Danh mục thắng vì chọn đúng tham số." | Chưa so với k bộ ngẫu nhiên; có thể chỉ là hiệu ứng chạy nhiều lần. |
| "Gap 2,85% hay 3,49% so với tối ưu." | Tham chiếu là PyVRP chạy ngắn. |
| "Oracle không đạt được; còn 28% khoảng trống có thể học thêm." | Lưới chạy được thật (671 ms). Phần còn lại chủ yếu là may mắn theo điểm, không phải mục tiêu học. |
| "Kết quả giữ nguyên sau 2-opt", "đúng cho mọi n < 100". | Không có local search; chỉ 800 instance sinh, quy mô thu nhỏ. |
| "Tiêu chí 2 đã được kiểm định đầy đủ." | Lưới đầy đủ (671 ms) không cùng ngân sách với W4. Tập con cùng ngân sách chưa được định nghĩa độc lập với cấu hình thăm dò (xem kiểm tra 1). |

## 3. Mối đe dọa tính hợp lệ

1. *Tiêu chí chính trên A ∪ B ∪ P đâu?*
   - Chưa chạy vì thu nhỏ.
   - Cổng 1 không đạt nên theo giao thức dừng ở kết quả âm; không tuyên bố gì về A/B/P.
2. *Trượt cổng rồi mới đi tìm cái thắng?*
   - (a), (c), (d) được khai báo trong LOG trước khi chạy, kèm quy tắc chọn trên train/val.
   - Test chạy một lần; Holm trên các so sánh với W2.
   - Phải nói đúng theo LOG là vòng thử đặc trưng cho phép sau Cổng 1 đã dùng hay chưa.
3. *Nhãn 3 seed ngắn quá yếu?*
   - Nhãn không phải nút thắt: sắp theo freq đạt precision 0,95 và D/D_W0 0,960, còn p chỉ 0,58.
   - Nhãn tốt hơn có làm p tốt hơn không thì chưa trả lời được.
4. *Mô hình hay đặc trưng khác thì sao?*
   - Chưa trả lời được.
   - Chỉ nêu được thanh chắn: sắp thuần theo điểm cần precision khoảng 0,9 trở lên (σ = 0,2 cho precision 0,90 đã kém W0, 1,027).
5. *AUC 0,977 mà vô dụng, có lỗi không?*
   - Kiểm bổ đề 100/100 cho thấy đường ống đúng.
   - Đối chứng u ngẫu nhiên (1,0077 so với 0,9971) cho thấy p có tín hiệu, nhưng không hơn những gì W2 đã có.
   - AUC gộp bị thổi phồng bởi cặp xa dễ.
6. *Danh mục chỉ là chạy nhiều lần? So với W2 là không cùng thời gian.*
   - Đúng là k = 10 tốn khoảng 10 lần. Phép so cùng ngân sách và đối chứng k bộ ngẫu nhiên chưa có (kiểm tra 1).
   - Bằng chứng gián tiếp: chạy một bộ "đoán" đều kém W0 (bộ của instance gần nhất 1,0017, bộ ngẫu nhiên 1,0077). Vậy lợi ích đến từ việc lấy nghiệm tốt nhất trên nhiều bộ.
   - So với lưới đầy đủ, danh mục rẻ hơn khoảng 400 lần và giữ 72% lợi ích.
7. *Danh mục chọn trên train cùng phân phối với test?*
   - Đúng; chỉ tuyên bố trong phân phối sinh.
   - A/B/P chỉ mô tả (kiểm tra 3).
8. *Tham chiếu PyVRP yếu?*
   - Mọi kết luận dùng tỉ số tương đối (D/D_W0, Δ so với W2), không phụ thuộc tham chiếu.
   - Gap báo cáo là cận dưới của gap thật.
9. *Quy mô thu nhỏ, 200 instance test có đủ?*
   - Đủ cho hiệu ứng lớn của danh mục, và để thấy W4 xa ngưỡng −0,5% (trung vị +0,10%). Khoảng tin cậy bootstrap (kiểm tra 2) sẽ xác nhận.
   - Không đủ cho phân tích nhóm; tách nhóm (E, C) chỉ là mô tả.
10. *κ chọn trên val rồi trượt trên test, vậy val có đáng tin, kể cả cho danh mục?* Độ mạnh tín hiệu khác nhau:
    - κ chỉ hơn W2 0,22%, p = 0,071, không đơn điệu.
    - Danh mục k = 10 thắng 77/11/12 trên val, lặp lại 160/22/18 trên test, và đóng khoảng trống 67% rồi 72%.
11. *Không local search thì có ý nghĩa thực tế không?*
    - Chưa trả lời được; khác biệt ở bước dựng nghiệm có thể co lại sau 2-opt.
    - 2-opt là bước tiếp theo của đề tài.
12. *"Oracle" có công bằng?*
    - Lưới chạy được thật (671 ms).
    - Nó là cận trên của mọi cách chọn một bộ hay một tập con của lưới, không phải tối ưu của CVRP.

## 4. Kiểm tra rẻ trước buổi báo cáo (xếp hạng)

Cả năm việc chỉ dùng ma trận chi phí lưới và CW C++ đã có, không cần PyVRP mới. Không đổi cấu hình đã khóa; kết quả trên test chỉ mang tính mô tả.

1. **Đối chứng k bộ ngẫu nhiên và đường cong k–chất lượng–thời gian** (khoảng 1 giờ):
   - Cách làm: với k = 1…128, lấy nhiều tập con ngẫu nhiên có chứa W0, so với danh mục tham lam. Báo trên val; test chỉ để mô tả.
   - Việc này trả lời câu "chọn hay chỉ chạy nhiều lần".
   - Nó cũng cho phép đánh giá tiêu chí 2 cùng ngân sách mà không dựa vào cấu hình thăm dò: lấy k tương ứng 8,6 ms, và cả ngân sách nhỏ hơn nếu W4 được viết bằng C++.
2. **Khoảng tin cậy bootstrap theo instance** (khoảng 30 phút):
   - Cho trung vị Δ và trung bình D/D_W0 của mọi dòng test, cộng kiểm định dấu hai phía W4–W2.
   - Để nói "W4 không hơn W2, ngưỡng −0,5% nằm ngoài khoảng tin cậy" thay vì chỉ "p = 1".
3. **Danh mục chọn trên train áp lên A/B/P** (1–2 giờ):
   - So với BKS đã công bố, nếu repo có sẵn.
   - Ghi rõ là ngoài miền, chỉ mô tả, không phải tiêu chí chính.
4. **Mặt đáp ứng trên test** (khoảng 1 giờ):
   - Lặp phép đo lân cận ±0,1 trên test.
   - Vẽ bản đồ nhiệt R theo (λ, μ) ở ν cố định cho 1–2 instance (một depot E, khách C). Biến nhận xét "gồ ghề" thành hình.
5. **Hình một instance và thành phần danh mục** (khoảng 1 giờ):
   - Tuyến của W0, W2, W4 và danh mục, đánh dấu dương giả của p gần depot.
   - Bảng 10 bộ (λ, μ, ν) và tần suất mỗi bộ cho nghiệm tốt nhất trên test.

## 5. Liên hệ tài liệu và tính mới

- **Legrand et al. 2021:** gần nhất về ý "điểm cạnh học được sắp lại savings".
  - Khác biệt: họ so với CW gốc, có 2-opt, dùng MLP và sắp lại trong SubLists. Chúng tôi so với savings đã tune, không local search, dùng HGB và cộng điểm.
  - Số của chúng tôi: so với W0, W4 hơn 0,29% trên val và kém 0,06% trên test.
  - Nên nói: kết quả không mâu thuẫn với họ, chỉ bổ sung rằng so với savings đã tune, điểm học trong cấu hình của chúng tôi không thêm gì. Không nói đã tái lập hay bác bỏ.
- **Hamada & Kashima 2026:**
  - W4 tương tự giai đoạn bắt chước của họ (điểm học + α·saving) nhưng không có REINFORCE.
  - Chẩn đoán "AUC cao nhưng thứ hạng ở đầu danh sách sai" phù hợp với động cơ tối ưu thẳng kết quả CW. Nhưng chúng tôi không thử RL, nên không nói "giải thích được vì sao họ cần RL".
- **Tune CW theo instance:**
  - Dạng ba tham số (λ, μ, ν) và việc tune theo instance đã có ở Battarra, Golden & Vigo 2008 (thuật toán di truyền) và Corominas et al. 2010 [CKC].
  - Savings tham số hóa còn sớm hơn: Gaskell 1967, Yellow 1970, Paessens 1988 [CKC].
  - Danh mục và bộ chọn nằm trong khung chọn thuật toán theo instance (Rice 1976, SATzilla, ISAC) [CKC].
  - CW ngẫu nhiên có thiên lệch, chạy nhiều lần (Juan et al., khoảng 2010) [CKC], rất gần cách hiểu "chạy nhiều lần".
- **Câu an toàn:** không tuyên bố mới về W1, W2, danh mục hay bộ chọn. Đóng góp khiêm tốn gồm hai điểm:
  - (i) kết quả âm chốt trước, có chẩn đoán định lượng: ngưỡng precision, AUC trên cặp lân cận, dương giả gần depot;
  - (ii) đo trên một phân phối sinh rằng lợi ích tune theo instance khó đoán từ đặc trưng nhưng lấy được phần lớn bằng một danh mục nhỏ.

  Phải đối chiếu (ii) với các bài [CKC] trước khi gọi là mới.

## 6. Dàn ý slide (13 slide)

| # | Nội dung chính | Hình/bảng |
|---|---|---|
| 1 | Tiêu đề và thông điệp một câu | — |
| 2 | CVRP và CW parallel: thứ tự ghép quyết định nghiệm | Minh họa CW trên một instance nhỏ |
| 3 | PA1 chỉ thay điểm ghép: W0, W1-grid, W2, W4 | Bảng công thức |
| 4 | Giao thức chốt trước và phần thu nhỏ: làm gì, bỏ gì | Bảng hai cột |
| 5 | Cổng 1 trên val không đạt | Bảng W2/W4/oracle, 48/6/46 |
| 6 | Test đã khóa: W4 không hơn W2; tiêu chí 2 gần như chắc không đạt | Bảng W0, W2, W4, W2 + 0,1·p, oracle, kèm khoảng tin cậy (kiểm tra 2) |
| 7 | Đường ống đúng: bổ đề và kiểm 100/100 | Sơ đồ đường ống |
| 8 | Ngưỡng precision@(n − m): cần khoảng 0,9, p đạt 0,58 | Biểu đồ precision theo D/D_W0 từ bảng chẩn đoán |
| 9 | AUC gộp 0,977 so với 0,89 trên 10-NN; dương giả gần depot; đối chứng ngẫu nhiên | Hình một instance (kiểm tra 5) |
| 10 | Ranh giới thăm dò; mặt đáp ứng gồ ghề: đoán trúng ±0,1 chỉ thu khoảng 15% khoảng trống | Bản đồ nhiệt (kiểm tra 4) |
| 11 | Đoán và đo: bộ chọn thất bại, danh mục tĩnh thành công (val) | Bảng (a) và (d) |
| 12 | Danh mục trên test: k = 10 đóng 72% với 1,6 ms, dẫn ở mọi nhóm | Bảng test và đường cong k–thời gian có k ngẫu nhiên (kiểm tra 1) |
| 13 | Được nói, không được nói, liên hệ tài liệu, bước tiếp (2-opt, A/B/P) | Danh sách |
