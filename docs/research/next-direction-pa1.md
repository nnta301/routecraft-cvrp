# Hướng đi tuần cuối (PA1 thu nhỏ)

Ngày 2026-12-14, trả lời mục 4 của `brief-next-direction-pa1.md`. [CKC] = cần kiểm chứng; xác suất và mức lợi là ước lượng chủ quan.

## 1. Chẩn đoán

**Bổ đề.** Nếu mọi cạnh khách–khách của một lời giải khả thi S đứng trước mọi cặp khác thì CW cho D ≤ D(S) (đoạn đã ghép luôn là đoạn con của tuyến trong S). Vậy nhãn "có trong lời giải" không sai về nghĩa; cái lệch là hàm mất mát: phân loại phạt đều mọi cặp, còn CW chỉ nhạy với cặp sai còn khả thi chen lên trước cạnh đúng.

**Đẳng thức.** D = Σ 2·d0i − Σ s0 (các phép ghép). Ghép hai điều: CW cần đầu danh sách gần như sạch và phần còn lại xếp bám savings; p có AUC cao nhưng chưa đủ sạch ở đầu và không mang savings ở đuôi.

| Cơ chế (giả thuyết) | Kiểm nhanh trên val (< 1 giờ) |
|---|---|
| M1. AUC đo sai chỗ: đa số cặp âm ở xa, dễ loại. Với n = 60, 1 − AUC = 2,3% vẫn là trung bình khoảng 40 cặp âm đứng trên mỗi cặp dương (nếu AUC theo instance tương đương). | AUC theo instance và trên cặp 10-NN; precision@(n − m) của p và của s0. p không hơn s0 rõ rệt thì xác nhận. |
| M2. p ≈ thứ tự "gần nhau" (hạng láng giềng trội), tức W1 với λ → ∞: mất hạng tử depot; nhãn không nói khách nào nên đứng đầu tuyến. | CW theo −dij: cũng ≈ 1,1 thì xác nhận. Xem min(d0i, d0j)/dbar của dương giả. |
| M3. Đuôi mù chi phí: sau nhóm cặp tự tin, thứ tự theo p không mang thông tin savings. | Hai pha: p ≥ τ theo p, còn lại theo s0; về gần 1,00 thì xác nhận. Kế toán: số phép ghép (n − m), savings trung bình mỗi phép. |
| M4. Tham lam một lượt không sửa sai; xác suất biên (trộn 3 seed) không tạo dãy ghép nhất quán; prune ≥ 1,008 gợi ý hoãn vài phép ghép savings cao đã đủ hỏng. | Oracle nhiễu: freq + σ·N(0, 1), σ ∈ {0; 0,1; 0,2; 0,3}, hòa phá bằng s0; vẽ D/D_W0 theo precision@(n − m). Mô hình nằm cao hơn đường cong: lỗi có hệ thống. |

Đối chứng: s0/dbar + 0,1·u (u đều ngẫu nhiên, 10 seed); W4 tốt nhất (52/3/45) không hơn mức này thì p chỉ ngang nhiễu.

**Chạy đầu tiên:** oracle nhiễu (khoảng 45 phút), ghi freq bằng đúng đường ghi file điểm của p. Theo bổ đề, σ = 0 phải cho D ≈ D_PyVRP; nếu lệch, tìm lỗi đường ống (lệch chỉ số cặp Python/C++) trước, vì lỗi đó cũng giải thích được 1,12–1,16.

## 2. Xếp hạng hướng đi

Lưới 0,7 s/instance: 800 instance khoảng 2 phút với 6 tiến trình. Lưu cả ma trận D (instance × 8.820) thì (a), (d) chỉ là tính trên ma trận, không cần PyVRP.

| # | Hướng | Giờ | P(dương)* | Rủi ro | Dừng khi |
|---|---|---|---|---|---|
| 1 | (d) Danh mục tĩnh k bộ, chọn tham lam trên train, chứa W0, W2; best-of-k | 4–6 | ≈ 95% (theo cấu tạo không thua W2 ở instance nào) | hiển nhiên, không phải kết quả học | xong đường cong k = 1…128; k* theo thời gian của W4 |
| 2 | (a) kNN/HGB dự đoán D của từng bộ trong danh mục từ đặc trưng instance; chạy 1 bộ hoặc top-3 | 6–8 | 35–45%; ≈ 20% đạt trung vị ≥ 0,3% | oracle có thể chủ yếu là may mắn [CKC] | chọn theo lớp và chuyển giao láng giềng hơn W2 < 0,1%, hoặc top-3 không hơn danh mục k = 3 |
| 3 | (c) W2 + κ·dbar·p (κ = 0 là W2) | 2–3 | 10–20% | W2 chỉ hơn W0 0,11–0,27%: cỡ nhiễu | κ* ≈ 0 trên train, hoặc val hơn W2 < 0,1% |
| 4 | (b) Học xếp hạng, bắt chước quỹ đạo | 16–32 | < 10% | cần điểm theo trạng thái (kiểu DAgger) | không bắt đầu; để Project 2 |

*Hơn W2 có ý nghĩa (Wilcoxon p < 0,05) trên cả val và test.

**Khuyến nghị:** (d) rồi (a) trên cùng ma trận; (c) là phép thử lồng rẻ: p có thêm thông tin ngoài savings đã tune không. (d) cũng là baseline cùng ngân sách thời gian mà tiêu chí 2 cần. Khóa W4 sau chẩn đoán: giao thức cho "tối đa" một tuần, và đặc trưng không sửa được M3–M4.

**Giao thức:** (a), (c), (d) là cấu hình mới so với §4: ghi LOG trước khi chạy (quy tắc chọn trên train/val, test một lần, nhãn "thăm dò sau Cổng 1"), kèm sai lệch cỡ tập (100/200 thay vì 300/500). Không chạm A/B/P.

## 3. Rủi ro về tính mới

- (d): thử nhiều λ lấy tốt nhất là cách dùng cổ điển của savings tham số [CKC]; Best SubLists (Legrand 2021, đã đọc) cũng lấy tốt nhất qua nhiều cấu hình.
- (a): chọn cấu hình theo instance là khung quen thuộc (Rice 1976; SATzilla; ISAC) [CKC]; tune CW theo từng instance đã có (Battarra, Golden & Vigo 2008; Corominas et al. 2010) [CKC]; dự đoán từ đặc trưng cho riêng CW: chưa rõ [CKC].
- (b), (c): trùng Hamada & Kashima 2026 (điểm học + α·saving; bắt chước HGS rồi REINFORCE) và Legrand 2021.

Được nói: đánh giá có kiểm soát theo giao thức chốt trước, trên instance sinh kiểu X (n = 20–99, đội xe tự do); điểm học từ nhãn cạnh không hơn savings tham số đã tune; danh mục k bộ thu được …% khoảng trống tới oracle. Không được: "mới", "lần đầu", "tổng quát hóa", câu nào về A/B/P; với Legrand chỉ nêu khác thiết lập (đo sau 2-opt, so CW gốc).

## 4. Kế hoạch 5 ngày

Ngày 1–5 ≈ 15–19/12; 20–21/12 viết báo cáo, slide.

| Ngày | Việc | Đi tiếp/dừng |
|---|---|---|
| 1 | LOG: Cổng 1 không đạt, khai báo cấu hình mới. Chẩn đoán M1–M4, đối chứng (≤ 4 giờ). Lưới cho cả 800 instance, lưu ma trận D (sửa C++ 1–2 giờ nếu chế độ lưới chỉ xuất bộ tốt nhất [CKC]). | σ = 0 lệch PyVRP > 0,5% (trung vị) → tìm lỗi trước, sửa xong chạy lại bảng W4. |
| 2 | (d). Khả năng dự đoán cho (a): chọn theo lớp (depot × kiểu khách × 3 nhóm r, trên train); dùng bộ tốt nhất của instance train gần nhất so với của instance ngẫu nhiên; D quanh điểm tốt nhất (±0,1). Ablation W4 theo giao thức (bỏ hạng láng giềng; bỏ đặc trưng instance). Tùy chọn: sinh thêm instance (chỉ cần lưới). | Gần nhất ≈ ngẫu nhiên và theo lớp không hơn W2 → chỉ thử top-k. |
| 3 | (a), CV lồng trên train, đánh giá val. (c) với κ ∈ {0; 0,05; 0,1; 0,2; 0,5}. Cuối ngày khóa cấu hình, ghi LOG. | Giữ cấu hình qua tiêu chí dừng ở mục 2. |
| 4 | Test một lần: W0, W2, W4 tốt nhất, SubLists, danh mục k*, bộ chọn, oracle; Wilcoxon một phía + Holm, CI bootstrap trung vị, thắng/hòa/thua; thời gian Release (W4 gồm đặc trưng, suy luận). | — |
| 5 | Bảng, hình; tách theo n, r, kiểu depot/khách; dự phòng. | — |

Bảng: T1 kết quả chính val/test; T2 chẩn đoán (AUC gộp/theo instance/10-NN, precision@(n − m), m, tổng savings); T3 khoảng trống W2 → theo lớp → bộ chọn → danh mục k* → oracle. Hình: F1 D/D_W0 theo precision@(n − m), đánh dấu mô hình; F2 D/D_W0 theo k và theo ms, kẻ ngang W2, W4, oracle; F3 một instance: W0, p-only, PyVRP.

## 5. Cách trình bày nếu kết quả âm

1. Mở bằng giao thức và Cổng 1 chốt trước: kết quả âm là kết quả của phép thử.
2. Cơ chế: bổ đề, đẳng thức, F1, T2; bài học: chọn mô hình cho CW bằng precision@(n − m) theo instance hoặc chính D, không bằng AUC.
3. T3, F2: phần dự đoán được và phần may mắn trong khoảng trống W2 → W1-grid.
4. Tiêu chí 2: với n < 100, chạy k bộ tham số rẻ và tốt hơn điểm học (nếu số liệu xác nhận).
5. Giới hạn: tập thu nhỏ, nhãn 3 seed, chỉ HGB, không local search, chưa chạy A/B/P. Hướng sau: điểm theo trạng thái/pilot (V4), CW ngẫu nhiên hóa (V2).
