# Ghi chú thuyết trình cho bộ slide báo cáo Project 1 (Phương án 1 — PA1)

- **Hai kịch bản thời lượng:**
  - **Bản rút gọn cho buổi bảo vệ 15 phút (`07:30–07:45`, 04/01/2027):** trình bày slide **`6:30`** + demo live CLI **`2:30`** + hỏi đáp **`6:00`**.
  - **Bản đầy đủ (tham khảo chi tiết từng slide 1–13):** **14 phút 00 giây**.
- **Thông điệp cốt lõi một câu:** điểm cạnh học máy phân biệt cạnh tốt rất chính xác nhưng không giúp Clarke–Wright tốt hơn savings đã tune; chẩn đoán định lượng chỉ rõ nguyên nhân; và phân tích thăm dò sau Cổng 1 cho thấy với một thủ tục rẻ như CW, "đo" bằng một danh mục tĩnh nhỏ hiệu quả hơn "đoán" cấu hình từ đặc trưng.

## Kịch bản rút gọn 6 phút 30 giây (khuyên dùng cho buổi bảo vệ 15 phút)

| Khối slide | Thời lượng | Mốc tích lũy | Trọng tâm cần nói |
|---|---:|---:|---|
| Slide 1–4 (Mở bài & Giao thức) | `1:30` | `1:30` | Giới thiệu PA1 (học điểm ghép cho CW), 4 biến thể `W0 / W1-grid / W2 / W4`, nghịch lý AUC `0.977`, nêu rõ quy mô thu nhỏ (`500/100/200`, chưa 2-opt) và Cổng 1 (`0.3%`). |
| Slide 5–6 (Kết quả âm chốt trước) | `1:15` | `2:45` | Cổng 1 FAIL (`0.000%`, `48/6/46`); chạy 1 lần trên `test` xác nhận W4 không hơn W2 (`+0.104%`, ngưỡng `-0.5%` ngoài CI 95%). |
| Slide 7–9 (Chẩn đoán định lượng) | `1:45` | `4:30` | Bổ đề `best_edges` khớp `100/100` (loại lỗi kỹ thuật); ở `σ = 0.2`, cả prec (`TV 0.950 / TB 0.900`) lẫn `D/D_W0` (`TV 0.981 / TB 1.027`) đều lệch đuôi xấu; giữa các họ điểm, precision không đủ (W0 `0.274` thắng xa `p_only` `0.581`); AUC tụt `0.977 → 0.891` trên 10-NN, dương giả có xu hướng gần kho hơn một chút (`p` có tín hiệu phân loại cạnh nhưng lợi ích CW không lặp lại trên `test`; hình `G-test-0094` chỉ là minh họa hậu đánh giá). |
| Slide 10–12 (Thăm dò sau Cổng 1) | `1:15` | `5:45` | Tách rõ ranh giới thăm dò (`LOG.md` 15/12; nền W2/oracle ghi 14/12); mặt đáp ứng gồ ghề (`±0.1` chỉ giữ `15–16%`) nên "đoán" (`selector top-1`) thua; "đo" bằng danh mục `k = 10` (`1.56 ms`) đóng `71.8%` khoảng trống (`48.5%` từ chạy 10 bộ ngẫu nhiên + `23.3` điểm % nhờ chọn tham lam), cùng chiều trên A/B/P (`3.00%`). |
| Slide 13 (Kết luận & Bước tiếp) | `0:45` | `6:30` | Nhấn 3 khẳng định + 4 ranh giới không nói quá; bước tiếp: 2-opt/relocate + mở rộng dữ liệu. Chuyển thẳng sang **Demo live (`2:30`)**: chạy `python experiments/demo_defense.py` (minh họa `A-n32-k5` và `P-n50-k8`: `W0 = W2 = 650 → Port k=10 = 644` vs `Oracle = 641`, `-0.92%` sát trung vị `-1.13%`, `9` tuyến so với BKS `8` tuyến; nhắc rõ W4 không chạy trên A/B/P do dừng ở Cổng 1). |

---

## Phần 1: Lời nói chi tiết từng slide (bản đầy đủ 14 phút — tham khảo)

- Phân bổ bản đầy đủ: mở đầu và giao thức `3:30`, kết quả âm chốt trước và chẩn đoán `6:00`, thăm dò sau Cổng 1 `3:15`, kết luận và giới hạn `1:15`.

### Slide 1: Học điểm ghép cho Clarke–Wright trong CVRP: kết quả âm và một baseline rẻ

- **Thời lượng gợi ý:** 0:40 (tổng tích lũy: 0:40)
- **Lời nói gợi ý:**
  - Chào thầy cô và mọi người; hôm nay em trình bày báo cáo PA1 ở quy mô thu nhỏ về việc học điểm ghép cho thuật toán Clarke–Wright trong CVRP.
  - Em đặt kết quả âm lên ngay từ tiêu đề: bộ phân loại cạnh phân biệt cạnh tốt rất chính xác, nhưng khi đưa vào Clarke–Wright thì không giúp quãng đường ngắn hơn savings đã tune.
  - Phần chẩn đoán giải thích rõ vì sao, và phân tích thăm dò sau đó chỉ ra rằng với thủ tục rẻ như Clarke–Wright, "đo" trên một danh mục tĩnh nhỏ hiệu quả hơn "đoán" cấu hình từ đặc trưng.
- **Con số cần đọc đúng:** Không có số liệu thực nghiệm trên trang tiêu đề (chỉ nêu đúng phạm vi Phương án 1 — PA1 quy mô thu nhỏ, mốc 01/2027).
- **Câu chuyển slide:** Trước khi vào kết quả, em xin nhắc nhanh cơ chế của Clarke–Wright song song để thấy vì sao chỉ đổi thứ tự ghép đã đổi hẳn nghiệm.

### Slide 2: CVRP và Clarke–Wright song song: thứ tự ghép quyết định nghiệm

- **Thời lượng gợi ý:** 0:50 (tổng tích lũy: 1:30)
- **Lời nói gợi ý:**
  - Em xét bài toán CVRP cơ sở: một kho duy nhất, n khách có nhu cầu q_i, sức chứa xe Q không giới hạn số xe, và khoảng cách EUC_2D làm tròn nguyên từng cạnh.
  - Nhìn sơ đồ bên phải: Clarke–Wright song song bắt đầu từ n tuyến sao rời nhau, tính savings cho mọi cặp khách hàng rồi duyệt đúng một lượt để ghép hai đầu mút khác tuyến khi tổng tải không vượt Q.
  - Vì tổng quãng đường bằng chi phí tuyến sao trừ tổng savings của các phép ghép được chọn và thuật toán không hoàn tác, chỉ cần đổi thứ tự duyệt cặp là nghiệm cuối đã khác hẳn.
- **Con số cần đọc đúng:** Kho đánh số `0`, ví dụ minh họa `Q = 10` và `q_i ≤ 4`, duyệt `1` lượt không hoàn tác.
- **Câu chuyển slide:** Trên đúng bộ khung C++ này, trong PA1 em chỉ thay duy nhất hàm điểm dùng để sắp thứ tự cặp ứng viên.

### Slide 3: PA1 chỉ thay hàm điểm ghép: W0, W1-grid, W2 và W4

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 2:30)
- **Lời nói gợi ý:**
  - Cả bốn phương pháp trên bảng đều chạy chung một cài đặt Clarke–Wright C++, chỉ khác nhau ở công thức sắp thứ tự cặp.
  - W0 là savings cổ điển không tham số, còn W1-grid quét 8,820 bộ tham số theo từng bài để làm cận trên oracle đo dư địa, không phải thuật toán chạy một lượt.
  - W2 là đường cơ sở thực tế gồm một bộ tham số chung duy nhất tìm trên tập train; còn W4 dùng mô hình gradient boosting từ 14 đặc trưng cạnh để dự đoán xác suất p rồi cộng vào savings chuẩn hóa.
  - Nghịch lý mở đầu nằm ở khung đỏ cuối slide: bộ phân loại đạt AUC gộp 0.977 trên tập val, nên câu hỏi chốt trước là liệu W4 có rút ngắn quãng đường hơn W2 hay không.
- **Con số cần đọc đúng:** `8,820` bộ lưới (`λ ∈ [0.1, 2.0]`, `μ, ν ∈ [0, 2.0]`, bước `0.1`); W2 `(1.169, 0.165, 1.141)`; W4 hệ số `0.1`, `depth = 3`, `iter = 200`, `14` đặc trưng cạnh; AUC gộp `= 0.977`.
- **Câu chuyển slide:** Trước khi xem kết quả, em xin nêu rõ giao thức đã chốt trước và các điểm thu nhỏ của đợt chạy Sprint 3.

### Slide 4: Giao thức chốt trước và phạm vi thu nhỏ của Sprint 3

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 3:30)
- **Lời nói gợi ý:**
  - Giao thức được chốt trước để tránh đặt ngưỡng sau khi thấy số liệu; bảng trên so song song bản đầy đủ và bản thu nhỏ em chạy cho Sprint 3.
  - Bản thu nhỏ rút tập sinh kiểu X xuống 500/100/200 bài (n từ 20–99), dùng nhãn PyVRP ngắn làm cận dưới, chưa chạy 2-opt và chưa chạy W4 trên bộ chuẩn A, B, P.
  - Ở khung xanh trái, Cổng 1 yêu cầu trên tập val, W4 phải cải thiện trung vị ít nhất 0.3% so với W2; nếu không đạt thì khóa mô hình và dừng ở kết quả âm.
  - Ở khung xanh phải, Tiêu chí 1 gốc đặt trên 73 bài A ∪ B ∪ P (và nhất quán trên tập test sinh), đòi trung vị Δ ≤ -0.5% có ý nghĩa thống kê; còn Tiêu chí 2 kiểm xem với n < 100 thì W4 có đứng sát lưới cùng ngân sách hay không.
- **Con số cần đọc đúng:** Chốt trước `26/11/2026`; đầy đủ `~2,000 / 300 / 500` vs thu nhỏ `500 / 100 / 200` (`n ∈ [20, 99]`); PyVRP `3` seed (`2 + 0.05n` s/seed); `73` bài A ∪ B ∪ P; Cổng 1 ngưỡng `0.3%` trên `val` (`n = 100`); Tiêu chí 1: TV `Δ ≤ -0.5%`, Holm `p < 0.05`, thắng `≥ 60%`; Tiêu chí 2: `≤ +0.2%`.
- **Câu chuyển slide:** Áp đúng Cổng 1 đó lên tập kiểm định val, kết quả như sau.

### Slide 5: Kết quả chốt trước: Cổng 1 trên tập kiểm định (val) không đạt

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 4:45)
- **Lời nói gợi ý:**
  - Trên tập val, W2 có gap trung bình 5.06% còn W4 gần như đứng yên ở 5.03% — cả hai hầu như không tách khỏi W0.
  - So trực tiếp theo cặp W4 với W2 ở bảng dưới, trung vị chênh lệch Δ bằng đúng +0.000% với tỉ lệ thắng/hòa/thua 48/6/46, gần như tung đồng xu.
  - Do trượt rõ ngưỡng 0.3% của Cổng 1, em khóa cứng mô hình W4 tại đây, không tinh chỉnh thêm đặc trưng và không đưa W4 lên A, B, P.
  - Tuy nhiên, khung xanh góc dưới phải gợi mở một khoảng trống lớn: từ W2 tới cận trên lưới W1-grid còn rộng tới khoảng 2.3% quãng đường.
- **Con số cần đọc đúng:** `val` (`n = 100`, `100/100` ref); gap TB: W0 `5.38%`, W2 `5.06%`, W4 `5.03%`, W1-grid `2.59%`; `D/D_W0` TB: W2 `0.9973`, W4 `0.9971`, W1-grid `0.9741`; W4 vs W2: TV `Δ = +0.000%` (CI `[-0.285, +0.088]%`), `48/6/46`, Wilcoxon `p = 0.259`, Holm `p = 0.776`; khoảng trống W2 → W1-grid `≈ 2.3%`.
- **Câu chuyển slide:** Mô hình W4 đã khóa đó được mang sang tập test chạy đúng một lần để kiểm chứng.

### Slide 6: Tập kiểm tra đã khóa (test, n = 200, chạy 1 lần): W4 không hơn W2

- **Thời lượng gợi ý:** 1:25 (tổng tích lũy: 6:10)
- **Lời nói gợi ý:**
  - Chạy đúng một lần trên tập test, W4 cho trung vị Δ so với W2 là +0.104% với tỉ số thắng/hòa/thua 88/5/107.
  - Khoảng tin cậy 95% không chạm tới ngưỡng mục tiêu -0.5% của Tiêu chí 1, nên W4 không đạt mức cải thiện mà Tiêu chí 1 yêu cầu và không tốt hơn W2.
  - Em cũng không kết luận "W4 kém hơn W2" vì kiểm định dấu hai phía chưa có ý nghĩa thống kê; phiên bản thăm dò cộng p vào W2 cũng không lặp lại được tín hiệu yếu trên val.
  - W4 cũng thua sâu trước W1-grid (5.28% so với 2.85%), nên kết luận dự phòng của Tiêu chí 2 gần như được kích hoạt. Lưu ý thời gian của W4 gồm phụ phí Python nên không dùng để so tốc độ với C++.
- **Con số cần đọc đúng:** `test` (`n = 200`); W2 gap TB `5.11%` (`0.9989`, `0.15 ms`); W4 gap TB `5.28%` (`1.0006`, TV `Δ = +0.104%`, CI `[-0.038, +0.232]%`, `88/5/107`, Holm `p = 1.000`, `8.56 ms`, phụ phí Python `8.38 ms`); `-0.5%` cách cận dưới CI `0.46` điểm %; sign test 2 phía `p = 0.197`; `W2 + 0.1·p`: TV `Δ = +0.125%`, `84/5/111`, Holm `p = 1.000`; W1-grid: gap `2.85%`, `0.9778`, `671.0 ms`, W4 vs W1-grid TV `Δ = +1.712%`, `15/3/182`.
- **Câu chuyển slide:** Một mô hình có AUC rất cao mà chạy Clarke–Wright lại không thắng nổi W2 — liệu có lỗi cài đặt hay do cơ chế thuật toán?

### Slide 7: Chẩn đoán (1/3): đường ống đúng — bổ đề và kiểm chứng 100/100

- **Thời lượng gợi ý:** 0:50 (tổng tích lũy: 7:00)
- **Lời nói gợi ý:**
  - Bước chẩn đoán đầu tiên là loại trừ lỗi kỹ thuật như lệch chỉ số đỉnh giữa Python và C++ hay đọc sai file điểm.
  - Em dùng một bổ đề đơn giản: nếu xếp toàn bộ cạnh nghiệm PyVRP lên đầu danh sách (`best_edges`), mọi phép ghép đó đều khả thi nên Clarke–Wright phải tái lập đúng chi phí PyVRP.
  - Thực nghiệm khớp tuyệt đối 100/100 bài val với sai số đồng nhất thức bằng 0, loại trừ hoàn toàn lỗi đường ống.
  - Ngoài ra, khi sắp theo tần suất cạnh thật chưa nhiễu, Clarke–Wright kéo D/D_W0 xuống 0.960 — chứng tỏ nhãn PyVRP không phải nút thắt mà vấn đề nằm ở độ chính xác thứ hạng của p.
- **Con số cần đọc đúng:** `best_edges` khớp `100/100` bài `val`, `0/100` bài có `D > D_PyVRP`, `D/D_PyVRP = 1.0000`; `0/5,275` cạnh có `s_0 ≤ 0`; sai số đồng nhất thức `= 0` trên `2,800/2,800` lượt chạy; `freq (σ = 0)` đạt `D/D_W0 = 0.960` (`D/D_PyVRP = 1.011`).
- **Câu chuyển slide:** Đường ống sạch và nhãn đủ tốt, vậy xác suất p còn thiếu bao nhiêu độ chính xác để Clarke–Wright một lượt hưởng lợi?

### Slide 8: Chẩn đoán (2/3): độ nhạy đuôi của CW và vì sao precision chưa đủ

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 8:15)
- **Lời nói gợi ý:**
  - Biểu đồ bên trái vẽ độ chính xác ở đầu danh sách precision@(n - m) theo tỉ số quãng đường D/D_W0, với vạch đứt ngang ở 1.0 là mốc W0.
  - Trên đường xanh dương, ở nhiễu σ = 0.2 cả precision (trung vị 0.950, trung bình 0.900) lẫn D/D_W0 (trung vị 0.981, trung bình 1.027) đều lệch đuôi về phía xấu — cho thấy CW tham lam một lượt cực nhạy với đuôi lỗi ghép sớm.
  - Dấu cộng màu cam ở giữa là p_only: precision đạt 0.58 — gấp đôi W0 (0.274) — nhưng quãng đường vẫn dài hơn W0 15.8%, chứng tỏ giữa các họ điểm khác nhau precision không đủ để xếp hạng mà loại lỗi và lượng savings bị mất mới quyết định D.
  - Chuyển phần đuôi về lại savings cắt được tới 88% thiệt hại đó, giải thích vì sao cấu hình tốt nhất của W4 buộc phải co trọng số của p xuống còn 0.1.
- **Con số cần đọc đúng:** `freq (σ = 0)`: prec TB `0.946` (TV `1.000`), `D/D_W0 = 0.960`; `σ = 0.2`: AUC `0.990`, prec TV `0.950` / TB `0.900`, `D/D_W0` TV `0.981` / TB `1.027`; `σ = 0.3`: prec TV `0.767` / TB `0.737`, `D/D_W0` TV `1.393` / TB `1.410`; `p_only`: prec `0.581` (gấp `2.1×` W0 `0.274`), `D/D_W0 = 1.158` (`+15.8%`, `+1.11` tuyến); `two_phase_0.8` cắt `88%` thiệt hại (`1.158 → 1.019`).
- **Câu chuyển slide:** Vậy tại sao một mô hình có AUC gộp 0.977 lại chỉ đạt precision đầu danh sách 0.58, và các dự đoán sai nằm ở đâu?

### Slide 9: Chẩn đoán (3/3): AUC gộp 0.977 vs 0.89 trên 10-NN; phân tích dương giả

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 9:30)
- **Lời nói gợi ý:**
  - Nghịch lý AUC đến từ việc đa số cặp khách ở xa nhau rất dễ loại, đẩy AUC gộp lên 0.977; nhưng trên nhóm lân cận 10-NN nơi các phép ghép thật sự cạnh tranh, AUC của p tụt xuống còn 0.891.
  - Mặt khác, các cạnh dương giả ở đầu danh sách của p có xu hướng hơi gần kho hơn một chút so với cạnh đúng (số liệu mô tả trên val), dẫn tới thiên về các cặp có savings nhỏ.
  - Đối chứng thay p bằng nhiễu đều trên val cho 1.0077 so với 0.9971 của W4: điều này cho thấy p có tín hiệu phân loại cạnh (AUC) trên val, nhưng lợi ích CW không lặp lại trên tập test độc lập (1.0006).
  - Hình bên phải là minh họa trực quan hậu đánh giá trên một bài test điển hình (không dùng trong bước chẩn đoán trên val): W4 sinh ra 16 cạnh dương giả nét đứt trong top-36, còn danh mục tĩnh cho tuyến ngắn hơn.
- **Con số cần đọc đúng:** `211,510` cặp (`val`), AUC gộp `p = 0.977` (`0.9768`) vs `s_0 = 0.790`; `10-NN`: `37,210` cặp (`17.6%`), AUC `p = 0.891` (`0.8905`); `neg_dist`: `1.122` (`m = 9.86`) vs `p_only`: `1.158` (`m = 10.15`); `2,201/5,275` dương giả, `min(d_0i, d_0j)/d̄`: `0.921` vs `0.964`; `s0_unif = 1.0077` vs `w4_best = 0.9971` vs W2 `0.9973`; hình `G-test-0094-n49-k13`: `16` cạnh dương giả trong top-36 (`D = 21341` vs `21028`).
- **Câu chuyển slide:** Tới đây phần kết quả âm chốt trước và chẩn đoán khép lại; từ slide sau em sang phần thăm dò sau Cổng 1 để xem khoảng trống tới lưới có khai thác được không.

### Slide 10: Thăm dò sau Cổng 1: mặt đáp ứng (λ, μ, ν) gồ ghề quanh oracle

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 10:30)
- **Lời nói gợi ý:**
  - Khung đỏ trên cùng đánh dấu ranh giới: từ đây đến Slide 12 là phân tích thăm dò sau Cổng 1, nằm ngoài giao thức gốc. Các cấu hình thăm dò được khai báo trong LOG ngày 15/12, khóa trên train/val rồi chạy đúng một lần trên test (lưu ý kết quả nền W2 và oracle trên test đã được ghi ngày 14/12).
  - Hai bản đồ nhiệt vẽ tỉ số quãng đường theo tham số (λ, μ) của hai bài test: màu tím đậm là tốt, màu vàng là kém, ngôi sao đỏ là điểm oracle.
  - Có hai đặc điểm nổi bật: vị trí ngôi sao oracle nhảy rất xa giữa hai bài, và ngay quanh oracle là các ô sáng màu xen kẽ rời rạc chứ không phải thung lũng trơn.
  - Vì bề mặt gồ ghề như vậy, chỉ cần đoán lệch một bước lưới ±0.1 quanh oracle là đã mất phần lớn lợi ích, chỉ còn thu hồi khoảng 15%–16% khoảng trống tới oracle.
- **Con số cần đọc đúng:** Lát cắt `ν_oracle = 0.0`; dịch `±0.1` (TB `16.6–17.1` láng giềng): `val` `0.9741 → 0.9938` (`+0.0198`), `test` `0.9778 → 0.9955` (`+0.0177`); thu hồi khoảng trống `W2 → oracle`: `14.8%` (`val`) và `16.3%` (`test`).
- **Câu chuyển slide:** Khi mặt đáp ứng gồ ghề tới mức đó, điều gì xảy ra nếu em đặt trực diện hai chiến lược "đoán" một cấu hình và "đo" nhiều cấu hình lên bàn cân?

### Slide 11: "Đoán" hay "đo"? Bộ chọn thất bại, danh mục tĩnh thắng trên val

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 11:30)
- **Lời nói gợi ý:**
  - Từ ma trận chi phí trên tập train, em so hai hướng trên tập val: "đoán" tham số bằng bộ chọn kNN từ đặc trưng bài toán và "đo" bằng một danh mục tĩnh chọn tham lam luôn chứa W0.
  - Ở nửa trên của bảng, mọi cách cố đoán đúng một bộ tham số đều không thắng được W2 ở trung vị, kể cả bộ chọn kNN top-1 với tỉ số thắng/hòa/thua 46/10/44.
  - Sang nửa dưới, ở cùng ngân sách ba lượt chạy, danh mục tĩnh k = 3 cải thiện trung vị +0.51% so với W2 — nhỉnh hơn cả bộ chọn top-3 dù không cần trích đặc trưng.
  - Khi tăng lên danh mục tĩnh k = 10, mức cải thiện trung vị đạt +0.82% và khép hai phần ba khoảng trống tới oracle ngay trên tập val.
- **Con số cần đọc đúng:** Ma trận `500 × 8,820` (`train`), đánh giá trên `val` (`n = 100`); `per_class`: `0.9983`, `nn_transfer`: `1.0017`, `selector top-1`: `0.9940` (`+0.00%`, `46/10/44`); `selector top-3`: `0.9890` (`+0.28%`, `+35.6%`) vs `portfolio k = 3`: `0.9888` (`+0.51%`, `65/12/23`, `+36.7%`); `portfolio k = 10`: `0.9818` (`+0.82%`, `77/11/12`, `+66.6%`); `k = 128` (`1.45%` lưới): `0.9754` (`+94.4%`).
- **Câu chuyển slide:** Em giữ nguyên bộ chọn và danh mục đã khóa trên train/val để đánh giá một lần duy nhất trên tập test cùng các phép đối chứng.

### Slide 12: Danh mục trên test (thăm dò): k = 10 đóng 72% khoảng trống trong 1.6 ms

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 12:45)
- **Lời nói gợi ý:**
  - Trên tập test, danh mục tĩnh k = 10 thắng W2 với tỉ số 160/22/18 và dẫn đầu trên mọi phân nhóm.
  - Chỉ trong 1.6 ms chạy thuần C++, danh mục này đóng 72% khoảng trống tới oracle, còn bộ chọn top-1 tiếp tục đứng ngang W2.
  - Đường xanh nằm hẳn dưới dải đối chứng ngẫu nhiên: chạy 10 bộ ngẫu nhiên chứa W0 đã đóng 48.5% khoảng trống, còn chọn tham lam cộng thêm 23.3 điểm phần trăm để lên 71.8%. Ở cùng ngân sách với W4 (k = 56), danh mục tiến sát mức oracle và ngắn hơn W4 1.48% (trung vị).
  - Ở góc dưới phải, chạy thử nguyên danh mục đã khóa lên bộ chuẩn CVRPLIB A, B, P chỉ mang tính mô tả ngoài miền nhưng cũng cho cùng chiều giảm quãng đường so với W2.
- **Con số cần đọc đúng:** `portfolio k = 10` (`test`): gap `3.49%`, `R = 0.9837`, TV `Δ = -0.81%`, `160/22/18`, `1.56 ms`, Holm `p = 2.3e-26`, đóng `71.8%` khoảng trống, rẻ hơn lưới `≈ 430×`, dẫn `9/9` nhóm; so ngẫu nhiên (`200` tập): `0.9837` vs `0.9887 [0.9860, 0.9927]`; ngang ngân sách W4 (`k = 56`, `8.54 ms`): `R = 0.9799` (oracle test `0.9778`), TV `Δ = -1.48% [-1.67, -1.23]%`, `177/3/20`; CVRPLIB A/B/P (`73` bài, mô tả): gap TB từ `5.42%` (W0) / `4.58%` (W2) xuống `3.00%` (`60/11/2`, TV `Δ = -1.13%`, oracle `2.00%`).
- **Câu chuyển slide:** Khép lại bài trình bày, em xin tóm gọn những gì được phép khẳng định, những ranh giới không tuyên bố quá mức, và hướng đi tiếp theo.

### Slide 13: Kết luận: phạm vi tuyên bố, liên hệ tài liệu và bước tiếp theo

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 14:00)
- **Lời nói gợi ý:**
  - Ba điểm rút ra, đặt kết quả âm lên đầu: W4 không hơn W2 trên tập test, và với Clarke–Wright một lượt thì precision đầu danh sách cao vẫn chưa đủ (loại lỗi và lượng savings bị mất cũng quyết định chất lượng). Ngoài ra, danh mục nhỏ k = 10 là một baseline rẻ mà mọi cách học nên so sánh.
  - Về tài liệu: kết quả này không mâu thuẫn với Legrand et al. (2021) mà bổ sung phép so với savings đã tune, còn ý tưởng savings tham số hóa và danh mục không được em tuyên bố là mới.
  - Bên khung đỏ là bốn ranh giới em không vượt quá: không kết luận học điểm cạnh vô ích nói chung, và không lấy thời gian Python của W4 làm chứng cứ tốc độ. Em cũng không gọi danh mục là phương pháp mới, hay gọi gap so với PyVRP ngắn là gap tối ưu.
  - Bước tiếp theo ưu tiên nhất là thêm local search như 2-opt và relocate để xem chênh lệch dựng nghiệm còn giữ lại bao nhiêu, rồi mở rộng quy mô đầy đủ và kiểm định chuẩn trên A, B, P.
- **Con số cần đọc đúng:** `200` bài `test` (`n = 20–99`), `-0.5%` ngoài CI 95%; `freq_sigma_0.2` prec TV `0.950` / TB `0.900`, `D/D_W0` TV `0.981` / TB `1.027`, W0 prec `0.274` vs `p_only` `0.581`, AUC `0.977` vs `10-NN 0.891`; `k = 10` (`1.56 ms`, đóng `71.8%`: `48.5%` ngẫu nhiên + `23.3` điểm % chọn tham lam); W4 Python `8.56 ms` vs danh mục C++ `1.56 ms`; gap `2.85%`/`3.49%` vs PyVRP ngắn; quy mô đầy đủ `~2,000/300/500`.
- **Câu chuyển slide:** Em xin kết thúc phần trình bày tại đây; cảm ơn thầy cô và mọi người đã lắng nghe, em rất mong nhận được câu hỏi và góp ý ạ.

### Slide 14: Backup: Mối đe dọa tính hợp lệ (Threats to validity)

- **Khi nào mở:** Mở khi giám khảo hỏi tổng quát về hạn chế thực nghiệm, kỷ luật sau Cổng 1, chất lượng nhãn, sự thiếu vắng 2-opt, hoặc chi tiết kiểm chứng sai khác số thực 1-ULP.
- **Nội dung hiển thị:** Bảng tóm tắt 7 nhóm mối đe dọa tính hợp lệ kèm phản hồi định lượng (CI 95% `[-0.038, +0.232]%`, `freq` `0.960`, ở `σ = 0.2` cả prec `TV 0.950 / TB 0.900` lẫn `D/D_W0` `TV 0.981 / TB 1.027` đều lệch đuôi xấu và W0 `0.274` thắng xa `p_only` `0.581`, tách `48.5%` ngẫu nhiên vs `+23.3` điểm % chọn tham lam, và truy vết `3/2,000` lượt lệch 1-ULP khớp `0/2,000` khi truyền đúng tọa độ `float64` từ `matrix.npz`; trên 73 bài CVRPLIB A/B/P chỉ có duy nhất 1 ngoại lệ 1-ULP khi chạy CLI thập phân là `A-n37-k5`: `697` vs `698` trong bảng `float64`).

### Slide 15: Backup: Thử nghiệm thăm dò s_W2 + κ · d̄ · p (val và test)

- **Khi nào mở:** Mở khi có câu hỏi về việc tại sao không cộng p vào W2 thay vì W0, hoặc câu hỏi về độ tin cậy của tập val khi `κ = 0.1` trượt trên test.
- **Nội dung hiển thị:** Bảng quét `κ ∈ {0, 0.05, 0.1, 0.2, 0.5}` trên `val` (`κ = 0` khớp `100/100` W2; `κ = 0.1` chỉ đạt `+0.22%` TB, Wilcoxon `p = 0.071`, không đơn điệu vì `κ = 0.05` âm `-0.08%`) và kết quả khóa trên `test` (`1.0008`, TV `Δ = +0.125%`, `84/5/111`, Holm `p = 1.000`, sign test 2 phía `p = 0.062`).

### Slide 16: Backup: Chi tiết bộ chọn theo instance và phân tích khả năng dự đoán

- **Khi nào mở:** Mở khi được hỏi chi tiết thiết kế bộ chọn kNN/HGBR, 11 đặc trưng mức instance, kết quả chuyển giao (`per_class`, `nn_transfer`, `random_transfer`), hoặc phân rã thời gian chi tiết giữa Python và C++.
- **Nội dung hiển thị:** Không gian 64 ứng viên 5-fold CV trên `train` (kNN `k = 20, K = 64` đạt `0.9977 ± 0.0015`, HGBR tốt nhất chỉ `0.9994`), phân rã phụ phí Python trung vị của `selector` (`1.004 ms`) và `W4` (`8.376 ms`: 14 đặc trưng `1.097` + HGB `5.037` + CSV `2.330 ms`), cùng 3 kết quả chuyển giao `train → val`.

### Slide 17: Backup: Danh mục đã khóa trên CVRPLIB A, B, P (ngoài miền, chỉ mô tả)

- **Khi nào mở:** Mở khi giám khảo hỏi sâu về hiệu năng của danh mục ngoài phân phối sinh trên từng tập A (27 bài), B (23 bài), P (23 bài) hoặc giải thích lưu ý về số xe cố định của BKS.
- **Nội dung hiển thị:** Bảng đầy đủ theo từng tập A, B, P và tổng 73 bài (đủ `73/73` hợp lệ, khớp `73/73` W0; `k = 10` giảm gap TB từ `5.42%`/`4.58%` xuống `3.00%`, W/T/L `60/11/2` vs W2 và `65/8/0` vs W0, chỉ thua 2 bài đều ở tập A) kèm lưu ý rằng BKS cố định đúng `k` xe còn bài toán ở đây không giới hạn xe.

### Slide 18: Backup: Thành phần danh mục k = 10 và phân tách nhóm trên test

- **Khi nào mở:** Mở khi được hỏi 10 bộ tham số cụ thể là gì, có phải chỉ 1–2 bộ gánh hết danh mục hay không, hoặc hiệu năng theo từng phân nhóm kích thước `n`, vị trí kho (`C/E/R`) và phân bố khách (`C/R/RC`).
- **Nội dung hiển thị:** Bảng 10 bộ `(λ, μ, ν)` đã khóa với tần suất thắng thực tế trên `test` (cả 10 bộ đều đóng góp, dẫn đầu là W0 `34/200 = 17.0%`, hạng 2 `32 = 16.0%`, hạng 5 `27 = 13.5%`, phá hòa trùng `200/200`) và bảng 9 phân nhóm mô tả cho thấy W2 kém W0 ở kho E (`1.0060`) và khách C (`1.0030`) trong khi `k = 10` dẫn đầu `9/9` nhóm.

## Phần 2: Câu hỏi khó

### 1. Tiêu chí chính trên A ∪ B ∪ P đâu?

- **Cách giám khảo có thể hỏi:** "Trong giao thức chốt trước em đặt tiêu chí chính trên 73 bài CVRPLIB A, B, P; sao tới lúc báo cáo lại không có kết quả của W4 trên A, B, P?"
- **Trả lời gợi ý:** Em chưa chạy W4 trên A, B, P vì hai lý do minh bạch ngay từ đầu: thứ nhất đây là đợt chạy thu nhỏ cho Sprint 3, và quan trọng hơn là theo đúng giao thức chốt trước, W4 đã trượt Cổng 1 trên `val` (trung vị cải thiện `0.000%` so với ngưỡng `0.3%`) nên mô hình bị khóa và dừng ở kết quả âm. Vì vậy em không đưa ra bất kỳ tuyên bố nào về W4 trên A, B, P. Ở phần kiểm tra bổ sung sau Cổng 1, em có áp thử danh mục `k = 10` đã khóa trên `train` sang 73 bài A, B, P như một số liệu mô tả ngoài miền (không phải tiêu chí chính), còn đánh giá chính thức đầy đủ sẽ thuộc bước tiếp theo.
- **Slide cần mở:** Slide 4, Slide 5, Backup Slide 14 và Backup Slide 17.
- **Số liệu hỗ trợ và nguồn:** Cổng 1 trên `val` (`n = 100`): TV cải thiện W4 vs W2 `= 0.000%` < `0.3%`, W/T/L `48/6/46` (`experiments/results/pa1-scaled.md`); kiểm tra mô tả trên `73` bài A, B, P: `portfolio k = 10` giảm gap TB vs BKS từ `5.42%` (W0) / `4.58%` (W2) xuống `3.00%`, W/T/L vs W2 `60/11/2`, TV `Δ = -1.13%` (`experiments/results/pa1-abp-portfolio.md`).

### 2. Trượt cổng rồi mới đi tìm cái thắng?

- **Cách giám khảo có thể hỏi:** "Em thấy W4 trượt Cổng 1 rồi mới quay sang thử danh mục và bộ chọn để có câu chuyện thắng mang lên báo cáo, như vậy có phải p-hacking sau khi nhìn dữ liệu không?"
- **Trả lời gợi ý:** Đây là mối lo hoàn toàn xác đáng, nên em tách ranh giới rất rõ từ tiêu đề đến Slide 10 và Slide 13: kết quả chính chốt trước là kết quả âm của W4, còn danh mục chỉ được báo cáo như phát hiện thăm dò sau Cổng 1, không phải phương pháp đề xuất đã xác nhận. Cụ thể, các cấu hình thăm dò — (a) bộ chọn theo instance, (c) `W2 + κ·dbar·p`, và (d) danh mục tĩnh `k` bộ — đều được khai báo trong `LOG.md` ngày 15/12 trước khi chạy, kèm quy tắc chọn cố định trên `train`/`val`. Mô hình `W4` và từng cấu hình thăm dò đều chỉ chạy đúng một lần trên `test` sau khi khóa (riêng kết quả nền `W2` và oracle trên `test` đã ghi trong `LOG.md` ngày 14/12 trước khi đăng ký nhánh thăm dò), áp hiệu chỉnh Holm–Bonferroni trên các so sánh với W2, và vòng thử đặc trưng bổ sung mà giao thức cho phép sau Cổng 1 đã không được sử dụng.
- **Slide cần mở:** Slide 4, Slide 10, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Khai báo cấu hình thăm dò (a), (c), (d) và xác nhận không dùng vòng thử đặc trưng sau Cổng 1 (`docs/research/LOG.md`, 2026-12-15); đánh giá một lần trên `test` (`n = 200`), hiệu chỉnh Holm trên `8` so sánh `vs W2` (`portfolio k = 10`: Holm `p = 2.29e-26`, `W4`: Holm `p = 1.0000`) (`experiments/results/pa1-final-test.md`).

### 3. Nhãn 3 seed ngắn quá yếu?

- **Cách giám khảo có thể hỏi:** "Em huấn luyện bộ phân loại cạnh từ nhãn PyVRP chỉ chạy 3 seed ngắn (`2 + 0.05n` giây); liệu W4 thất bại có phải vì nhãn quá yếu và nhiễu không?"
- **Trả lời gợi ý:** Thực nghiệm chẩn đoán cho thấy nhãn 3 seed ngắn không phải nút thắt của thất bại này: nếu xếp thứ tự ghép theo đúng tần suất cạnh thật từ chính bộ nhãn đó (`freq_sigma_0`), CW đạt `precision@(n - m) = 0.946` và rút `D/D_W0` xuống `0.960`, gần sát `best_edges = 0.950`. Trong khi đó, xác suất dự đoán `p` của W4 mới chỉ đạt `precision@(n - m) = 0.581` và nếu dùng riêng `p` thì `D/D_W0` vọt lên `1.158`. Tuy nhiên, em thừa nhận thẳng là thực nghiệm này chưa trả lời được câu hỏi liệu nhãn mạnh hơn có giúp bộ phân loại học chính xác hơn hay không.
- **Slide cần mở:** Slide 7, Slide 8, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** `best_edges`: `D/D_W0 = 0.9497`, `prec@(n - m) = 1.0000`; `freq_sigma_0`: `D/D_W0 = 0.9598`, `prec@(n - m) = 0.9460`; `p_only`: `D/D_W0 = 1.1582`, `prec@(n - m) = 0.5813` (`experiments/results/pa1-diagnosis.md`); thời lượng nhãn `2 + 0.05n` s/seed trên `800/800` bài (`experiments/results/pa1-scaled.md`).

### 4. Mô hình hay đặc trưng khác thì sao?

- **Cách giám khảo có thể hỏi:** "Em mới chỉ thử HistGradientBoosting với 14 đặc trưng cạnh và cộng tuyến tính; nếu dùng GNN, MLP hay học tăng cường thì sao — có thể kết luận học điểm cạnh không hiệu quả không?"
- **Trả lời gợi ý:** Em tuyệt đối không kết luận học điểm cạnh vô ích cho CW, vì câu hỏi về mô hình, đặc trưng hay hàm mất mát khác là điều thực nghiệm này chưa trả lời được; em chỉ khẳng định cấu hình W4 hiện tại không hơn W2. Phần chẩn đoán cho thấy một đặc tính quan trọng mà các mô hình sau cần vượt qua: precision cao chưa đủ cho CW một lượt — ở `freq_sigma_0.2` (AUC `0.990`), cả `precision@(n - m)` (TV `0.950`, TB `0.900`) lẫn `D/D_W0` (TV `0.981`, TB `1.027`) đều lệch đuôi về phía xấu; còn giữa các họ điểm khác nhau, bản thân W0 chỉ có precision `0.274` vẫn hơn hẳn `p_only` (`0.581`). Vì vậy, hướng học tiếp theo không thể chỉ tối ưu phân loại cạnh độc lập mà cần tránh các phép ghép sai làm mất nhiều savings hoặc tối ưu trực tiếp quãng đường `D` của CW.
- **Slide cần mở:** Slide 8, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** `freq_sigma_0.2`: `prec@(n - m) = 0.9001`, AUC gộp `= 0.9898`, `D/D_W0 = 1.0266`; `freq_sigma_0.3`: `prec@(n - m) = 0.7367`, `D/D_W0 = 1.4096`; `p_only`: `prec@(n - m) = 0.5813`, `D/D_W0 = 1.1582` (`experiments/results/pa1-diagnosis.md`).

### 5. AUC 0.977 mà vô dụng, có lỗi không?

- **Cách giám khảo có thể hỏi:** "Nghe rất khó tin khi một mô hình đạt AUC 0.977 mà đưa vào thuật toán lại hòa với W2 và chạy riêng thì tệ hơn W0 15.8%; có chắc không bị lỗi lệch chỉ số đỉnh hay đọc ngược điểm không?"
- **Trả lời gợi ý:** Em đã loại trừ hoàn toàn lỗi đường ống bằng hai kiểm chứng cứng: thứ nhất, xếp các cạnh nghiệm PyVRP lên đầu (`best_edges`) trả về đúng chi phí PyVRP trên `100/100` bài `val` (`0/100` sai lệch, `0/5,275` cạnh có `s_0 ≤ 0`), và đồng nhất thức savings khớp sai số `0` trên cả `2,800/2,800` lượt chạy. Thứ hai, đối chứng thay `p` bằng nhiễu đều (`s0_unif`, 10 seed) trên `val` cho `D/D_W0 = 1.0077` so với `w4_best = 0.9971` — cho thấy `p` có tín hiệu phân loại cạnh theo AUC trên `val` (nhưng lợi ích cho CW không lặp lại trên tập `test` độc lập, nơi W4 đạt `1.0006`). Nguyên nhân AUC gộp `0.977` gây đánh lừa là do bị thổi phồng bởi rất nhiều cặp xa dễ loại: trên nhóm `10-NN` (`17.6%` số cặp), AUC tụt còn `0.891`, và trong top `(n - m)` vẫn có `2,201/5,275` dương giả có xu hướng gần kho hơn một chút.
- **Slide cần mở:** Slide 7, Slide 9.
- **Số liệu hỗ trợ và nguồn:** `best_edges` khớp `100/100` (`D/D_PyVRP = 1.0000`, `0/5,275` cạnh `s_0 ≤ 0`), sai số đồng nhất thức `0` trên `2,800/2,800` lượt; `s0_unif = 1.0077` vs `w4_best = 0.9971` vs W2 `0.9973`; AUC gộp `0.9768` (`211,510` cặp) vs `10-NN` `0.8905` (`37,210` cặp = `17.6%`); `2,201/5,275` dương giả với `min(d_0i, d_0j)/d̄ = 0.9206` vs `0.9636` TB theo instance (`experiments/results/pa1-diagnosis.md`).

### 6. Danh mục chỉ là chạy nhiều lần? So với W2 là không cùng thời gian.

- **Cách giám khảo có thể hỏi:** "Danh mục `k = 10` chạy 10 lượt CW nên tốn thời gian gấp 10 lần W2; thắng như vậy chẳng qua là chạy nhiều lần rồi chọn cái ngắn nhất thôi chứ có gì đặc biệt?"
- **Trả lời gợi ý:** Đúng là danh mục `k = 10` tốn khoảng `10` lần thời gian của W2 (`1.56 ms` so với `0.15 ms`), dù vẫn rẻ hơn chạy cả lưới (`671 ms`) khoảng `430` lần mà thu hồi được `71.8%` khoảng trống. Để tách hiệu ứng "chọn đúng bộ" khỏi hiệu ứng "chỉ chạy nhiều lần", em đã chạy đối chứng với `200` tập ngẫu nhiên cùng kích thước có chứa W0: chạy `10` bộ ngẫu nhiên đã đóng sẵn `48.5%` khoảng trống (`R = 0.9887`), còn chọn tham lam trên `train` cộng thêm `+23.3` điểm phần trăm để lên `71.8%` (`0.9837`, nằm dưới hẳn phân vị `5%` của nhóm ngẫu nhiên ở mọi `k ≥ 2` trên `test`). Mặt khác, mọi cách cố đoán 1 bộ đều không vượt được W2 ở trung vị (`selector top-1 = 0.9992` trên `test` và `per_class = 0.9983` trên `val` chỉ nhỉnh nhẹ hơn W0 về trung bình, còn `nn_transfer = 1.0017` và `random_transfer = 1.0077` kém cả W0). Nếu so ngang ngân sách thời gian với W4 (`k = 56`, `8.54 ms` vs `8.56 ms`, mô tả trên `test`), danh mục đạt `R = 0.9799` (sát oracle test `0.9778`), ngắn hơn W4 `1.48%` (trung vị) — tất nhiên em vẫn giữ lưu ý W4 đang gồm `8.38 ms` phụ phí Python.
- **Slide cần mở:** Slide 11, Slide 12, Backup Slide 14, Backup Slide 16.
- **Số liệu hỗ trợ và nguồn:** Thời gian TV `test`: W2 `0.152 ms`, `portfolio k = 10` `1.562 ms`, `W1-grid` `670.996 ms`, W4 `8.556 ms` (Python `8.376 ms`), `selector top-1` `R = 0.9992` (`experiments/results/pa1-final-test.md`); `nn_transfer = 1.0017`, `random_transfer = 1.0077` (`experiments/results/pa1-portfolio.md`); đối chứng `200` tập ngẫu nhiên trên `test`: `k = 10` `0.9837` vs `0.9887 [0.9860, 0.9927]`; ngang ngân sách `k = 56` (`8.540 ms`): `R = 0.9799` (oracle test `0.9778`), TV `Δ` vs W4 `-1.477% [-1.673%, -1.228%]`, `177/3/20` (`experiments/results/pa1-portfolio-checks.md`).

### 7. Danh mục chọn trên train cùng phân phối với test?

- **Cách giám khảo có thể hỏi:** "10 cấu hình trong danh mục được chọn từ 500 bài train sinh ra cùng một phân phối với 200 bài test; vậy nó có chỉ đang khớp với phân phối sinh này không?"
- **Trả lời gợi ý:** Đúng ạ, nên mọi kết luận của danh mục đều được em giới hạn rõ trong phạm vi phân phối sinh kiểu X (`n = 20–99`). Em có chạy thử nguyên 10 bộ đã khóa (không điều chỉnh gì) lên 73 bài CVRPLIB A, B, P dưới dạng kết quả mô tả ngoài miền. Trên A, B, P ghi nhận cùng chiều giảm quãng đường — gap trung bình so với BKS giảm từ `5.42%` (W0) và `4.58%` (W2) xuống `3.00%`, thắng W2 `60/11/2` — nhưng đây chỉ mang tính mô tả, không phải một kiểm định xác nhận.
- **Slide cần mở:** Slide 12, Slide 13, Backup Slide 17.
- **Số liệu hỗ trợ và nguồn:** CVRPLIB A/B/P (`73` bài, mô tả ngoài miền): gap TB vs BKS W0 `5.42%`, W2 `4.58%`, `portfolio k = 3` `3.88%`, `portfolio k = 10` `3.00%`, oracle `2.00%`; `k = 10` vs W2: `60/11/2`, TV `Δ = -1.13%`; `k = 10` vs W0: `65/8/0`, TV `Δ = -1.81%` (`experiments/results/pa1-abp-portfolio.md`).

### 8. Tham chiếu PyVRP yếu?

- **Cách giám khảo có thể hỏi:** "Tham chiếu trên bộ sinh là PyVRP chạy thời gian ngắn, không phải nghiệm tối ưu đã chứng minh; vậy các con số gap 2.85% hay 3.49% có bị sai lệch không?"
- **Trả lời gợi ý:** Mọi kết luận so sánh phương pháp trong báo cáo đều dựa trên tỉ số tương đối `D/D_W0` và chênh lệch từng cặp `Δ` so với W2, nên hoàn toàn không phụ thuộc vào độ mạnh của tham chiếu PyVRP. Còn với cột `gap (%)`, vì nghiệm tối ưu thật luôn nhỏ hơn hoặc bằng chi phí PyVRP nên mọi con số gap báo cáo trên bộ sinh đều là cận dưới của gap thật so với tối ưu. Em ghi rõ điều này ngay ở Slide 4, Slide 5 và Slide 13, và không bao giờ gọi gap `2.85%` hay `3.49%` là gap so với tối ưu.
- **Slide cần mở:** Slide 4, Slide 6, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Định nghĩa tham chiếu PyVRP `3` seed ngắn (`2 + 0.05n` s/seed) là cận dưới (`experiments/results/pa1-scaled.md`); trên `test`: `W4` `D/D_W0 = 1.0006` (gap TB `5.279%`), `portfolio k = 10` `D/D_W0 = 0.9837` (gap TB `3.485%`), `W1-grid` `D/D_W0 = 0.9778` (gap TB `2.847%`) (`experiments/results/pa1-final-test.md`).

### 9. Quy mô thu nhỏ, 200 instance test có đủ?

- **Cách giám khảo có thể hỏi:** "Thay vì 500 bài test như giao thức đầy đủ, em mới chạy 200 bài; cỡ mẫu này có đủ để rút ra kết luận chắc chắn không?"
- **Trả lời gợi ý:** Với hai kết luận chính thì 200 bài là đủ lực thống kê: thứ nhất, khoảng tin cậy 95% bootstrap cho trung vị `Δ(W4 vs W2)` là `[-0.038%, +0.232%]`, đẩy hẳn ngưỡng mục tiêu `-0.5%` ra ngoài tới `0.46` điểm phần trăm; thứ hai, hiệu ứng của danh mục `k = 10` rất lớn (`-0.81%`, CI `[-1.034%, -0.682%]`, Holm `p = 2.3e-26`). Ngược lại, 200 bài không đủ để kiểm định thống kê từng phân nhóm nhỏ (chỉ khoảng `62–71` bài mỗi nhóm theo `n`, kho, khách), nên bảng tách 9 nhóm ở Backup 5 chỉ dùng để mô tả xu hướng và em không khái quát thành "đúng cho mọi `n < 100`".
- **Slide cần mở:** Slide 4, Slide 6, Backup Slide 14, Backup Slide 18.
- **Số liệu hỗ trợ và nguồn:** `test` (`n = 200`): `W4 vs W2` TV `Δ = +0.104%`, CI 95% `[-0.038%, +0.232%]` (cách `-0.5%` là `0.462` điểm %); `portfolio k = 10 vs W2` TV `Δ = -0.807%`, CI 95% `[-1.034%, -0.682%]`, Holm `p = 2.29e-26`; kích thước `9` nhóm con từ `62` đến `71` bài (`experiments/results/pa1-final-test.md`, `experiments/results/pa1-portfolio-checks.md`).

### 10. κ chọn trên val rồi trượt trên test, vậy val có đáng tin, kể cả cho danh mục?

- **Cách giám khảo có thể hỏi:** "Trên `val` em chọn `κ = 0.1` vì vượt ngưỡng dừng, nhưng sang `test` lại thua W2; vậy tập `val` 100 bài có quá nhiễu không, và sao tin được danh mục cũng chọn trên `train`/`val`?"
- **Trả lời gợi ý:** Điểm khác biệt quyết định nằm ở độ mạnh và tính nhất quán của tín hiệu ngay trên `val`. Với `W2 + κ·p`, tín hiệu trên `val` vốn rất mong manh: chỉ hơn W2 `+0.22%` trung bình (`+0.08%` trung vị), chưa đạt mức ý nghĩa `0.05` (Wilcoxon 1 phía `p = 0.071`), và thậm chí không đơn điệu vì `κ = 0.05` còn kém W2 (`-0.08%`) — nên khi trượt trên `test` (`+0.125%`, Holm `p = 1.000`), đó là bài học điển hình về nhiễu chọn tham số. Trái lại, danh mục `k = 10` có tín hiệu áp đảo trên `val` (`77/11/12`, cải thiện trung vị `+0.82%`, khép `66.6%` khoảng trống) và lặp lại cực kỳ sát trên `test` (`160/22/18`, TV `Δ = -0.81%`, khép `71.8%` khoảng trống).
- **Slide cần mở:** Slide 6, Slide 11, Slide 12, Backup Slide 15.
- **Số liệu hỗ trợ và nguồn:** `W2 + κ·p` trên `val`: `κ = 0.05` `-0.0779%`, `κ = 0.1` `+0.2247%` TB / `+0.0757%` TV, `55/6/39`, Wilcoxon `p = 0.07095` (`experiments/results/pa1-w2-kappa.md`); trên `test`: TV `Δ = +0.125%`, `84/5/111`, Holm `p = 1.0000` (`experiments/results/pa1-final-test.md`); `portfolio k = 10`: trên `val` `77/11/12`, `+0.817%`, khép `66.6%` (`experiments/results/pa1-portfolio.md`), trên `test` `160/22/18`, `-0.807%`, khép `71.8%` (`experiments/results/pa1-final-test.md`).

### 11. Không local search thì có ý nghĩa thực tế không?

- **Cách giám khảo có thể hỏi:** "Trong thực tế giải CVRP người ta luôn chạy thêm 2-opt hoặc relocate sau Clarke–Wright; không có local search thì chênh lệch giữa W2, W4 và danh mục có còn ý nghĩa không?"
- **Trả lời gợi ý:** Em trả lời thẳng là hiện tại chưa biết: khác biệt tạo ra ở bước dựng nghiệm hoàn toàn có thể bị thu hẹp sau khi chạy 2-opt hay relocate, nên em không tuyên bố kết quả sẽ giữ nguyên sau local search. Dù vậy, việc cô lập thuần bước dựng nghiệm vẫn có giá trị khoa học để chẩn đoán chính xác vì sao điểm cạnh học máy không cải thiện thứ tự ghép CW mà không bị hiệu ứng của hậu xử lý che lấp. Kiểm tra lại xem lợi thế của danh mục `k = 10` có sống sót sau 2-opt/relocate hay không chính là việc đầu tiên trong danh sách bước tiếp theo ở Slide 13.
- **Slide cần mở:** Slide 4, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Phạm vi không local search và kế hoạch thêm 2-opt/relocate (`docs/research/slides/pa1/pa1.tex`, `docs/research/report-story-pa1.md`).

### 12. "Oracle" có công bằng?

- **Cách giám khảo có thể hỏi:** "Em so các phương pháp với `W1-grid` gọi là oracle và đo tỷ lệ khép khoảng trống tới nó; cách gọi và so sánh như vậy có công bằng không?"
- **Trả lời gợi ý:** Em định nghĩa rất rõ ràng: `W1-grid` không phải nghiệm tối ưu toàn cục của CVRP mà là cận trên theo từng instance của chính lưới `8,820` bộ `(λ, μ, ν)` — tức là mức trần mà mọi cách chọn 1 bộ hoặc 1 tập con của lưới có thể đạt tới. Điểm thú vị là "oracle" này chạy được thật trong thực tế với trung vị `671 ms` trên `test`, không dùng bất kỳ thông tin bí mật nào về nghiệm tối ưu. Em không dùng nó làm đối thủ một lượt của W4 mà dùng để lượng hóa phần lợi ích lưới mà danh mục `k = 10` lấy lại được (`71.8%` chỉ với `1.56 ms`), đồng thời không gọi phần `28%` còn lại là "phần có thể học thêm" vì bề mặt quá gồ ghề.
- **Slide cần mở:** Slide 3, Slide 6, Slide 10, Slide 12.
- **Số liệu hỗ trợ và nguồn:** `W1-grid`: `8,820` bộ lưới, `test` gap TB `2.847%`, `D/D_W0 = 0.9778`, thời gian TV `670.996 ms`; `portfolio k = 10`: `1.562 ms`, khép `71.8%` khoảng trống `W2 → oracle` (`experiments/results/pa1-final-test.md`); độ nhạy cục bộ `±0.1` quanh oracle chỉ thu hồi `14.8%` (`val`) và `16.3%` (`test`) (`experiments/results/pa1-portfolio-checks.md`).

### 13. Vì sao phạm vi hiện tại khác với `proposal.md` ban đầu (chưa có 2-opt, chưa có web app, lại thử ML)?

- **Cách giám khảo có thể hỏi:** "Trong đề xuất ban đầu em ghi làm `NN`, `CW`, `2-opt` kèm web app trực quan hóa và không mở rộng sang ML; vì sao báo cáo hôm nay lại tập trung vào học điểm ghép cho CW mà chưa có `2-opt` hay web?"
- **Trả lời gợi ý:** Sau khi hoàn thành lõi C++17, parser, validator độc lập, `NN`, `CW` và lưới tham số ở Sprint 1–2, em trao đổi và thống nhất ưu tiên chiều sâu thực nghiệm cho hướng **Phương án 1 (PA1)** — kiểm định chặt chẽ xem học điểm ghép có cải thiện được bước dựng nghiệm CW hay không. Em chọn cô lập thuần bước dựng nghiệm (chưa ghép `2-opt`) để chẩn đoán chính xác nguyên nhân kết quả âm mà không bị hậu xử lý che lấp, và đã rút ra được baseline danh mục tĩnh `k = 10` rất rẻ. Các phần còn lại theo đúng lộ trình ban đầu (`2-opt` / relocate ở Sprint 4 và lớp web trực quan hóa) sẽ được triển khai ở giai đoạn tiếp theo trên đúng lõi C++ và hợp đồng JSON đã kiểm chứng sẵn này.
- **Slide cần mở:** Slide 4, Slide 13.
- **Nguồn đối chiếu:** `docs/sprints/sprint-03.md`, `docs/roadmap.md`, `docs/research/novelty-review-learned-cw.md`.

### 14. W0 có precision 0.27 mà hơn `p_only` 0.58, vậy `precision@(n − m)` giải thích được gì?

- **Cách giám khảo có thể hỏi:** "Bản thân W0 chỉ có `precision@(n - m) = 0.274` mà vẫn tốt hơn hẳn `p_only` (`0.581`) và `neg_dist` (`0.486`); vậy chỉ số precision đó thực sự giải thích được gì?"
- **Trả lời gợi ý:** Đây chính là lý do em không đặt một ngưỡng precision cố định mà kết luận *precision cao chưa đủ*: theo đồng nhất thức `D = Σ 2·d_0i − Σ s_0`, tổng quãng đường `D` do tổng savings của toàn bộ phép ghép quyết định, không phải AUC gộp hay riêng precision. W0 có precision thấp hơn vì nó chọn nhiều cạnh không nằm trong nghiệm PyVRP, nhưng những cạnh đó vẫn có `s_0` cao (`1,062`/phép ghép); ngược lại `p_only` thiên về ghép sớm các cặp gần kho (`min(d_0i, d_0j)/d̄ = 0.921` vs `0.964`), vừa có savings trung bình thấp hơn (`-1.7%`/phép ghép: `1,044` vs `1,062`) vừa khóa đầu mút sớm khiến thực hiện ít hơn `1.11` phép ghép (`+1.11` tuyến), làm tổng `Σ s_0` giảm `2,104.8` đơn vị. Còn trên cùng họ điểm `freq + noise`, ở `σ = 0.2` cả precision (`TV 0.950`, `TB 0.900`) lẫn `D/D_W0` (`TV 0.981`, `TB 1.027`) đều lệch đuôi về phía xấu, chứng minh CW một lượt cực nhạy với đuôi lỗi ghép sớm.
- **Slide cần mở:** Slide 8, Slide 9.
- **Số liệu hỗ trợ và nguồn:** `w0`: prec `0.2736`, `D/D_W0 = 1.0000`, `52.54` ghép, `Σ s_0 = 55,805.6` (`1,062`/ghép); `p_only`: prec `0.5813`, `D/D_W0 = 1.1582`, `51.43` ghép (`-1.11`), `Σ s_0 = 53,700.8` (`1,044`/ghép, `-1.7%`); `freq_sigma_0.2`: prec TV `0.9502` / TB `0.9001`, `D/D_W0` TV `0.9808` / TB `1.0266` (`experiments/results/pa1-diagnosis.csv`).

### 15. Bỏ phần chạy nhiều lần đi thì danh mục tham lam còn đóng góp bao nhiêu?

- **Cách giám khảo có thể hỏi:** "Nếu tách riêng hiệu ứng chạy 10 lần ra thì bản thân thuật toán chọn danh mục tham lam của em thực chất đóng góp thêm được bao nhiêu phần trăm?"
- **Trả lời gợi ý:** Em tách thẳng bằng cặp con số từ phép đối chứng mô tả `200` danh mục ngẫu nhiên cùng cỡ chứa `W0` trên tập `test`: chạy `10` bộ tham số ngẫu nhiên chứa `W0` đã đóng sẵn **`48.5%`** khoảng trống `W2 → oracle` (`R = 0.9887`), còn việc chọn tham lam trên `train` đóng góp thêm **`+23.3` điểm phần trăm** để đưa lên **`71.8%`** (`R = 0.9837`), nằm dưới hẳn phân vị `5%` của nhóm ngẫu nhiên ở mọi `k ≥ 2`. Như vậy hơn hai phần ba lợi ích (`48.5 / 71.8 ≈ 67.5%`) đến từ cơ chế chạy nhiều cấu hình ("đo"), và khoảng một phần ba (`32.5%`) đến từ việc chọn đúng tập bổ trợ trên `train`.
- **Slide cần mở:** Slide 12, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** `test` (`n = 200`): `W2 = 0.998925`, `oracle = 0.977755`, `random k = 10` `0.988656` (`48.5%`), `greedy k = 10` `0.983733` (`71.8%`, chênh `+23.3` điểm %, dải 5–95% ngẫu nhiên `[0.9860, 0.9927]`) (`experiments/results/pa1-portfolio-checks.md`, `pa1-portfolio-checks.csv`).

### 16. Em đã biết khoảng trống tới oracle trên `test` trước khi nghĩ ra danh mục đúng không?

- **Cách giám khảo có thể hỏi:** "Trong `LOG.md` ngày 14/12 em đã ghi `W2 = 0.9989` và `W1-grid = 0.978` trên `test` trước khi đăng ký nhánh danh mục ngày 15/12; như vậy em đã thấy khoảng trống trên `test` trước khi nghĩ ra danh mục đúng không?"
- **Trả lời gợi ý:** Em thừa nhận thẳng là đúng: trong đợt chạy đánh giá nền ngày 14/12, con số tổng hợp `W2` và `W1-grid` trên `test` đã được ghi trong `LOG.md`, dù tín hiệu khoảng trống lớn đã thấy rõ ngay trên `val` (`0.9973` vs `0.9741`). Để giữ trung thực tuyệt đối với mốc thời gian đó, em không bao giờ gọi danh mục `k = 10` là kết quả xác nhận chốt trước mà luôn gắn nhãn **"phát hiện thăm dò sau Cổng 1"**. Đồng thời, quá trình chọn 10 bộ tham số và bộ chọn `kNN` được cách ly hoàn toàn trên `train`/`val` (không đọc hàng `test` từ `matrix.npz`), khóa cứng trước khi chạy đúng 1 lần trên `test`, và kết quả cùng chiều tiếp tục lặp lại ngoài miền trên `73` bài CVRPLIB A, B, P (`3.00%` vs `4.58%`).
- **Slide cần mở:** Slide 10, Slide 12, Backup Slide 14, Backup Slide 17.
- **Số liệu hỗ trợ và nguồn:** `docs/research/LOG.md` (mục `2026-12-14` ghi nền `W2`/`W1-grid`, mục `2026-12-15` đăng ký nhánh thăm dò và cách ly hàng `test`); `experiments/results/pa1-abp-portfolio.md`.

### 17. `W2` trong giao thức gốc là gì, vì sao đổi sang 3 tham số $(\lambda, \mu, \nu)$?

- **Cách giám khảo có thể hỏi:** "Giao thức gốc ngày 26/11 định nghĩa `W2` là trọng số tuyến tính trên toàn bộ đặc trưng, sao bản chạy lại chỉ là một bộ ba tham số $(\lambda, \mu, \nu)$?"
- **Trả lời gợi ý:** Việc rút gọn `W2` được chốt rõ trong `LOG.md` và `sprint-03.md` vào ngày **14/12/2026** (PR `#67`), **trước khi sinh dữ liệu và trước khi có bất kỳ kết quả `val` nào**, nhằm kịp hoàn tất trọn chuỗi PA1 thu nhỏ trong 1 tuần trước lịch báo cáo môn. Thay vì tối ưu không đạo hàm trên 14 trọng số tuyến tính, em giữ đúng không gian 3 tham số savings kinh điển $(\lambda, \mu, \nu)$ của Altınel & Öncan (chỉ gồm 3 số hạng tuyến tính chính của savings) và tinh chỉnh hoàn toàn trên `train`. Em ghi rõ phần rút gọn này ở Bảng 3.3, Mục 5.7 (Mối đe dọa số 4) và Slide 4; nếu mở rộng sang bản đầy đủ ở giai đoạn sau sẽ khôi phục `W2` trên toàn bộ bộ đặc trưng.
- **Slide cần mở:** Slide 3, Slide 4, Backup Slide 14.
- **Nguồn đối chiếu:** `docs/experiment-protocol.md` (26/11/2026), `docs/research/LOG.md` (`2026-12-14 — Lập Sprint 3 thu nhỏ`), `docs/sprints/sprint-03.md`.

### 18. Nếu `p` có tín hiệu thật, sao `W4` trên `test` không hơn `W0`?

- **Cách giám khảo có thể hỏi:** "Trên `val` em so `w4_best` (`0.9971`) với nhiễu đều (`1.0077`) để nói `p` có tín hiệu thật, nhưng sang `test` thì `W4` lại là `1.0006`, thậm chí không hơn `W0` — vậy tín hiệu đó có thật không?"
- **Trả lời gợi ý:** Em tách rõ hai mức: thứ nhất, ở bài toán **phân loại cạnh**, `p` chắc chắn có tín hiệu (AUC gộp `0.9768`, trên `10-NN` là `0.8905`, cao hơn hẳn `s_0` ở `0.6070`). Thứ hai, đối chứng `w4_best` (`0.9971`) vs `s0_unif` (`1.0077`) diễn ra trên **chính tập `val`** nơi siêu tham số và hệ số `0.1` của `W4` được chọn, nên không tránh khỏi thiên lệch chọn trên `val`. Khi khóa mô hình và đánh giá độc lập trên `test`, `W4` đạt `D/D_W0 = 1.0006` (trung vị `Δ = +0.035%` so với `W0`), chứng tỏ tín hiệu phân loại cạnh đó **không chuyển hóa thành lợi ích lặp lại cho CW trên `test`**.
- **Slide cần mở:** Slide 6, Slide 9.
- **Số liệu hỗ trợ và nguồn:** `experiments/results/pa1-diagnosis.md` (`AUC 10-NN: 0.8905 vs 0.6070`, `s0_unif = 1.0077`, `w4_best = 0.9971`); `experiments/results/pa1-final-test.md` (`W4` trên `test`: `D/D_W0 = 1.0006`, `Δ vs W0 = +0.035%`, `Holm p = 1.0000`).

### 19. Hình 4.3 (`G-test-0094`) lấy từ `test`, vậy có dùng `test` để chẩn đoán không?

- **Cách giám khảo có thể hỏi:** "Mục 4.2 em ghi chẩn đoán chỉ trên `val`, nhưng Hình 4.3 ngay trong mục đó lại vẽ bài `G-test-0094` từ tập `test`; vậy em có dùng tập `test` để chẩn đoán hay chọn mô hình không?"
- **Trả lời gợi ý:** Không ạ. Toàn bộ phần định lượng chẩn đoán (bổ đề `best_edges` `100/100`, 13 biến thể `precision@(n - m)`, AUC `10-NN`, đối chứng nhiễu đều và thống kê khoảng cách tới kho của 2,201 dương giả) chạy **100% trên 100 bài `val`**, thực hiện ở PR `#79` trước khi chạy đánh giá cuối trên `test` (PR `#84`). Riêng Hình 4.3 (`G-test-0094-n49-k13`) được vẽ ở PR `#90` **sau khi** toàn bộ cấu hình đã khóa và đánh giá xong trên `test`, chỉ để minh họa trực quan hậu đánh giá (chọn tất định bài có `n ≤ 60` gần trung vị chênh lệch `W4` vs `portfolio k = 10` nhất), hoàn toàn không dùng để chọn hay chỉnh bất kỳ mô hình nào.
- **Slide cần mở:** Slide 7, Slide 9.
- **Nguồn đối chiếu:** `docs/research/LOG.md` (PR `#79` chẩn đoán trên `val`, PR `#84` chạy `test`, PR `#90` vẽ hình minh họa hậu đánh giá).

## Phần 3: Những câu không nên nói

- **Tránh nói:** "Học điểm cạnh không giúp ích gì cho Clarke–Wright." — **Lý do & cách sửa:** Mới thử 1 họ mô hình (`HistGradientBoostingClassifier`), 14 đặc trưng, 2 công thức ghép điểm, không local search và 1 phân phối sinh. Hãy nói: *"Cấu hình W4 hiện tại không tốt hơn W2 trên 200 bài test sinh."*
- **Tránh nói:** "W4 kém hơn W2" (hoặc "W4 hơn W2"). — **Lý do & cách sửa:** W4 chắc chắn không đạt mục tiêu hơn W2 (`+0.104%`, ngưỡng `-0.5%` ngoài CI 95%), nhưng kiểm định dấu hai phía trên `88/107` cặp không hòa cho `p = 0.197`, chưa đủ kết luận kém hơn có ý nghĩa thống kê. Hãy nói: *"W4 không tốt hơn W2."*
- **Tránh nói:** "Danh mục `k = 10` là phương pháp đề xuất mới đã được xác nhận cho CVRPLIB." — **Lý do & cách sửa:** Đây là phát hiện thăm dò sau Cổng 1 (ngoài giao thức gốc), ý tưởng savings tham số hóa và chạy CW nhiều lượt đã có trong tài liệu (Altınel & Öncan 2005; Juan et al. 2011), và số liệu trên A, B, P chỉ mang tính mô tả ngoài miền. Hãy nói: *"Phát hiện thăm dò sau Cổng 1: một baseline rẻ mà các cách học cho CW nên đặt làm mốc so sánh."*
- **Tránh nói:** "W4 chậm hơn danh mục 5 lần (`8.56 ms` vs `1.56 ms`) nên thua về tốc độ thuật toán." — **Lý do & cách sửa:** So sánh khác ngôn ngữ: `8.56 ms` của W4 gồm `8.38 ms` phụ phí Python (trích đặc trưng, suy luận, ghi CSV), trong khi danh mục chạy thuần C++. Kết luận cũng không cần đến tốc độ vì W4 đã không hơn W2 về chất lượng.
- **Tránh nói:** "Gap của danh mục là `3.49%` (hay oracle `2.85%`) so với nghiệm tối ưu." — **Lý do & cách sửa:** Mốc tham chiếu trên bộ sinh là PyVRP chạy 3 seed ngắn (`2 + 0.05n` s/seed), không phải nghiệm tối ưu đã chứng minh. Hãy luôn nói: *"Gap so với PyVRP 3 seed ngắn — là cận dưới của gap so với tối ưu."*
- **Tránh nói:** "Còn `28%` khoảng trống tới oracle để mô hình học tiếp" hoặc "Kết quả giữ nguyên sau 2-opt và đúng cho mọi `n < 100`." — **Lý do & cách sửa:** Lưới `W1-grid` chạy được thật (`671 ms`), phần `28%` còn lại chủ yếu là dao động gồ ghề khó đoán (sai `±0.1` đã mất phần lớn lợi ích), và thực nghiệm chưa có local search (`2-opt`) cũng như mới chạy ở quy mô thu nhỏ `500/100/200`.
