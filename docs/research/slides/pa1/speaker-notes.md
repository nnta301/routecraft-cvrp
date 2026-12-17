# Ghi chú thuyết trình cho bộ slide báo cáo PA1

- Tổng thời lượng trình bày dự kiến (Slide 1–13): **14 phút 00 giây** (nằm trong khung 12–15 phút).
- Thông điệp cốt lõi một câu: điểm cạnh học máy phân biệt cạnh tốt rất chính xác nhưng không giúp Clarke–Wright tốt hơn savings đã tune; chẩn đoán định lượng chỉ rõ nguyên nhân; và phân tích thăm dò sau Cổng 1 cho thấy với một thủ tục rẻ như CW, "đo" bằng một danh mục tĩnh nhỏ hiệu quả hơn "đoán" cấu hình từ đặc trưng.
- Phân bổ thời lượng: mở đầu và giao thức `3:30`, kết quả âm chốt trước và chẩn đoán `6:00`, thăm dò sau Cổng 1 `3:15`, kết luận và giới hạn `1:15`.

## Phần 1: Lời nói từng slide

### Slide 1: Học điểm ghép cho Clarke–Wright trong CVRP: kết quả âm và một baseline rẻ

- **Thời lượng gợi ý:** 0:40 (tổng tích lũy: 0:40)
- **Lời nói gợi ý:**
  - Chào thầy cô và mọi người; hôm nay em trình bày báo cáo PA1 ở quy mô thu nhỏ về việc dùng điểm cạnh học máy để sắp lại thứ tự ghép cho thuật toán Clarke–Wright trong bài toán CVRP.
  - Ngay từ tiêu đề em xin đặt kết quả âm lên trước: bộ phân loại cạnh của chúng em phân biệt cạnh thuộc nghiệm tốt rất chính xác, nhưng khi đưa vào Clarke–Wright thì không làm quãng đường ngắn hơn hàm savings đã tune.
  - Sau khi chẩn đoán rõ vì sao mô hình học không thắng, một phân tích thăm dò tiếp theo lại chỉ ra một bài học thực dụng: vì Clarke–Wright chạy rất rẻ, "đo" trực tiếp trên một danh mục nhỏ gồm vài bộ tham số hiệu quả hơn cố "đoán" cấu hình riêng cho từng bài.
  - Bài trình bày sẽ đi qua bốn chặng: đặt bài toán và giao thức chốt trước, kết quả âm, chẩn đoán nguyên nhân, và phần thăm dò danh mục kèm giới hạn tuyên bố.
- **Con số cần đọc đúng:** Không có số liệu thực nghiệm trên trang tiêu đề (chỉ nêu đúng phạm vi PA1 quy mô thu nhỏ, mốc 12/2026).
- **Câu chuyển slide:** Trước khi vào kết quả, em xin nhắc lại rất nhanh cơ chế của Clarke–Wright song song để thấy vì sao chỉ đổi thứ tự ghép đã đủ thay đổi toàn bộ nghiệm.

### Slide 2: CVRP và Clarke–Wright song song: thứ tự ghép quyết định nghiệm

- **Thời lượng gợi ý:** 0:50 (tổng tích lũy: 1:30)
- **Lời nói gợi ý:**
  - Chúng em xét bài toán CVRP cơ sở: một kho duy nhất đánh số 0, n khách hàng có nhu cầu q_i, sức chứa xe Q, không giới hạn số xe, và khoảng cách EUC_2D làm tròn nguyên từng cạnh trước khi cộng.
  - Nhìn sang sơ đồ bên phải: Clarke–Wright song song bắt đầu từ n tuyến sao rời nhau đi từ kho tới từng khách rồi quay về, với tổng chi phí ban đầu là tổng 2 d_0i.
  - Thuật toán tính điểm tiết kiệm savings s_ij = d_0i + d_0j - d_ij cho mọi cặp khách hàng, sắp giảm dần các cặp có s_ij > 0, rồi duyệt đúng một lượt để ghép hai đầu mút khác tuyến miễn là tổng tải không vượt Q — như bước ghép cặp (2, 3) trên hình.
  - Điểm mấu chốt nằm ở khung công thức phía dưới và hộp xanh bên trái: tổng quãng đường bằng chi phí tuyến sao trừ đi tổng savings của các phép ghép được chọn, và vì CW ghép tham lam không hoàn tác, chỉ cần thay đổi thứ tự duyệt cặp là nghiệm cuối đã khác hẳn.
- **Con số cần đọc đúng:** Kho đánh số `0`, ví dụ minh họa `Q = 10` và `q_i ≤ 4`, duyệt `1` lượt không hoàn tác.
- **Câu chuyển slide:** Dựa đúng trên cơ chế đó, trong PA1 chúng em giữ nguyên bộ khung C++ này và chỉ thay hàm điểm dùng để sắp thứ tự cặp ứng viên.

### Slide 3: PA1 chỉ thay hàm điểm ghép: W0, W1-grid, W2 và W4

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 2:30)
- **Lời nói gợi ý:**
  - Mọi phương pháp trên bảng đều chạy chung một cài đặt Clarke–Wright song song bằng C++, chỉ nhận cặp có s_0 > 0 và phá hòa tất định theo thứ tự chỉ số (i, j); khác biệt duy nhất là công thức sắp thứ tự.
  - Hàng đầu là W0, savings cổ điển không tham số; hàng hai là W1-grid, quét 8,820 bộ tham số (λ, μ, ν) theo từng instance — đây là cận trên oracle để đo dư địa của họ savings tham số hóa, không phải thuật toán chạy một lượt.
  - Hàng ba là W2, đường cơ sở thực tế gồm một bộ tham số toàn cục cố định (1.169, 0.165, 1.141) tìm bằng random search trên tập train.
  - Hàng bốn là W4, phương pháp học điểm cạnh dùng bộ phân loại HistGradientBoostingClassifier với 14 đặc trưng cạnh để dự đoán xác suất p(i, j), rồi cộng vào savings chuẩn hóa với hệ số 0.1 đã khóa trên tập val.
  - Nhìn xuống khung đỏ cuối slide: đây chính là nghịch lý mở đầu — bộ phân loại p đạt AUC gộp 0.977 trên val, rất cao, nên câu hỏi chốt trước là liệu W4 có rút ngắn quãng đường hơn W2 không.
- **Con số cần đọc đúng:** `8,820` bộ lưới (`λ ∈ [0.1, 2.0]`, `μ, ν ∈ [0, 2.0]`, bước `0.1`); W2 `(1.169, 0.165, 1.141)`; W4 hệ số `0.1`, `depth = 3`, `iter = 200`, `14` đặc trưng cạnh; AUC gộp `= 0.977`.
- **Câu chuyển slide:** Trước khi xem W4 thắng hay thua, em xin trình bày thẳng giao thức đã chốt trước và những phần thu nhỏ của đợt chạy Sprint 3 để đặt đúng phạm vi diễn giải.

### Slide 4: Giao thức chốt trước và phạm vi thu nhỏ của Sprint 3

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 3:30)
- **Lời nói gợi ý:**
  - Để tránh hiện tượng thấy kết quả rồi mới đặt ngưỡng, giao thức được chốt trước từ ngày 26/11/2026; bảng trên so sánh song song bản đầy đủ và bản thu nhỏ mà Sprint 3 đã chạy xong để kịp báo cáo môn.
  - Có bốn điểm thu nhỏ cần nói rõ ngay từ đầu: kích thước bộ sinh kiểu X rút về 500 train, 100 val và 200 test với n từ 20 đến 99; nhãn huấn luyện và mốc tham chiếu dùng PyVRP chạy 3 seed ngắn nên mọi con số gap chỉ là cận dưới so với nghiệm tối ưu; bài này chưa chạy local search như 2-opt; và W4 chưa chạy lên 73 bài chuẩn CVRPLIB A, B, P vì dừng đúng theo cổng kiểm soát.
  - Nhìn hai khung xanh ở dưới: Cổng dừng 1 yêu cầu trên 100 bài val, trung vị cải thiện của W4 so với W2 phải đạt ít nhất 0.3%, nếu dưới ngưỡng thì khóa mô hình và báo cáo kết quả âm — chúng em cũng không dùng vòng thử đặc trưng bổ sung sau Cổng 1.
  - Về tiêu chí thành công chốt trước: Tiêu chí 1 đòi hỏi trung vị Δ ≤ -0.5%, Holm p < 0.05 và thắng ít nhất 60% cặp không hòa; còn Tiêu chí 2 nói rằng nếu cùng ngân sách thời gian mà W4 thua lưới quá 0.2% thì với n < 100 chạy lưới là đủ.
- **Con số cần đọc đúng:** Chốt trước `26/11/2026`; đầy đủ `~2,000 / 300 / 500` vs thu nhỏ `500 / 100 / 200` (`n ∈ [20, 99]`); PyVRP `3` seed (`2 + 0.05n` s/seed); `73` bài A ∪ B ∪ P; Cổng 1 ngưỡng `0.3%` trên `val` (`n = 100`); Tiêu chí 1: TV `Δ ≤ -0.5%`, Holm `p < 0.05`, thắng `≥ 60%`; Tiêu chí 2: `≤ +0.2%`.
- **Câu chuyển slide:** Áp đúng Cổng 1 đó lên 100 bài tập kiểm định val, kết quả ra sao?

### Slide 5: Kết quả chốt trước: Cổng 1 trên tập kiểm định (val) không đạt

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 4:45)
- **Lời nói gợi ý:**
  - Trên toàn bộ 100 bài val có đủ tham chiếu PyVRP, nhìn bảng trên bên trái: W0 có gap trung bình 5.38%, W2 giảm nhẹ xuống 5.06% với tỉ số D/D_W0 là 0.9973, còn W4 gần như đứng yên ở 5.03% và 0.9971.
  - Chuyển xuống dòng in đậm ở bảng so sánh theo cặp bên dưới: so trực tiếp W4 với W2, trung vị chênh lệch Δ bằng đúng +0.000%, tỉ lệ thắng/hòa/thua là 48/6/46, gần như tung đồng xu, với Wilcoxon một phía p = 0.259 và Holm p = 0.776.
  - Vì vậy nhìn khung đỏ bên phải: Cổng 1 không đạt rõ ràng so với ngưỡng 0.3%; theo đúng giao thức, chúng em khóa cứng mô hình W4 tại đây, không tinh chỉnh thêm đặc trưng và không đưa W4 lên A, B, P.
  - Tuy nhiên, nhìn khung xanh góc dưới phải lại thấy hai tín hiệu rất đáng chú ý: một bộ tham số chung như W2 gần như chẳng hơn W0 bao nhiêu, nhưng khoảng cách từ W2 tới cận trên lưới W1-grid — gap 2.59% và D/D_W0 bằng 0.9741 — lại rộng tới khoảng 2.3% quãng đường.
- **Con số cần đọc đúng:** `val` (`n = 100`, `100/100` ref); gap TB: W0 `5.38%`, W2 `5.06%`, W4 `5.03%`, W1-grid `2.59%`; `D/D_W0` TB: W2 `0.9973`, W4 `0.9971`, W1-grid `0.9741`; W4 vs W2: TV `Δ = +0.000%` (CI `[-0.285, +0.088]%`), `48/6/46`, Wilcoxon `p = 0.259`, Holm `p = 0.776`; khoảng trống W2 → W1-grid `≈ 2.3%`.
- **Câu chuyển slide:** Mô hình W4 đã khóa đó được đưa sang tập kiểm tra test gồm 200 bài và chạy đúng một lần để kiểm chứng kết quả âm.

### Slide 6: Tập kiểm tra đã khóa (test, n = 200, chạy 1 lần): W4 không hơn W2

- **Thời lượng gợi ý:** 1:25 (tổng tích lũy: 6:10)
- **Lời nói gợi ý:**
  - Bảng trên là kết quả chạy đúng một lần trên 200 bài test, có kèm khoảng tin cậy 95% bootstrap theo instance.
  - Nhìn dòng in đậm của W4: gap trung bình là 5.28% so với 5.11% của W2, trung vị Δ của W4 so với W2 là +0.104% với khoảng tin cậy 95% từ -0.038% đến +0.232%, thắng 88, hòa 5, thua 107 và Holm p = 1.000.
  - Ý nghĩa quan trọng nhất nằm ở khung đỏ bên trái: ngưỡng mục tiêu -0.5% của Tiêu chí 1 nằm hoàn toàn bên ngoài khoảng tin cậy 95%, cách cận dưới tới 0.46 điểm phần trăm, nên ta khẳng định chắc chắn W4 không tốt hơn W2; nhưng ta cũng không nói "W4 kém hơn W2" vì kiểm định dấu hai phía trên 88/107 cặp không hòa cho p = 0.197.
  - Ở dòng tiếp theo, phiên bản thăm dò cộng thẳng 0.1·p vào savings của W2 cũng không lặp lại được tín hiệu yếu trên val: trung vị Δ là +0.125%, Holm p = 1.000.
  - Nhìn khung xanh bên phải: W4 thua rất sâu so với W1-grid — gap 5.28% đối đầu 2.85%, thua 182 trên 200 bài — nên kết luận dự phòng của Tiêu chí 2 gần như chắc được kích hoạt; đồng thời lưu ý con số 8.56 ms của W4 gồm 8.38 ms phụ phí Python nên không dùng để so tốc độ thuật toán trực tiếp với C++.
- **Con số cần đọc đúng:** `test` (`n = 200`); W2 gap TB `5.11%` (`0.9989`, `0.15 ms`); W4 gap TB `5.28%` (`1.0006`, TV `Δ = +0.104%`, CI `[-0.038, +0.232]%`, `88/5/107`, Holm `p = 1.000`, `8.56 ms`, phụ phí Python `8.38 ms`); `-0.5%` cách cận dưới CI `0.46` điểm %; sign test 2 phía `p = 0.197`; `W2 + 0.1·p`: TV `Δ = +0.125%`, `84/5/111`, Holm `p = 1.000`; W1-grid: gap `2.85%`, `0.9778`, `671.0 ms`, W4 vs W1-grid TV `Δ = +1.712%`, `15/3/182`.
- **Câu chuyển slide:** Câu hỏi tự nhiên đặt ra ngay lúc này là: một bộ phân loại có AUC tới 0.977 mà chạy CW lại không thắng nổi W2 — liệu có lỗi cài đặt hay có cơ chế thuật toán nào đứng sau?

### Slide 7: Chẩn đoán (1/3): đường ống đúng — bổ đề và kiểm chứng 100/100

- **Thời lượng gợi ý:** 0:50 (tổng tích lũy: 7:00)
- **Lời nói gợi ý:**
  - Trước khi đổ lỗi cho mô hình, bước đầu tiên trong chẩn đoán trên 100 bài val là loại trừ triệt để nghi ngờ lỗi kỹ thuật, như lệch chỉ số đỉnh giữa Python và C++ hay sai hàm đọc điểm.
  - Nhìn sơ đồ luồng ở trên và hộp xanh lá phía dưới: chúng em dùng một bổ đề đơn giản gọi là best_edges — nếu xếp toàn bộ cạnh khách–khách của nghiệm PyVRP lên đầu danh sách, mọi phép ghép đó đều khả thi nên CW bắt buộc phải tái lập chi phí nhỏ hơn hoặc bằng PyVRP.
  - Kết quả kiểm tra ở khung trái: best_edges khớp tuyệt đối 100 trên 100 bài val, không có bài nào vượt chi phí PyVRP, D/D_PyVRP bằng đúng 1.0000; không có cạnh nào trong 5,275 cạnh lời giải có s_0 ≤ 0; và đồng nhất thức savings khớp với sai số bằng 0 trên cả 2,800 lượt chạy chẩn đoán.
  - Ngoài ra ở khung phải, khi sắp theo tần suất cạnh thật của nhãn PyVRP chưa nhiễu (freq, σ = 0), CW đạt D/D_W0 = 0.960 — chứng tỏ nhãn 3 seed PyVRP không phải nút thắt, mà vấn đề nằm ở chất lượng thứ hạng của xác suất dự đoán p.
- **Con số cần đọc đúng:** `best_edges` khớp `100/100` bài `val`, `0/100` bài có `D > D_PyVRP`, `D/D_PyVRP = 1.0000`; `0/5,275` cạnh có `s_0 ≤ 0`; sai số đồng nhất thức `= 0` trên `2,800/2,800` lượt chạy; `freq (σ = 0)` đạt `D/D_W0 = 0.960` (`D/D_PyVRP = 1.011`).
- **Câu chuyển slide:** Đường ống đã sạch và nhãn cũng đủ tốt, vậy độ chính xác của p còn thiếu bao nhiêu để CW một lượt thật sự hưởng lợi?

### Slide 8: Chẩn đoán (2/3): ngưỡng precision@(n – m) cần ≈ 0.9, p chỉ đạt 0.58

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 8:15)
- **Lời nói gợi ý:**
  - Hình bên trái là kết quả chẩn đoán then chốt nhất của phần kết quả âm: trục ngang là độ chính xác cạnh ở đầu danh sách precision@(n - m), còn trục dọc là tỉ số quãng đường D/D_W0 với vạch đứt nét ngang ở 1.0 là mốc W0 — càng thấp càng tốt.
  - Hãy nhìn đường màu xanh dương đi từ góc dưới bên phải lên trên: khi dùng tần suất cạnh thật không nhiễu freq (σ = 0), precision là 0.946 và quãng đường giảm xuống 0.960; nhưng chỉ cần thêm một chút nhiễu Gaussian σ = 0.2, precision vẫn rất cao ở mức 0.900 và AUC tới 0.990 mà đường xanh đã nhảy vọt lên trên vạch 1.0, thành 1.027 — tệ hơn W0.
  - Khi tăng nhiễu lên σ = 0.3, precision còn 0.737 thì chi phí đã vọt tới 1.410; đó là cơ chế M4: CW tham lam một lượt không có cách nào sửa vài phép ghép sai sớm ở đầu danh sách.
  - Bây giờ nhìn dấu cộng màu cam p_only ở giữa hình: p chỉ đạt precision 0.581, tuy cao gấp 2.1 lần W0 nhưng vẫn rơi xa ngưỡng cần thiết, khiến p_only dài hơn W0 tới 15.8% và thêm trung bình 1.11 tuyến.
  - Đổi phần đuôi p < 0.8 về lại savings s_0 (two_phase_0.8) cắt được tới 88% phần thiệt hại đó (từ 1.158 xuống 1.019), giải thích vì sao cấu hình w4_best — hình thoi vàng sát góc trái — buộc phải co trọng số của p xuống 0.1 như một nhiễu nhỏ quanh s_0.
- **Con số cần đọc đúng:** `freq (σ = 0)`: prec `0.946`, `D/D_W0 = 0.960`; `σ = 0.2`: prec `0.900`, AUC `0.990`, `D/D_W0 = 1.027`; `σ = 0.3`: prec `0.737`, `D/D_W0 = 1.410`; `p_only`: prec `0.581` (gấp `2.1×` W0 `0.274`), `D/D_W0 = 1.158` (`+15.8%`, `+1.11` tuyến); `two_phase_0.8` cắt `88%` thiệt hại (`1.158 → 1.019`); ngưỡng chỉ dấu `≈ 0.9`.
- **Câu chuyển slide:** Nhưng tại sao một mô hình có AUC gộp tới 0.977 lại chỉ đạt precision đầu danh sách 0.581, và những cặp dự đoán sai đó nằm ở đâu trên bản đồ?

### Slide 9: Chẩn đoán (3/3): AUC gộp 0.977 vs 0.89 trên 10-NN; dương giả gần kho

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 9:30)
- **Lời nói gợi ý:**
  - Slide này giải thích nốt nghịch lý AUC bằng ba mảnh ghép ở cột trái và một bài minh họa ở cột phải.
  - Thứ nhất là cơ chế M1: trong hơn 211,510 cặp ứng viên trên val, đa số là các cặp khách hàng ở rất xa nhau nên bộ phân loại dễ dàng loại sạch, đẩy AUC gộp lên 0.977; nhưng khi thu hẹp vào đúng nhóm 10 láng giềng gần nhất 10-NN — chiếm 17.6% số cặp, nơi các phép ghép thật sự cạnh tranh — thì AUC của p tụt xuống chỉ còn 0.891.
  - Thứ hai là cơ chế M2: khi xếp thuần theo khoảng cách âm -d_ij, D/D_W0 bằng 1.122 và có kiểu phình số tuyến rất giống p_only (1.158); kiểm tra 2,201 cạnh dương giả trong top (n - m) của p_only cho thấy khoảng cách tới kho chuẩn hóa thấp hơn cạnh đúng (0.921 so với 0.964), nghĩa là p bỏ quên số hạng kho trong savings và hay ghép sớm các cặp gần kho vốn tiết kiệm rất ít.
  - Thứ ba, khi thay p bằng nhiễu đều trong đối chứng s0_unif, kết quả tụt thành 1.0077 so với 0.9971 của w4_best — khẳng định p có tín hiệu thật, chỉ là không thêm được gì vượt trên W2 (0.9973).
  - Nhìn hình minh họa bên phải trên một bài test chọn tất định gần trung vị cải thiện: ở panel trái của W4, 16 đoạn nét đứt xám là các cạnh dương giả trong top-36 theo p, nhiều đoạn tụ ngay quanh ngôi sao đỏ là kho ở góc dưới phải; W4 cho D = 21341 (+0.12% so với W0) trong khi danh mục k = 10 ở panel phải cho D = 21028 (-1.35% so với W0).
- **Con số cần đọc đúng:** `211,510` cặp (`val`), AUC gộp `p = 0.977` (`0.9768`) vs `s_0 = 0.790`; `10-NN`: `37,210` cặp (`17.6%`), AUC `p = 0.891` (`0.8905`); `neg_dist`: `1.122` (`m = 9.86`) vs `p_only`: `1.158` (`m = 10.15`); `2,201/5,275` dương giả, `min(d_0i, d_0j)/d̄`: `0.921` vs `0.964`; `s0_unif = 1.0077` vs `w4_best = 0.9971` vs W2 `0.9973`; hình `G-test-0094-n49-k13`: `16` cạnh dương giả trong top-36 (`D = 21341` vs `21028`).
- **Câu chuyển slide:** Tới đây phần kết quả âm chốt trước và chẩn đoán đã khép lại; từ slide sau em bước sang phần phân tích thăm dò sau Cổng 1 để trả lời câu hỏi còn bỏ ngỏ: khoảng trống 2.3% từ W2 tới lưới W1-grid liệu có khai thác được không?

### Slide 10: Thăm dò sau Cổng 1: mặt đáp ứng (λ, μ, ν) gồ ghề quanh oracle

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 10:30)
- **Lời nói gợi ý:**
  - Em xin nhấn mạnh khung cảnh báo đỏ trên cùng: từ slide 10 đến slide 12 là phân tích thăm dò sau Cổng 1, nằm ngoài giao thức gốc; dù vậy, mọi cấu hình đều được khai báo trước trong LOG.md, chọn và khóa hoàn toàn trên train/val rồi mới chạy đúng một lần trên test.
  - Để xem liệu có thể học một bộ chọn dự đoán tham số (λ, μ, ν) cho từng bài hay không, mời thầy cô nhìn hai bản đồ nhiệt ở giữa: mỗi ô là tỉ số R = D/D_W0 theo (λ, μ) tại lát cắt ν_oracle = 0 cho hai bài test, màu tím đậm là tốt còn màu vàng là rất tệ.
  - Có hai hiện tượng đập ngay vào mắt: thứ nhất, vị trí ngôi sao đỏ oracle nhảy rất xa giữa hai bài — từ rìa phải (2.0, 1.0) ở bài trái sang (0.6, 0.7) ở bài phải; thứ hai, quanh ngôi sao đỏ là những ô màu sáng hơn xen kẽ rời rạc chứ không phải một thung lũng trơn rộng.
  - Con số đo độ bền cục bộ ở dòng cuối lượng hóa điều đó: chỉ cần lệch đúng một bước lưới ±0.1 quanh oracle, R trung bình đã nhảy từ 0.9741 lên 0.9938 trên val và từ 0.9778 lên 0.9955 trên test — tức đoán gần đúng oracle trong sai số ±0.1 cũng chỉ thu hồi được khoảng 14.8% đến 16.3% khoảng trống từ W2 tới oracle.
- **Con số cần đọc đúng:** Lát cắt `ν_oracle = 0.0`; dịch `±0.1` (TB `16.6–17.1` láng giềng): `val` `0.9741 → 0.9938` (`+0.0198`), `test` `0.9778 → 0.9955` (`+0.0177`); thu hồi khoảng trống `W2 → oracle`: `14.8%` (`val`) và `16.3%` (`test`).
- **Câu chuyển slide:** Khi bề mặt đáp ứng gồ ghề tới mức lệch ±0.1 chỉ còn thu hồi 14.8%–16.3% khoảng trống, điều gì xảy ra nếu ta đặt trực diện hai chiến lược "đoán" một cấu hình và "đo" nhiều cấu hình lên bàn cân?

### Slide 11: "Đoán" hay "đo"? Bộ chọn thất bại, danh mục tĩnh thắng trên val

- **Thời lượng gợi ý:** 1:00 (tổng tích lũy: 11:30)
- **Lời nói gợi ý:**
  - Từ ma trận chi phí 500 bài train nhân 8,820 cấu hình lưới, trên 100 bài val chúng em so hai hướng: "đoán" cấu hình bằng các bộ chọn từ 11 đặc trưng bài toán (ứng viên thắng 5-fold CV là kNN với k = 20, K = 64) và "đo" bằng một danh mục tĩnh chọn tham lam gồm k bộ cố định, bắt đầu từ W0 rồi lấy nghiệm ngắn nhất.
  - Nhìn nửa trên của bảng — mọi cách chỉ đoán đúng 1 bộ tham số đều thất bại trước W2 ở trung vị: gán theo 27 lớp cấu trúc bài (0.9983), lấy bộ của bài train gần nhất (1.0017, còn tệ hơn W0), hay kể cả bộ chọn kNN top-1 (0.9940, trung vị cải thiện +0.00%, thắng/thua 46/44).
  - Bây giờ nhìn đường kẻ ngang tách sang nửa dưới: ở đúng cùng ngân sách 3 lượt CW, danh mục tĩnh k = 3 đạt mean R = 0.9888, cải thiện trung vị +0.51% so với W2 và khép 36.7% khoảng trống — nhỉnh hơn cả bộ chọn kNN top-3 (+0.28%) dù hoàn toàn không tốn bước trích đặc trưng.
  - Tăng lên danh mục tĩnh k = 10, kết quả vọt lên mean R = 0.9818, cải thiện trung vị +0.82%, thắng 77/11/12 trước W2 và khép 66.6% khoảng trống tới oracle.
- **Con số cần đọc đúng:** Ma trận `500 × 8,820` (`train`), đánh giá trên `val` (`n = 100`); `per_class`: `0.9983`, `nn_transfer`: `1.0017`, `selector top-1`: `0.9940` (`+0.00%`, `46/10/44`); `selector top-3`: `0.9890` (`+0.28%`, `+35.6%`) vs `portfolio k = 3`: `0.9888` (`+0.51%`, `65/12/23`, `+36.7%`); `portfolio k = 10`: `0.9818` (`+0.82%`, `77/11/12`, `+66.6%`); `k = 128` (`1.45%` lưới): `0.9754` (`+94.4%`).
- **Câu chuyển slide:** Chúng em khóa toàn bộ bộ chọn và danh mục đó từ train/val để đánh giá một lần duy nhất trên 200 bài test, đồng thời chạy các phép đối chứng xem lợi ích có thật sự đến từ việc chọn đúng bộ tham số hay không.

### Slide 12: Danh mục trên test (thăm dò): k = 10 đóng 72% khoảng trống trong 1.6 ms

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 12:45)
- **Lời nói gợi ý:**
  - Nhìn bảng bên trái trên 200 bài test: selector top-1 một lần nữa đứng ngang W2 (trung vị Δ +0.01%), còn danh mục tĩnh k = 10 giảm gap trung bình từ 5.11% của W2 xuống 3.49%, đạt R = 0.9837, trung vị Δ = -0.81%, thắng 160/22/18 với Holm p = 2.3e-26.
  - Chỉ trong 1.56 ms chạy thuần C++, danh mục k = 10 đóng được 71.8% khoảng trống từ W2 tới oracle — rẻ hơn chạy cả lưới khoảng 430 lần — và dẫn đầu trên cả 9/9 nhóm theo kích thước n, vị trí kho và phân bố khách.
  - Để trả lời câu hỏi liệu đây có chỉ là hiệu ứng chạy nhiều lần hay không, mời nhìn biểu đồ bên phải: đường xanh dương liền của danh mục tham lam nằm hẳn dưới vùng cam nhạt là dải 5–95% của 200 tập ngẫu nhiên chứa W0 ở mọi k ≥ 2 (tại k = 10 là 0.9837 so với trung bình ngẫu nhiên 0.9887).
  - Cũng trên hình, đường chấm đứng tại k = 56 (khoảng 8.54 ms, ngang thời gian trung vị 8.56 ms của W4) cho thấy danh mục rơi sát oracle ở 0.9799, ngắn hơn W4 tới -1.48% trung vị và thắng 177 trên 200 bài.
  - Cuối cùng ở khung xanh góc dưới phải, như một kiểm tra ngoài miền chỉ mang tính mô tả trên 73 bài CVRPLIB A, B, P mà không chỉnh lại gì, danh mục k = 10 cũng giảm gap trung bình so với BKS từ 4.58% của W2 xuống 3.00% và thắng 60/11/2.
- **Con số cần đọc đúng:** `portfolio k = 10` (`test`): gap `3.49%`, `R = 0.9837`, TV `Δ = -0.81%`, `160/22/18`, `1.56 ms`, Holm `p = 2.3e-26`, đóng `71.8%` khoảng trống, rẻ hơn lưới `≈ 430×`, dẫn `9/9` nhóm; so ngẫu nhiên (`200` tập): `0.9837` vs `0.9887 [0.9860, 0.9927]`; ngang ngân sách W4 (`k = 56`, `8.54 ms`): `R = 0.9799`, TV `Δ = -1.48% [-1.67, -1.23]%`, `177/3/20`; CVRPLIB A/B/P (`73` bài, mô tả): gap TB từ `5.42%` (W0) / `4.58%` (W2) xuống `3.00%` (`60/11/2`, TV `Δ = -1.13%`, oracle `2.00%`).
- **Câu chuyển slide:** Khép lại bài trình bày, em xin tóm gọn thật rành mạch những gì chúng em được phép khẳng định, những gì tuyệt đối không tuyên bố quá mức, và hướng đi tiếp theo.

### Slide 13: Kết luận: phạm vi tuyên bố, liên hệ tài liệu và bước tiếp theo

- **Thời lượng gợi ý:** 1:15 (tổng tích lũy: 14:00)
- **Lời nói gợi ý:**
  - Bên cột trái là ba điều chúng em rút ra một cách có cơ sở, đặt kết quả âm lên đầu: thứ nhất, theo giao thức chốt trước trên 200 bài test, W4 không hơn W2 và ngưỡng -0.5% nằm ngoài khoảng tin cậy 95%; thứ hai, chẩn đoán cho thấy với CW một lượt thì thứ hạng đầu danh sách precision@(n - m) cỡ 0.9 trở lên quan trọng hơn nhiều so với AUC gộp; thứ ba, phát hiện thăm dò chỉ ra lợi ích tune theo instance khó đoán từ đặc trưng nhưng thu hồi được phần lớn bằng một danh mục nhỏ k = 10 — đây là một baseline rất rẻ mà bất kỳ phương pháp học nào cho CW cũng nên đặt làm mốc so sánh.
  - Về liên hệ tài liệu ngay bên dưới: kết quả này không mâu thuẫn với Legrand et al. (2021) vì họ so với W0 và có 2-opt, SubLists, chúng em bổ sung phép so với savings đã tune; độ lệch AUC–quãng đường phù hợp với động cơ tối ưu trực tiếp của Hamada và Kashima (2026) dù chúng em chưa thử RL; và chúng em không tuyên bố mới về bản thân ý tưởng savings tham số hóa hay danh mục vốn đã có từ Paessens (1988) và Battarra (2008).
  - Sang khung đỏ bên phải, chúng em giữ bốn ranh giới không khẳng định: không kết luận học điểm cạnh vô ích nói chung cho CW, không lấy tốc độ Python của W4 so với C++ làm chứng cứ thuật toán, không gọi danh mục là phương pháp mới đã xác nhận trên bộ chuẩn, và không gọi gap so với PyVRP ngắn là gap so với tối ưu hay cho rằng chênh lệch giữ nguyên sau 2-opt.
  - Bước tiếp theo rất rõ ở khung dưới phải: ưu tiên số một là thêm local search (2-opt và relocate) xem chênh lệch ở bước dựng nghiệm còn giữ lại bao nhiêu; thứ hai là chạy quy mô đầy đủ với nhãn mạnh hơn và kiểm định chuẩn trên A, B, P; và nếu tiếp tục học cho CW thì cần tối ưu trực tiếp thứ hạng đầu hoặc chi phí nghiệm và vượt qua được mốc danh mục k = 10.
- **Con số cần đọc đúng:** `200` bài `test` (`n = 20–99`), `-0.5%` ngoài CI 95%; `prec@(n - m) ≈ 0.9+`, AUC `0.977` vs `10-NN 0.891`; `k = 10` (`1.56 ms`, đóng `72%`); W4 Python `8.56 ms` vs danh mục C++ `1.56 ms`; gap `2.85%`/`3.49%` vs PyVRP ngắn; quy mô đầy đủ `~2,000/300/500`.
- **Câu chuyển slide:** Em xin kết thúc phần trình bày tại đây; cảm ơn thầy cô và mọi người đã lắng nghe, em rất mong nhận được câu hỏi và góp ý ạ.

### Slide 14: Backup: Mối đe dọa tính hợp lệ (Threats to validity)

- **Khi nào mở:** Mở khi giám khảo hỏi tổng quát về hạn chế thực nghiệm, kỷ luật sau Cổng 1, chất lượng nhãn, sự thiếu vắng 2-opt, hoặc chi tiết kiểm chứng sai khác số thực 1-ULP.
- **Nội dung hiển thị:** Bảng tóm tắt 7 nhóm mối đe dọa tính hợp lệ kèm phản hồi định lượng (CI 95% `[-0.038, +0.232]%`, `freq` `0.960`, ngưỡng `prec@(n - m) ≈ 0.9+`, phân vị 5% đối chứng ngẫu nhiên, và truy vết `3/2,000` lượt lệch 1-ULP khớp `0/2,000` khi truyền đúng tọa độ `float64` từ `matrix.npz`).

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

- **Cách giám khảo có thể hỏi:** "Trong giao thức chốt trước các bạn đặt tiêu chí chính trên 73 bài CVRPLIB A, B, P; sao tới lúc báo cáo lại không có kết quả của W4 trên A, B, P?"
- **Trả lời gợi ý:** Chúng em chưa chạy W4 trên A, B, P vì hai lý do minh bạch ngay từ đầu: thứ nhất đây là đợt chạy thu nhỏ cho Sprint 3, và quan trọng hơn là theo đúng giao thức chốt trước, W4 đã trượt Cổng 1 trên `val` (trung vị cải thiện `0.000%` so với ngưỡng `0.3%`) nên mô hình bị khóa và dừng ở kết quả âm. Vì vậy chúng em không đưa ra bất kỳ tuyên bố nào về W4 trên A, B, P. Ở phần kiểm tra bổ sung sau Cổng 1, chúng em có áp thử danh mục `k = 10` đã khóa trên `train` sang 73 bài A, B, P như một số liệu mô tả ngoài miền (không phải tiêu chí chính), còn đánh giá chính thức đầy đủ sẽ thuộc bước tiếp theo.
- **Slide cần mở:** Slide 4, Slide 5, Backup Slide 14 và Backup Slide 17.
- **Số liệu hỗ trợ và nguồn:** Cổng 1 trên `val` (`n = 100`): TV cải thiện W4 vs W2 `= 0.000%` < `0.3%`, W/T/L `48/6/46` (`experiments/results/pa1-scaled.md`); kiểm tra mô tả trên `73` bài A, B, P: `portfolio k = 10` giảm gap TB vs BKS từ `5.42%` (W0) / `4.58%` (W2) xuống `3.00%`, W/T/L vs W2 `60/11/2`, TV `Δ = -1.13%` (`experiments/results/pa1-abp-portfolio.md`).

### 2. Trượt cổng rồi mới đi tìm cái thắng?

- **Cách giám khảo có thể hỏi:** "Các bạn thấy W4 trượt Cổng 1 rồi mới quay sang thử danh mục và bộ chọn để có câu chuyện thắng mang lên báo cáo, như vậy có phải p-hacking sau khi nhìn dữ liệu không?"
- **Trả lời gợi ý:** Đây là mối lo hoàn toàn xác đáng, nên chúng em tách ranh giới rất rõ từ tiêu đề cho đến Slide 10 và Slide 13: kết quả chính chốt trước là kết quả âm của W4, còn danh mục chỉ được gọi là phát hiện thăm dò sau Cổng 1, không phải phương pháp đề xuất đã xác nhận. Để hạn chế tối đa quá khớp, toàn bộ các thử nghiệm thăm dò (danh mục, bộ chọn, `W2 + κ·p`) đều được đăng ký trước trong `LOG.md` với quy tắc chọn và khóa hoàn toàn trên `train`/`val`, tập `test` chỉ chạy đúng một lần và hiệu chỉnh Holm–Bonferroni trên toàn bộ nhóm so sánh với W2. Ngoài ra, vòng thử đặc trưng bổ sung mà giao thức cho phép sau Cổng 1 cũng đã không được sử dụng để giữ nguyên kết quả âm.
- **Slide cần mở:** Slide 4, Slide 10, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Đánh giá khóa 1 lần trên `test` (`n = 200`), hiệu chỉnh Holm trên toàn bộ `8` so sánh `vs W2` (`portfolio k = 10`: Holm `p = 2.29e-26`, `W4`: Holm `p = 1.0000`) (`experiments/results/pa1-final-test.md`); thông tin không dùng vòng thử đặc trưng sau Cổng 1 (`docs/research/slides/pa1/pa1.tex`).

### 3. Nhãn 3 seed ngắn quá yếu?

- **Cách giám khảo có thể hỏi:** "Các bạn huấn luyện bộ phân loại cạnh từ nhãn PyVRP chỉ chạy 3 seed ngắn (`2 + 0.05n` giây); liệu W4 thất bại có phải vì nhãn quá yếu và nhiễu không?"
- **Trả lời gợi ý:** Thực nghiệm chẩn đoán cho thấy nhãn 3 seed ngắn không phải nút thắt của thất bại này: nếu xếp thứ tự ghép theo đúng tần suất cạnh thật từ chính bộ nhãn đó (`freq_sigma_0`), CW đạt `precision@(n - m) = 0.946` và rút `D/D_W0` xuống `0.960`, gần sát `best_edges = 0.950`. Trong khi đó, xác suất dự đoán `p` của W4 mới chỉ đạt `precision@(n - m) = 0.581` và nếu dùng riêng `p` thì `D/D_W0` vọt lên `1.158`. Tuy nhiên, chúng em thừa nhận thẳng là thực nghiệm này chưa trả lời được câu hỏi liệu nhãn mạnh hơn có giúp bộ phân loại học chính xác hơn hay không.
- **Slide cần mở:** Slide 7, Slide 8, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** `best_edges`: `D/D_W0 = 0.9497`, `prec@(n - m) = 1.0000`; `freq_sigma_0`: `D/D_W0 = 0.9598`, `prec@(n - m) = 0.9460`; `p_only`: `D/D_W0 = 1.1582`, `prec@(n - m) = 0.5813` (`experiments/results/pa1-diagnosis.md`); thời lượng nhãn `2 + 0.05n` s/seed trên `800/800` bài (`experiments/results/pa1-scaled.md`).

### 4. Mô hình hay đặc trưng khác thì sao?

- **Cách giám khảo có thể hỏi:** "Các bạn mới chỉ thử HistGradientBoosting với 14 đặc trưng cạnh và cộng tuyến tính; nếu dùng GNN, MLP hay học tăng cường thì sao — có thể kết luận học điểm cạnh không hiệu quả không?"
- **Trả lời gợi ý:** Chúng em tuyệt đối không kết luận học điểm cạnh vô ích cho CW, vì câu hỏi về mô hình, đặc trưng hay hàm mất mát khác là điều thực nghiệm này chưa trả lời được; ta chỉ khẳng định cấu hình W4 hiện tại không hơn W2. Giá trị thực tế mà phần chẩn đoán mang lại là một thanh chắn định lượng cho các mô hình sau: khi sắp thuần theo điểm cho CW một lượt, ngay cả `freq` cộng nhiễu `σ = 0.2` đạt `precision@(n - m) = 0.900` (AUC `0.990`) mà `D/D_W0` đã xấu hơn W0 (`1.027`). Vì vậy, hướng học tiếp theo cần đẩy độ chính xác đầu danh sách lên cỡ `0.9+` hoặc tối ưu trực tiếp chất lượng nghiệm thay vì phân loại cạnh độc lập.
- **Slide cần mở:** Slide 8, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** `freq_sigma_0.2`: `prec@(n - m) = 0.9001`, AUC gộp `= 0.9898`, `D/D_W0 = 1.0266`; `freq_sigma_0.3`: `prec@(n - m) = 0.7367`, `D/D_W0 = 1.4096`; `p_only`: `prec@(n - m) = 0.5813`, `D/D_W0 = 1.1582` (`experiments/results/pa1-diagnosis.md`).

### 5. AUC 0.977 mà vô dụng, có lỗi không?

- **Cách giám khảo có thể hỏi:** "Nghe rất khó tin khi một mô hình đạt AUC 0.977 mà đưa vào thuật toán lại hòa với W2 và chạy riêng thì tệ hơn W0 15.8%; có chắc không bị lỗi lệch chỉ số đỉnh hay đọc ngược điểm không?"
- **Trả lời gợi ý:** Chúng em đã loại trừ hoàn toàn lỗi đường ống bằng hai kiểm chứng cứng: thứ nhất, xếp các cạnh nghiệm PyVRP lên đầu (`best_edges`) trả về đúng chi phí PyVRP trên `100/100` bài `val` (`0/100` sai lệch, `0/5,275` cạnh có `s_0 ≤ 0`), và đồng nhất thức savings khớp sai số `0` trên cả `2,800/2,800` lượt chạy. Thứ hai, đối chứng thay `p` bằng nhiễu đều (`s0_unif`, 10 seed) cho `D/D_W0 = 1.0077`, kém hơn `w4_best = 0.9971` — chứng tỏ `p` có tín hiệu thật nhưng không vượt được W2 (`0.9973`). Nguyên nhân AUC gộp `0.977` gây đánh lừa là do bị thổi phồng bởi rất nhiều cặp xa dễ loại: trên nhóm `10-NN` (`17.6%` số cặp), AUC tụt còn `0.891`, và trong top `(n - m)` vẫn có `2,201/5,275` dương giả thiên về các cặp gần kho.
- **Slide cần mở:** Slide 7, Slide 9.
- **Số liệu hỗ trợ và nguồn:** `best_edges` khớp `100/100` (`D/D_PyVRP = 1.0000`, `0/5,275` cạnh `s_0 ≤ 0`), sai số đồng nhất thức `0` trên `2,800/2,800` lượt; `s0_unif = 1.0077` vs `w4_best = 0.9971` vs W2 `0.9973`; AUC gộp `0.9768` (`211,510` cặp) vs `10-NN` `0.8905` (`37,210` cặp = `17.6%`); `2,201/5,275` dương giả với `min(d_0i, d_0j)/d̄ = 0.9206` vs `0.9636` TB theo instance (`experiments/results/pa1-diagnosis.md`).

### 6. Danh mục chỉ là chạy nhiều lần? So với W2 là không cùng thời gian.

- **Cách giám khảo có thể hỏi:** "Danh mục `k = 10` chạy 10 lượt CW nên tốn thời gian gấp 10 lần W2; thắng như vậy chẳng qua là chạy nhiều lần rồi chọn cái ngắn nhất thôi chứ có gì đặc biệt?"
- **Trả lời gợi ý:** Đúng là danh mục `k = 10` tốn khoảng `10` lần thời gian của W2 (`1.56 ms` so với `0.15 ms`), dù vẫn rẻ hơn chạy cả lưới (`671 ms`) khoảng `430` lần mà thu hồi được `71.8%` khoảng trống. Tuy nhiên, chúng em đã chạy đối chứng với `200` tập ngẫu nhiên cùng kích thước có chứa W0 để tách hiệu ứng "chọn đúng bộ" khỏi hiệu ứng "chỉ chạy nhiều lần": danh mục tham lam đóng băng nằm dưới hẳn phân vị `5%` của nhóm ngẫu nhiên ở mọi `k ≥ 2` trên `test` (tại `k = 10` là `0.9837` so với trung bình ngẫu nhiên `0.9887`). Mặt khác, mọi cách cố đoán 1 bộ đều không thắng W0/W2 (`nn_transfer = 1.0017`, `random_transfer = 1.0077`, `selector top-1 = 0.9992`), và nếu so ngang ngân sách thời gian với W4 (`k = 56`, `8.54 ms` vs `8.56 ms`, mô tả trên `test`), danh mục đạt `R = 0.9799`, ngắn hơn W4 `-1.48%` trung vị — tất nhiên ta vẫn giữ lưu ý W4 đang gồm `8.38 ms` phụ phí Python.
- **Slide cần mở:** Slide 11, Slide 12, Backup Slide 14, Backup Slide 16.
- **Số liệu hỗ trợ và nguồn:** Thời gian TV `test`: W2 `0.152 ms`, `portfolio k = 10` `1.562 ms`, `W1-grid` `670.996 ms`, W4 `8.556 ms` (Python `8.376 ms`), `selector top-1` `R = 0.9992` (`experiments/results/pa1-final-test.md`); `nn_transfer = 1.0017`, `random_transfer = 1.0077` (`experiments/results/pa1-portfolio.md`); đối chứng `200` tập ngẫu nhiên trên `test`: `k = 10` `0.9837` vs `0.9887 [0.9860, 0.9927]`; ngang ngân sách `k = 56` (`8.540 ms`): `R = 0.9799`, TV `Δ` vs W4 `-1.477% [-1.673%, -1.228%]`, `177/3/20` (`experiments/results/pa1-portfolio-checks.md`).

### 7. Danh mục chọn trên train cùng phân phối với test?

- **Cách giám khảo có thể hỏi:** "10 cấu hình trong danh mục được chọn từ 500 bài train sinh ra cùng một phân phối với 200 bài test; vậy nó có chỉ đang khớp với phân phối sinh này không?"
- **Trả lời gợi ý:** Đúng ạ, nên mọi kết luận chính thức của danh mục đều được chúng em giới hạn rõ trong phạm vi phân phối sinh kiểu X (`n = 20–99`). Để kiểm tra sơ bộ xem danh mục có bị quá khớp vào phân phối sinh hay không, chúng em có chạy thử nguyên 10 bộ đã khóa (không điều chỉnh gì) lên 73 bài CVRPLIB A, B, P dưới dạng kết quả mô tả ngoài miền. Kết quả cho thấy lợi ích vẫn chuyển giao tốt — gap trung bình so với BKS giảm từ `5.42%` (W0) và `4.58%` (W2) xuống `3.00%`, thắng W2 `60/11/2` — nhưng chúng em không gọi đây là xác nhận chính thức mà chỉ là tín hiệu mở đường cho kiểm định chuẩn sau này.
- **Slide cần mở:** Slide 12, Slide 13, Backup Slide 17.
- **Số liệu hỗ trợ và nguồn:** CVRPLIB A/B/P (`73` bài, mô tả ngoài miền): gap TB vs BKS W0 `5.42%`, W2 `4.58%`, `portfolio k = 3` `3.88%`, `portfolio k = 10` `3.00%`, oracle `2.00%`; `k = 10` vs W2: `60/11/2`, TV `Δ = -1.13%`; `k = 10` vs W0: `65/8/0`, TV `Δ = -1.81%` (`experiments/results/pa1-abp-portfolio.md`).

### 8. Tham chiếu PyVRP yếu?

- **Cách giám khảo có thể hỏi:** "Tham chiếu trên bộ sinh là PyVRP chạy thời gian ngắn, không phải nghiệm tối ưu đã chứng minh; vậy các con số gap 2.85% hay 3.49% có bị sai lệch không?"
- **Trả lời gợi ý:** Mọi kết luận so sánh phương pháp trong báo cáo đều dựa trên tỉ số tương đối `D/D_W0` và chênh lệch từng cặp `Δ` so với W2, nên hoàn toàn không phụ thuộc vào độ mạnh của tham chiếu PyVRP. Còn với cột `gap (%)`, vì nghiệm tối ưu thật luôn nhỏ hơn hoặc bằng chi phí PyVRP nên mọi con số gap báo cáo trên bộ sinh đều là cận dưới của gap thật so với tối ưu. Chúng em ghi rõ điều này ngay ở Slide 4, Slide 5 và Slide 13, và không bao giờ gọi gap `2.85%` hay `3.49%` là gap so với tối ưu.
- **Slide cần mở:** Slide 4, Slide 6, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Định nghĩa tham chiếu PyVRP `3` seed ngắn (`2 + 0.05n` s/seed) là cận dưới (`experiments/results/pa1-scaled.md`); trên `test`: `W4` `D/D_W0 = 1.0006` (gap TB `5.279%`), `portfolio k = 10` `D/D_W0 = 0.9837` (gap TB `3.485%`), `W1-grid` `D/D_W0 = 0.9778` (gap TB `2.847%`) (`experiments/results/pa1-final-test.md`).

### 9. Quy mô thu nhỏ, 200 instance test có đủ?

- **Cách giám khảo có thể hỏi:** "Thay vì 500 bài test như giao thức đầy đủ, các bạn mới chạy 200 bài; cỡ mẫu này có đủ để rút ra kết luận chắc chắn không?"
- **Trả lời gợi ý:** Với hai kết luận chính thì 200 bài là đủ lực thống kê: thứ nhất, khoảng tin cậy 95% bootstrap cho trung vị `Δ(W4 vs W2)` là `[-0.038%, +0.232%]`, đẩy hẳn ngưỡng mục tiêu `-0.5%` ra ngoài tới `0.46` điểm phần trăm; thứ hai, hiệu ứng của danh mục `k = 10` rất lớn (`-0.81%`, CI `[-1.034%, -0.682%]`, Holm `p = 2.3e-26`). Ngược lại, 200 bài không đủ để kiểm định thống kê từng phân nhóm nhỏ (chỉ khoảng `62–71` bài mỗi nhóm theo `n`, kho, khách), nên bảng tách 9 nhóm ở Backup 5 chỉ dùng để mô tả xu hướng và chúng em không khái quát thành "đúng cho mọi `n < 100`".
- **Slide cần mở:** Slide 4, Slide 6, Backup Slide 14, Backup Slide 18.
- **Số liệu hỗ trợ và nguồn:** `test` (`n = 200`): `W4 vs W2` TV `Δ = +0.104%`, CI 95% `[-0.038%, +0.232%]` (cách `-0.5%` là `0.462` điểm %); `portfolio k = 10 vs W2` TV `Δ = -0.807%`, CI 95% `[-1.034%, -0.682%]`, Holm `p = 2.29e-26`; kích thước `9` nhóm con từ `62` đến `71` bài (`experiments/results/pa1-final-test.md`, `experiments/results/pa1-portfolio-checks.md`).

### 10. κ chọn trên val rồi trượt trên test, vậy val có đáng tin, kể cả cho danh mục?

- **Cách giám khảo có thể hỏi:** "Trên `val` các bạn chọn `κ = 0.1` vì vượt ngưỡng dừng, nhưng sang `test` lại thua W2; vậy tập `val` 100 bài có quá nhiễu không, và sao tin được danh mục cũng chọn trên `train`/`val`?"
- **Trả lời gợi ý:** Điểm khác biệt quyết định nằm ở độ mạnh và tính nhất quán của tín hiệu ngay trên `val`. Với `W2 + κ·p`, tín hiệu trên `val` vốn rất mong manh: chỉ hơn W2 `+0.22%` trung bình (`+0.08%` trung vị), chưa đạt mức ý nghĩa `0.05` (Wilcoxon 1 phía `p = 0.071`), và thậm chí không đơn điệu vì `κ = 0.05` còn kém W2 (`-0.08%`) — nên khi trượt trên `test` (`+0.125%`, Holm `p = 1.000`), đó là bài học điển hình về nhiễu chọn tham số. Trái lại, danh mục `k = 10` có tín hiệu áp đảo trên `val` (`77/11/12`, cải thiện trung vị `+0.82%`, khép `66.6%` khoảng trống) và lặp lại cực kỳ sát trên `test` (`160/22/18`, TV `Δ = -0.81%`, khép `71.8%` khoảng trống).
- **Slide cần mở:** Slide 6, Slide 11, Slide 12, Backup Slide 15.
- **Số liệu hỗ trợ và nguồn:** `W2 + κ·p` trên `val`: `κ = 0.05` `-0.0779%`, `κ = 0.1` `+0.2247%` TB / `+0.0757%` TV, `55/6/39`, Wilcoxon `p = 0.07095` (`experiments/results/pa1-w2-kappa.md`); trên `test`: TV `Δ = +0.125%`, `84/5/111`, Holm `p = 1.0000` (`experiments/results/pa1-final-test.md`); `portfolio k = 10`: trên `val` `77/11/12`, `+0.817%`, khép `66.6%` (`experiments/results/pa1-portfolio.md`), trên `test` `160/22/18`, `-0.807%`, khép `71.8%` (`experiments/results/pa1-final-test.md`).

### 11. Không local search thì có ý nghĩa thực tế không?

- **Cách giám khảo có thể hỏi:** "Trong thực tế giải CVRP người ta luôn chạy thêm 2-opt hoặc relocate sau Clarke–Wright; không có local search thì chênh lệch giữa W2, W4 và danh mục có còn ý nghĩa không?"
- **Trả lời gợi ý:** Chúng em trả lời thẳng là hiện tại chưa biết: khác biệt tạo ra ở bước dựng nghiệm hoàn toàn có thể bị thu hẹp sau khi chạy 2-opt hay relocate, nên chúng em không tuyên bố kết quả sẽ giữ nguyên sau local search. Dù vậy, việc cô lập thuần bước dựng nghiệm vẫn có giá trị khoa học để chẩn đoán chính xác vì sao điểm cạnh học máy không cải thiện thứ tự ghép CW mà không bị hiệu ứng của hậu xử lý che lấp. Kiểm tra lại xem lợi thế của danh mục `k = 10` có sống sót sau 2-opt/relocate hay không chính là việc đầu tiên trong danh sách bước tiếp theo ở Slide 13.
- **Slide cần mở:** Slide 4, Slide 13, Backup Slide 14.
- **Số liệu hỗ trợ và nguồn:** Phạm vi không local search và kế hoạch thêm 2-opt/relocate (`docs/research/slides/pa1/pa1.tex`, `docs/research/report-story-pa1.md`).

### 12. "Oracle" có công bằng?

- **Cách giám khảo có thể hỏi:** "Các bạn so các phương pháp với `W1-grid` gọi là oracle và đo tỷ lệ khép khoảng trống tới nó; cách gọi và so sánh như vậy có công bằng không?"
- **Trả lời gợi ý:** Chúng em định nghĩa rất rõ ràng: `W1-grid` không phải nghiệm tối ưu toàn cục của CVRP mà là cận trên theo từng instance của chính lưới `8,820` bộ `(λ, μ, ν)` — tức là mức trần mà mọi cách chọn 1 bộ hoặc 1 tập con của lưới có thể đạt tới. Điểm thú vị là "oracle" này chạy được thật trong thực tế với trung vị `671 ms` trên `test`, không dùng bất kỳ thông tin bí mật nào về nghiệm tối ưu. Chúng em không dùng nó làm đối thủ một lượt của W4 mà dùng để lượng hóa phần lợi ích lưới mà danh mục `k = 10` lấy lại được (`71.8%` chỉ với `1.56 ms`), đồng thời không gọi phần `28%` còn lại là "phần có thể học thêm" vì bề mặt quá gồ ghề.
- **Slide cần mở:** Slide 3, Slide 6, Slide 10, Slide 12.
- **Số liệu hỗ trợ và nguồn:** `W1-grid`: `8,820` bộ lưới, `test` gap TB `2.847%`, `D/D_W0 = 0.9778`, thời gian TV `670.996 ms`; `portfolio k = 10`: `1.562 ms`, khép `71.8%` khoảng trống `W2 → oracle` (`experiments/results/pa1-final-test.md`); độ nhạy cục bộ `±0.1` quanh oracle chỉ thu hồi `14.8%` (`val`) và `16.3%` (`test`) (`experiments/results/pa1-portfolio-checks.md`).

## Phần 3: Những câu không nên nói

- **Tránh nói:** "Học điểm cạnh không giúp ích gì cho Clarke–Wright." — **Lý do & cách sửa:** Mới thử 1 họ mô hình (`HistGradientBoostingClassifier`), 14 đặc trưng, 2 công thức ghép điểm, không local search và 1 phân phối sinh. Hãy nói: *"Cấu hình W4 hiện tại không tốt hơn W2 trên 200 bài test sinh."*
- **Tránh nói:** "W4 kém hơn W2" (hoặc "W4 hơn W2"). — **Lý do & cách sửa:** W4 chắc chắn không đạt mục tiêu hơn W2 (`+0.104%`, ngưỡng `-0.5%` ngoài CI 95%), nhưng kiểm định dấu hai phía trên `88/107` cặp không hòa cho `p = 0.197`, chưa đủ kết luận kém hơn có ý nghĩa thống kê. Hãy nói: *"W4 không tốt hơn W2."*
- **Tránh nói:** "Danh mục `k = 10` là phương pháp đề xuất mới đã được xác nhận cho CVRPLIB." — **Lý do & cách sửa:** Đây là phát hiện thăm dò sau Cổng 1 (ngoài giao thức gốc), ý tưởng savings tham số hóa/chạy nhiều cấu hình đã có trong tài liệu (Paessens 1988, Battarra 2008), và số liệu trên A, B, P chỉ mang tính mô tả ngoài miền. Hãy nói: *"Phát hiện thăm dò sau Cổng 1: một baseline rẻ mà các cách học cho CW nên đặt làm mốc so sánh."*
- **Tránh nói:** "W4 chậm hơn danh mục 5 lần (`8.56 ms` vs `1.56 ms`) nên thua về tốc độ thuật toán." — **Lý do & cách sửa:** So sánh khác ngôn ngữ: `8.56 ms` của W4 gồm `8.38 ms` phụ phí Python (trích đặc trưng, suy luận, ghi CSV), trong khi danh mục chạy thuần C++. Kết luận cũng không cần đến tốc độ vì W4 đã không hơn W2 về chất lượng.
- **Tránh nói:** "Gap của danh mục là `3.49%` (hay oracle `2.85%`) so với nghiệm tối ưu." — **Lý do & cách sửa:** Mốc tham chiếu trên bộ sinh là PyVRP chạy 3 seed ngắn (`2 + 0.05n` s/seed), không phải nghiệm tối ưu đã chứng minh. Hãy luôn nói: *"Gap so với PyVRP 3 seed ngắn — là cận dưới của gap so với tối ưu."*
- **Tránh nói:** "Còn `28%` khoảng trống tới oracle để mô hình học tiếp" hoặc "Kết quả giữ nguyên sau 2-opt và đúng cho mọi `n < 100`." — **Lý do & cách sửa:** Lưới `W1-grid` chạy được thật (`671 ms`), phần `28%` còn lại chủ yếu là dao động gồ ghề khó đoán (sai `±0.1` đã mất phần lớn lợi ích), và thực nghiệm chưa có local search (`2-opt`) cũng như mới chạy ở quy mô thu nhỏ `500/100/200`.
