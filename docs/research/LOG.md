# Research log

## 2026-11-26 — Review toàn repo

- Đã làm: review lõi C++, test/CMake/CI và tài liệu ở commit `7845677`; build và chạy ctest Debug/Release trên Windows.
- Kết quả: `docs/research/review-2026-11-26.md`. Log build/test thô ở `runtime-output/review/` (không commit).
- Tóm tắt: lõi Sprint 1 về cơ bản đúng, build 0 warning, 8/8 test pass khi PATH đúng.
  Từ Git Bash, 4 test fail do nạp nhầm `libstdc++-6.dll` của Git for Windows.
  Cần sửa trước Sprint 2: validator chấp nhận route rỗng, hai đường tính khoảng cách, link tĩnh runtime MinGW,
  tài liệu Sprint 1 lỗi thời, chưa có giao thức thực nghiệm (gap/BKS/số xe).
- Bước tiếp theo: chờ người dùng chọn sửa nhóm nào (code / tài liệu / giao thức nghiên cứu).

## 2026-11-26 — Chọn hướng nghiên cứu, khảo sát tài liệu

- Bối cảnh: sau buổi trình bày đầu, giảng viên đề nghị tìm hướng mới thay vì chỉ cài thuật toán đã có.
  Người làm đề tài chọn hướng A: Clarke–Wright với điểm học được thay cho savings. Nếu kết quả tốt sẽ tăng dần ràng buộc
  (giới hạn độ dài tuyến → time window → nhiều depot).
- Khảo sát tài liệu: `docs/research/lit-learned-savings.md`. Ý tưởng gốc không còn mới:
  - Legrand et al. (ROADEF 2021) đã dùng mạng nơ-ron dự đoán cạnh để cải thiện CW, nhưng chưa đọc được toàn văn;
  - Hamada & Kashima (arXiv:2609.35066) dùng transformer học thứ tự ghép, có thiên lệch theo savings, chỉ so với CW thuần.
  Khoảng trống có thể còn (chưa kiểm chứng): baseline CW tham số tune công bằng, đánh giá trên CVRPLIB A/B/P,
  phân tích đặc trưng, mở rộng ràng buộc.
- Phản biện sâu: brief `docs/research/brief-novelty-learned-cw.md`, kết quả sẽ ghi ở `docs/research/novelty-review-learned-cw.md`.
  Lý do: hướng A trùng một phần với công trình đã có, cần chọn biến thể có tuyên bố tính mới trung thực trước khi trình giảng viên.

## 2026-11-26 — Quy trình và các nhánh sửa lỗi Sprint 1

- Quy trình: issue → nhánh `<type>/<số-issue>-<mô-tả>` → PR tiếng Việt → CI Debug/Release → squash merge
  (quy ước đầy đủ trong `CONTRIBUTING.md`).
- Issue đang làm:
  - #17: đưa quy ước làm việc vào `CONTRIBUTING.md`.
  - #18: validator từ chối tuyến `[0]` / `[0, 0]`, kèm test.
  - #19: link tĩnh libgcc/libstdc++ khi dùng MinGW; ctest 8/8 pass từ Git Bash mà không cần chỉnh PATH.
  - #20: thư mục `docs/research` này.
  - #27: đóng Sprint 1.
- Tồn đọng từ bản review: #21 BOM UTF-8, #22 `solve --help`, #23 ma trận khoảng cách, #24 kiểm thử chặt hơn,
  #25 CI Windows/sanitizer, #26 giao thức thực nghiệm.
- Thứ tự merge: #17, #18, #19, #20 (không phụ thuộc nhau) → #27 (liên kết tới báo cáo review và các issue sửa lỗi).
- Bước tiếp theo: đọc kết quả phản biện tính mới, chọn biến thể, soạn đề cương trình giảng viên, rồi lập kế hoạch Sprint 2.

## 2026-11-26 — Sửa CI trên `main`

- Merge #28–#32 liên tiếp làm CI của 4 commit trung gian bị hủy: mọi lần push lên `main` chung một concurrency group.
  Đã chạy lại cả 4 lần, đều đạt.
- #33 (PR #34): group theo số PR với `pull_request`, theo SHA với push lên `main`; chỉ hủy lần chạy cũ trong PR.

## 2026-11-26 — Kết quả phản biện tính mới

- Kết quả: `docs/research/novelty-review-learned-cw.md` (brief: `brief-novelty-learned-cw.md`).
- Không tuyên bố ý tưởng là mới: Legrand et al. 2021 trùng gần như hoàn toàn ở mức ý tưởng.
- Điểm mấu chốt: savings có tham số đã là hàm tuyến tính của chính các đặc trưng định dùng. Vì vậy phép thử trung tâm
  là so với savings tham số được tune trực tiếp, không phải với CW gốc.
- Khuyến nghị V1: giữ CW parallel, chỉ đổi điểm xếp thứ tự, so W0 savings gốc, W1 lưới (λ, μ, ν), W2 tune trực tiếp
  trên quãng đường, W3 logistic regression trên nhãn cạnh, W4 gradient boosting nông. Đóng góp là một đánh giá có kiểm soát;
  kết quả âm vẫn có giá trị. Tiêu chí thành công và cổng dừng ở mục 3 của file, phải chốt trước khi chạy A/B/P.
- Mở rộng: V2 (CW ngẫu nhiên hóa theo điểm học được) sau V1; V3 (VRPTW) cho Project 2; V4 (bắt chước pilot method) cho Project 2 hoặc đồ án.
- Cần cân nhắc: V1 là đánh giá có kiểm soát, không phải "thuật toán mới"; cần hỏi giảng viên có đáp ứng yêu cầu không.
  Khối lượng ước tính 10–12 tuần, có thể nặng với Project 1.
- Còn thiếu: đọc toàn văn Legrand et al. 2021 (HAL hal-03472209) trước khi trình bày.
- Bước tiếp theo: trao đổi hướng với giảng viên, soạn đề cương ngắn, rồi lập kế hoạch Sprint 2.

## 2026-11-26 — Chốt hướng, đọc Legrand 2021, lập Sprint 2

- Quyết định: làm theo PA1 (đánh giá có kiểm soát); PA2 (Clarke–Wright ngẫu nhiên hóa theo điểm học) là phần mở rộng.
  Người làm đề tài tự chốt, không chờ trao đổi thêm với giảng viên. Đề cương trình giảng viên soạn riêng, ngoài repo.
- Đã đọc toàn văn Legrand et al. 2021 (HAL hal-03472209); chi tiết trong `lit-learned-savings.md` mục 1.2.
  Họ dùng MLP, đặc trưng gần như trùng, chỉ sắp lại savings trong từng đoạn (SubLists), đánh giá trên bộ X và chỉ so với CW gốc
  (Best SubLists tốt hơn khoảng 1,5%). Khác biệt bảo vệ được: đối thủ là savings tham số đã tune, so cùng ngân sách thời gian,
  kiểm tra ngoài miền trên A/B/P. Thêm SubLists làm một đối chứng ở Sprint 3.
- Giao thức thực nghiệm chốt ở `docs/experiment-protocol.md` (#26).
- Sprint 2 (`docs/sprints/sprint-02.md`): #23 ma trận khoảng cách, #38 dữ liệu CVRPLIB A/B/P (73 instance, BKS đều tối ưu, kiểm tra lại
  chi phí khớp), #39 script benchmark, #40 Clarke–Wright W0/W1, #41 kết quả baseline.
- Bước tiếp theo: kết quả baseline NN và CW W0 trên A/B/P; chế độ chạy lưới W1 trong một tiến trình; lập Sprint 3.

## 2026-11-26 — Kết quả baseline Nearest Neighbor và Clarke–Wright W0

- Kết quả: `experiments/results/baseline-nn-cw.md` (CSV cùng tên), chạy trên commit `16b177b`, đúng giao thức.
- Clarke–Wright W0: gap trung bình 5,42%, trung vị 5,23%. Nearest Neighbor: 38,05% / 37,81%.
  CW tốt hơn NN trên 73/73 instance (trung vị Δ −24,0%). m − k trung bình: CW 0,34, NN 0,08.
- Không có gap âm khi m ≤ k; mọi nghiệm qua validator; resume xác nhận không chạy lại ca đã có.
- Bước tiếp theo: chế độ chạy lưới W1 trong một tiến trình (W1-grid), rồi lập Sprint 3 (sinh instance kiểu X, gán nhãn bằng PyVRP, huấn luyện W4, tune W2, SubLists).

## 2026-11-26 — Kết quả W1-grid; BKS của A/B/P dùng đúng k xe

- Kết quả: `experiments/results/w1-grid.md` (CSV cùng tên), commit `0ae2022`.
- Gap trung bình / trung vị: W1-grid 2,00% / 2,16%; W0 5,42% / 5,23%; NN 38,05% / 37,81%.
  W1-grid tốt hơn W0 trên 72/73 instance, hòa 1 (trung vị Δ −2,47%). Thời gian trung vị của W1-grid: 459 ms mỗi instance cho 8.820 bộ.
- Bộ tham số tốt nhất rất phân tán: không bộ nào thắng quá 2 instance (λ hay gặp nhất là 1,3; μ = 0 ở 20/73; ν = 0 ở 29/73).
  Vì vậy một bộ tham số cố định (W2) có thể kém xa W1-grid; đây là mức chuẩn W4 phải tiến gần theo tiêu chí 2 của giao thức.
- Phát hiện: P-n55-k8 cho 585 < BKS 588 với 7 tuyến (k = 8). Đã kiểm chứng: 7 xe là đủ (⌈1042/160⌉ = 7), nghiệm hợp lệ, chi phí tính lại đúng;
  nghiệm BKS dùng đúng 8 tuyến. Kết luận: BKS của CVRPLIB A/B/P là tối ưu với đúng k xe. Quy tắc trong giao thức "gap âm khi m ≤ k là lỗi"
  sai; phải là "khi m = k". Sửa ở issue riêng, không cần chạy lại.

## 2026-11-26 — Đóng Sprint 2

- Sprint 2 đạt mọi tiêu chí; tổng kết ở `docs/sprints/sprint-02.md`.
- Bước tiếp theo: lập Sprint 3 (bộ sinh instance kiểu X, gán nhãn bằng PyVRP, đặc trưng, W2, W4, SubLists, cổng dừng 1).

## 2026-12-14 — Lập Sprint 3 thu nhỏ cho buổi báo cáo môn
- Bối cảnh: giảng viên đã duyệt hướng A; báo cáo môn dự kiến khoảng 22–23/12. Chốt PA1 thu nhỏ: 500/100/200 instance sinh, nhãn PyVRP, W2 = một bộ (λ, μ, ν) chung tune trên tập huấn luyện, W4 = gradient boosting của sklearn, Clarke–Wright C++ đọc điểm từ CSV. Không chạy mô hình học trên A/B/P; gác SubLists, PA2, local search.
- Issue: #60 bộ sinh, #61 nhãn PyVRP, #62 `cw-scores`, #63 W2, #64 W4, #65 đánh giá, #66 tài liệu Sprint 3.
- Đăng ký: làn 1 làm #60 (nhánh `feat/60-instance-generator`), làn 2 làm #62 (nhánh `feat/62-cw-score-file`), chạy song song (không chung file).
- Bước tiếp theo: review hai nhánh; làn 1 tiếp #61, làn 2 tiếp #63.

## 2026-12-14 — Sprint 3: dữ liệu sinh, nhãn PyVRP, W2, `cw-scores`, script đánh giá
- Đã merge: #67 (kế hoạch Sprint 3), #68 (bộ sinh instance kiểu X; CI cài `experiments/requirements.txt`, Python 3.14), #69 (`--method cw-scores`), #70 (tune W2), #71 (script đánh giá), #72 (nhãn PyVRP).
- Dữ liệu (không commit, tái lập được): 800 instance sinh (500/100/200) và nhãn PyVRP 800/800 ok (3 seed, 2 + 0,05·n giây; 66,7 phút); A-n32-k5 cho 784 (tối ưu). Tỉ lệ cạnh dương (freq ≥ 0,5) khoảng 3,5% số cặp khách. Nằm ở `runtime-output/pa1/` của làn 1.
- W2 = (λ, μ, ν) = (1,169; 0,165; 1,141). Tập kiểm định: trung bình D/D_W0 = 0,9973, trung vị Δ so với W0 = 0%, thắng/hòa/thua 44/13/43. Tập kiểm tra: D/D_W0 = 0,9989. W1-grid (oracle theo instance): 0,974 (val), 0,978 (test). Một bộ tham số chung hầu như không hơn W0.
- #73 (W4) đã merge. Mô hình gradient boosting dự đoán cạnh tốt (AUC 0,977 trên tập kiểm định) nhưng sắp ghép chỉ theo p tệ hơn W0 khoảng 12% (thua 98/100). Dạng tốt nhất s0/dbar + 0,1·p: D/D_W0 = 0,9971 trên tập kiểm định (W2: 0,9973), trung vị cải thiện 0,06% < 0,3%: chưa qua cổng 1. Khoảng cách tới oracle W1-grid (0,974) cho thấy lợi ích nằm ở chọn tham số theo instance.
- Suy nghĩ sâu: brief `docs/research/brief-next-direction-pa1.md` (vì sao AUC cao mà thứ tự ghép kém, hướng nào cho tuần cuối); kết quả ở `docs/research/next-direction-pa1.md`.
- Bước tiếp theo: đọc `next-direction-pa1.md`, chốt hướng cho tuần cuối; chạy lại script đánh giá với `--w4-scores` và bản tham chiếu PyVRP đầy đủ; commit bảng kết quả `experiments/results/pa1-scaled.{csv,md}`; chuẩn bị slide/báo cáo.

## 2026-12-15 — Chốt hướng tuần cuối; đăng ký cấu hình mới sau Cổng 1
- Cổng 1 (tập kiểm định): KHÔNG đạt. W4 tốt nhất (s0/dbar + 0,1·p) có trung vị cải thiện so với W0 0,06% < 0,3%; D/D_W0 0,9971 so với W2 0,9973. W4 đóng băng, chỉ dùng thêm cho chẩn đoán.
- Theo `next-direction-pa1.md`, khai báo các cấu hình sau là **thăm dò sau Cổng 1** (ngoài §4 của giao thức; cỡ tập 500/100/200 thay vì 2.000/300/500):
  - (d) danh mục tĩnh k bộ (λ, μ, ν) trên lưới G, chọn tham lam trên tập huấn luyện theo trung bình D/D_W0 của best-of-k, luôn chứa W0 = (1, 0, 0). Báo cáo đường cong k = 1…128; hàng chính k = 3 và k = 10 (chốt trước).
  - (a) bộ chọn theo instance (kNN hoặc HGB trên đặc trưng instance) dự đoán D/D_W0 cho từng bộ trong danh mục; siêu tham số chọn bằng CV lồng trên tập huấn luyện; chạy 1 bộ hoặc top-3; đánh giá trên tập kiểm định.
  - (c) W2 + κ·dbar·p, κ ∈ {0; 0,05; 0,1; 0,2; 0,5}, chọn κ trên tập kiểm định (p trên tập huấn luyện là trong mẫu).
  - Tập kiểm tra chạy một lần sau khi khóa cấu hình (dự kiến 18/12): W0, W2, W4, danh mục k = 3/10, bộ chọn, oracle W1-grid.
- Chẩn đoán vì sao AUC cao mà thứ tự ghép kém: oracle nhiễu freq + σ·N(0, 1), σ ∈ {0; 0,1; 0,2; 0,3} trên tập kiểm định, ghi qua đúng đường file điểm; đối chứng s0/dbar + 0,1·u (u ngẫu nhiên đều). σ = 0 lệch chi phí PyVRP quá 0,5% (trung vị) thì tìm lỗi đường ống trước.
- Đăng ký chạy song song: làn 1 `T07-eval-w4` (#65, nhánh `feat/65-evaluate-w4`): đánh giá val/test có W4, commit `experiments/results/pa1-scaled.{csv,md}`; làn 2 `T08-grid-matrix` (#74, nhánh `feat/74-grid-matrix`): `cw-grid --grid-out`, ma trận chi phí 800 × 8.820. Không chung file.
- Bước tiếp theo: review T07, T08; làn 1 chạy chẩn đoán (T09); sau T08: (d), (a), (c).

## 2026-12-15 — Kết quả đánh giá có W4 (#65)
- Làn 1, nhánh `feat/65-evaluate-w4`, commit `b90dda6`: `experiments/results/pa1-scaled.{csv,md}`, 1.200/1.200 lần giải ok, tham chiếu PyVRP đủ 300/300.
- Tập kiểm định: gap so với PyVRP (trung bình) W0 5,38%, W2 5,06%, W4 5,03%, oracle W1-grid 2,59%. W4 so với W2: trung vị Δ 0,000%, 48/6/46, Holm p = 0,78. Cổng 1: không đạt.
- Tập kiểm tra (một lần): W0 5,24%, W2 5,11%, W4 5,28%, W1-grid 2,85%; D/D_W0: W2 0,9989, W4 1,0006, W1-grid 0,9778. W4 so với W2: trung vị Δ +0,104%, 88/5/107, Holm p = 1.
- Bước tiếp theo: T09 chẩn đoán (#75) trên làn 1; T08 ma trận lưới (#74) đang chạy trên làn 2.

## 2026-12-15 — Ma trận chi phí trên lưới W1 (#74); đăng ký danh mục và bộ chọn (#78)
- PR #77 (làn 2, nhánh `feat/74-grid-matrix`) đã merge: `cw-grid --grid-out`, `experiments/pa1/grid_matrix.py`. Ma trận 800 × 8.820 trong `runtime-output/pa1/grid/matrix.npz` của làn 2 (4,5 phút). Kiểm: giá trị nhỏ nhất theo hàng khớp W1-grid 300/300, cột (1, 0, 0) khớp W0 300/300, 5/5 lần chạy lại `cw` khớp.
- Đăng ký `T10-portfolio-selector` (#78, làn 2, nhánh `feat/78-portfolio-selector`): (d) và (a) đúng quy tắc chốt ở mục 15-12 trên; bộ chọn chọn mô hình, siêu tham số và K ∈ {16, 32, 64, 128} bằng CV 5 phần trên train theo trung bình R của top-1; val đánh giá một lần; không đọc hàng test; khóa cấu hình vào `locked.json`.
- Song song: làn 1 chạy `T09-diagnose-w4` (#75).

## 2026-12-15 — Chẩn đoán W4 (#75)
- Làn 1, nhánh `feat/75-diagnose-w4`, commit `f7877d7`: `experiments/pa1/diagnose_w4.py`, `experiments/results/pa1-diagnosis.{csv,md}`. Tập kiểm định, 2.800 lần giải, đồng nhất thức D = Σ 2·d0i − Σ s0 sai số 0.
- Đường ống đúng: sắp theo cạnh nghiệm PyVRP tốt nhất cho đúng chi phí PyVRP trên 100/100 instance (không cạnh nào có s0 ≤ 0). Không có lỗi lệch chỉ số.
- CW rất nhạy với lỗi thứ tự: freq thật (σ = 0, precision@(n − m) 0,95) cho D/D_PyVRP 1,011; σ = 0,2 (precision 0,90) đã tệ hơn W0 (D/D_W0 1,027); σ = 0,3 (precision 0,74) cho 1,41. p của W4 có AUC 0,977 nhưng precision@(n − m) chỉ 0,58 (AUC trên cặp 10-NN 0,89): D/D_W0 1,158, gần thứ tự theo −d_ij (1,122).
- Kết luận: M1–M4 đều có số liệu ủng hộ; quan trọng nhất là M4 (tham lam một lượt không sửa được vài phép ghép sai sớm) và M1 (AUC gộp đo sai chỗ). Chọn mô hình cho CW phải dùng precision@(n − m) theo instance hoặc chính D.

## 2026-12-15 — Đăng ký (c) W2 + κ·p (#80)
- PR #79 (#75) đã merge. Đăng ký `T11-w2-kappa` (#80, làn 1, nhánh `feat/80-w2-kappa`): điểm = s_W2 + κ·dbar·p, κ ∈ {0; 0,05; 0,1; 0,2; 0,5}, chọn trên tập kiểm định theo trung bình D/D_W0; κ = 0 phải trùng W2; dừng nếu hơn W2 < 0,1%. Ghi sẵn file điểm test cho κ đã chọn, chưa chạy test.

## 2026-12-15 — Danh mục k bộ và bộ chọn theo instance (#78)
- Làn 2, nhánh `feat/78-portfolio-selector`, commit `deb0be9`: `experiments/pa1/portfolio.py`, `experiments/results/pa1-portfolio.{csv,md}`. Chỉ train/val, không đọc hàng test.
- Tập kiểm định (W2 R = 0,9973, oracle 0,9741): danh mục k = 3: R 0,9888, trung vị hơn W2 0,51%, 65/12/23, đóng 37% khoảng trống W2 → oracle; k = 10: 0,9818, 0,82%, 77/11/12, đóng 67%; k = 128: 0,9754, đóng 94%.
- Bộ chọn (kNN k = 20, K = 64, 11 đặc trưng, chọn bằng CV 5 phần trên train): top-1 R 0,9940, trung vị hơn W2 0,000% (46/10/44); top-3 0,9890 ≈ danh mục k = 3. Theo lớp sinh 0,9983; chuyển từ instance gần nhất 1,0017; từ instance ngẫu nhiên 1,0077.
- Mặt đáp ứng gồ ghề: trung bình R quanh điểm oracle (±0,1) là 0,9938, kém oracle 2%. Phần lớn khoảng trống tới oracle là may mắn theo điểm, khó dự đoán từ đặc trưng; cùng ngân sách, danh mục tĩnh tốt hơn bộ chọn.
- Đã khóa: danh mục k = 3 (1; 0; 0), (1,5; 0,4; 0), (1,4; 0; 1,3); k = 10 và bộ chọn trong `runtime-output/pa1/portfolio/locked.json` của làn 2.

## 2026-12-15 — W2 + κ·p (#80)
- Làn 1, nhánh `feat/80-w2-kappa`, commit `ec664de`: `experiments/pa1/w2_kappa.py`, `experiments/results/pa1-w2-kappa.{csv,md}`. κ = 0 khớp W2 100/100.
- Tập kiểm định: κ = 0,1 tốt nhất (D/D_W0 0,9950; trung bình hơn W2 0,22%, trung vị 0,08%, 55/6/39, Wilcoxon p = 0,071); κ = 0,05 kém W2 0,08%; κ ≥ 0,2 kém hơn rõ. Qua tiêu chí dừng 0,1% (trung bình), nhưng sát ngưỡng và không đơn điệu theo κ: có thể là nhiễu chọn trên val. Đã khóa κ = 0,1, file điểm test có sẵn, chưa chạy test.
- Bước tiếp theo: T12 chạy test một lần với mọi cấu hình đã khóa (W0, W2, W4, W2 + 0,1·p, danh mục k = 3/10, bộ chọn top-1/top-3, oracle), đo thời gian Release khi làn kia nghỉ.

## 2026-12-15 — Đăng ký chạy test một lần (#83)
- PR #82 (#80) đã merge. Đăng ký `T12-final-test` (#83, làn 1, nhánh `feat/83-final-test`): test 200 instance, đúng một lần, với cấu hình đã khóa: W0, W2, W4, oracle (dùng lại kết quả T07), W2 + 0,1·p, danh mục k = 3 và k = 10, bộ chọn kNN top-1 và top-3. Holm gộp theo nhóm so với W2 và nhóm so với W0. Đo thời gian Release, làn 2 nghỉ.

## 2026-12-15 — Kết quả tập kiểm tra (một lần) (#83)
- Làn 1, nhánh `feat/83-final-test`, commit `ee9fde4`: `experiments/pa1/final_test.py`, `experiments/results/pa1-final-test.{csv,md}`. 200 instance test, cấu hình đã khóa; thời gian Release (không tính khởi động tiến trình), làn 2 nghỉ.
- D/D_W0 trung bình (gap so với PyVRP): W0 1 (5,24%), W2 0,9989 (5,11%), W4 1,0006 (5,28%), W2 + 0,1·p 1,0008 (5,29%), danh mục k = 3 0,9893 (4,09%), k = 10 0,9837 (3,49%), bộ chọn top-1 0,9992, top-3 0,9930, oracle 0,9778 (2,85%).
- So với W2 (Holm): danh mục k = 3 trung vị Δ −0,37%, 130/29/41, p = 4e−14; k = 10 −0,81%, 160/22/18, p = 2e−26, đóng 72% khoảng trống W2 → oracle với 1,6 ms; bộ chọn top-3 −0,13%, p = 2e−7. W4, W2 + 0,1·p, bộ chọn top-1 không hơn W2 (p = 1). Lợi của κ = 0,1 trên val không lặp lại trên test: đúng là nhiễu chọn.
- Thời gian trung vị: W0/W2 0,15 ms; W4 8,6 ms (gồm đặc trưng, suy luận); danh mục k = 10 1,6 ms; oracle 671 ms.
- Đối chiếu ma trận: 3/2.000 lần giải danh mục lệch do tham số trong `locked.json` làm tròn khác giá trị lưới 1 ULP (best-of-10 lệch 1/200 instance); đã ghi trong file kết quả.
- Kết luận cho báo cáo: điểm học từ nhãn cạnh không hơn savings tham số đã tune (Cổng 1 không đạt, test xác nhận); với n < 100, chạy vài bộ tham số cố định rẻ và tốt hơn rõ rệt (tiêu chí 2 của giao thức).

## 2026-12-15 — Phản biện câu chuyện báo cáo; kiểm tra bổ sung (#87, #88)
- #86 đã merge: ghim matplotlib 3.11.2 trong `experiments/requirements.txt` (người dùng đồng ý).
- Suy nghĩ sâu: brief `docs/research/brief-report-story-pa1.md`, kết quả `docs/research/report-story-pa1.md`: mạch trình bày (60% kết quả âm chốt trước + chẩn đoán, 25% thăm dò, 15% giới hạn), danh sách câu được/không được nói, 12 câu hỏi khó, 5 kiểm tra rẻ, dàn ý 13 slide.
- Làm rõ theo câu hỏi phản biện: vòng "thử đặc trưng" cho phép sau Cổng 1 KHÔNG dùng. T05b (các dạng ghép điểm) chạy trước khi kết luận Cổng 1, vẫn trong bước chọn W4 trên val; sau Cổng 1 W4 khóa ngay và chuyển sang các cấu hình thăm dò đã đăng ký.
- Đăng ký kiểm tra bổ sung (cấu hình không đổi, số trên test chỉ mô tả), chạy song song, không chung file code:
  - làn 2 `T13-portfolio-checks` (#87, `feat/87-portfolio-checks`): đối chứng k bộ ngẫu nhiên có W0 (200 tập con mỗi k), so cùng ngân sách với W4, CI bootstrap và kiểm định dấu W4–W2, mặt đáp ứng ±0,1 trên test, hình đường cong k và bản đồ nhiệt;
  - làn 1 `T14-abp-figures` (#88, `feat/88-abp-figures`): danh mục k = 3/10 đã khóa trên A/B/P so với BKS (ngoài miền, chỉ mô tả), hình precision@(n − m), hình một instance, thành phần danh mục trên test.

## 2026-12-15 — Kiểm tra bổ sung cho danh mục (#87)
- Làn 2, nhánh `feat/87-portfolio-checks`, commit `8d4a268`: `experiments/results/pa1-portfolio-checks.{csv,md}`, hình `pa1-portfolio-curve`, `pa1-response-surface`. Cấu hình không đổi; số trên test chỉ mô tả.
- Danh mục tham lam tốt hơn tập con ngẫu nhiên chứa W0 (200 tập) ở mọi k ≥ 2, nằm dưới phân vị 5% trên test (k = 3: 0,9893 so với 0,9949 [0,9909; 0,9990]; k = 10: 0,9837 so với 0,9887 [0,9860; 0,9927]). Lợi ích đến từ việc chọn bộ, không chỉ từ chạy nhiều lần.
- Cùng ngân sách với W4 (k = 56, 8,5 ms): danh mục R 0,9799, trung vị Δ so với W4 −1,48% [−1,67; −1,23], 177/3/20. Theo tiêu chí 2 (mô tả): chạy nhiều bộ tham số tốt hơn W4 rõ.
- W4 so với W2 trên test: trung vị Δ +0,104% [−0,038; +0,232], ngưỡng −0,5% nằm ngoài CI; kiểm định dấu hai phía p = 0,197 (không nói "kém hơn").
- Mặt đáp ứng: trúng trong ±0,1 quanh oracle chỉ thu 15% (val) và 16% (test) khoảng trống W2 → oracle.

## 2026-12-15 — Danh mục trên A/B/P (mô tả) và hình minh họa (#88)
- Làn 1, nhánh `feat/88-abp-figures`, commit `d077892` + sửa `6ce939a`: `experiments/results/pa1-abp-portfolio.{csv,md}`, hình `pa1-precision`, `pa1-instance`.
- A/B/P (73 instance, so với BKS; ngoài miền, chỉ mô tả, danh mục chọn trên train sinh, không chỉnh): gap trung bình W0 5,42%, W2 4,58%, danh mục k = 3 3,88%, k = 10 3,00%, W1-grid 2,00%. k = 10 so với W2: 60/11/2, trung vị Δ −1,13%. W0 khớp baseline cũ 73/73.
- Review hình: bản đầu chọn instance cực đoan (W2/W4 +19% so với W0, danh mục = W0) và ghi "nhãn tối ưu" cho cạnh của nghiệm PyVRP; đã sửa: instance điển hình theo quy tắc cố định (G-test-0094-n49-k13, danh mục −1,35% so với W0), vẽ 16 cạnh dương giả của W4, bỏ chữ "tối ưu".

## 2026-12-15 — Đóng phần thực nghiệm Sprint 3
- `docs/sprints/sprint-03.md`: tiêu chí hoàn thành đều đạt; thêm bảng kết quả theo PR và tổng kết. Commit cùng brief và kết quả phản biện câu chuyện (`brief-report-story-pa1.md`, `report-story-pa1.md`).
- Bước tiếp theo: soạn báo cáo và slide (khoảng 13 slide, theo dàn ý ở `report-story-pa1.md` mục 6; hình ở `experiments/results/figures/`), trước 20–21/12.

## 2026-12-15 — Slide beamer báo cáo PA1 (#93), đăng ký

- Việc: soạn bộ slide LaTeX beamer tiếng Việt theo dàn ý 13 slide ở `report-story-pa1.md` mục 6, dùng cùng template HUST (xelatex) với bộ slide lab của repo max-clique; số liệu lấy từ `experiments/results/pa1-*.md`, không chạy lại thí nghiệm. Vẽ thêm bằng TikZ: minh họa CW (slide 2), sơ đồ đường ống (slide 7).
- Làn 1, nhánh `docs/93-slides-pa1`, thư mục `docs/research/slides/pa1/`; PDF và file build không commit.
- Kết quả: bộ slide 18 trang (1 tiêu đề + 12 nội dung + 5 dự phòng) ở `docs/research/slides/pa1/`, build bằng `build.cmd` (xelatex hai lượt), không lỗi, không tràn trang. Hai hình TikZ mới (minh họa CW, sơ đồ đường ống); bốn hình PNG có sẵn được nhúng. Mọi con số được đối chiếu với `experiments/results/pa1-*.md`. Đã build lại và xem từng trang khi review. PDF không commit (`docs/research/slides/.gitignore`).
- PR #94 đã squash merge vào `main` (d69b4a6). PDF build ở làn 1.

## 2026-12-16 — Sửa slide PA1 theo review (#95), đăng ký

- Việc: sửa ba điểm thấy khi review và được người dùng đồng ý: chữ trong hình precision (slide 8) và hình instance (slide 9) quá nhỏ; slide dự phòng 17–18 trống nửa dưới; tiêu đề phụ slide 1 quá dài. Không đổi số liệu hay câu chuyện.
- Làn 1, nhánh `docs/95-slides-pa1-fix`.
- Kết quả: tiêu đề phụ rút còn "Báo cáo PA1 quy mô thu nhỏ". Hình precision (slide 8) và hình instance (slide 9) được vẽ lại riêng cho slide với chữ lớn hơn (`docs/research/slides/pa1/figs/`); hình instance chỉ giữ hai panel W4 và `portfolio k=10`. `experiments/pa1/figures.py` thêm tùy chọn (`--font-scale`, kích thước hình, chọn panel), mặc định vẫn vẽ lại đúng từng pixel hai hình đã commit; unittest `experiments/tests` đạt. Slide dự phòng 17–18 dùng chữ lớn hơn và thêm một khối tóm tắt, số đã đối chiếu với `pa1-abp-portfolio.md` và bảng thành phần danh mục. Build xelatex hai lượt: 18 trang, không lỗi, không tràn; đã xem lại từng trang đã sửa.

## 2026-12-17 — Ghi chú thuyết trình PA1 (#98), đăng ký

- Việc: file markdown `docs/research/slides/pa1/speaker-notes.md` gồm lời nói từng slide (có thời lượng) và gợi ý trả lời 12 câu hỏi khó (mục 3 của `report-story-pa1.md`). Người dùng chọn file markdown riêng thay vì `\note{}` trong beamer, nên không sửa `pa1.tex`.
- Làn 2, nhánh `docs/98-speaker-notes-pa1`. Chạy song song với báo cáo viết (#97, làn 1; không chung file).
- Kết quả: ba phần: lời nói 18 trang (13 trang chính tổng 14 phút, mỗi ý tối đa hai con số, số đầy đủ ở dòng "Con số cần đọc đúng"; 5 trang dự phòng ghi khi nào mở), 12 câu hỏi khó (câu hỏi, trả lời, slide cần mở, số liệu kèm file nguồn), 6 câu không nên nói theo mục 2. Review lần đầu yêu cầu sửa: lời nói quá dày số, ba câu quá mức (slide 6 "chắc chắn", câu 2 "toàn bộ đăng ký trước", câu 7 "chuyển giao tốt"), xưng hô lẫn lộn; đã sửa ở lần chạy thứ hai. Đã đối chiếu nhãn (a), (c), (d) với LOG ngày 15/12 và việc không dùng vòng thử đặc trưng sau Cổng 1.

## 2026-12-17 — Báo cáo viết PA1 bằng LaTeX (#97), đăng ký

- Việc: viết báo cáo tiếng Việt bằng LaTeX (article, xelatex) đi kèm bộ slide PA1, cùng câu chuyện và tuyên bố như `report-story-pa1.md` (kết quả âm chốt trước đứng đầu; danh mục chỉ là phát hiện thăm dò). Số liệu từ `experiments/results/pa1-*.md`, hình dùng lại từ `experiments/results/figures/`, không chạy lại thí nghiệm. Chưa giới hạn số trang.
- Làn 1, nhánh `docs/97-report-pa1`, thư mục `docs/research/report/pa1/`. Chạy song song với ghi chú thuyết trình (#98, làn 2).
- Kết quả: `docs/research/report/pa1/pa1-report.tex` (20 trang, 10 mục: tóm tắt, giới thiệu, bài toán và CW, các hàm điểm, giao thức, kết quả chốt trước, chẩn đoán, thăm dò sau Cổng 1, 12 mối đe dọa, liên hệ tài liệu, kết luận), hai hình TikZ trong `figs/` (minh họa CW, sơ đồ đường ống), bốn hình PNG dùng lại, 18 bảng. Build bằng `build.cmd` (xelatex hai lượt): không lỗi, không tham chiếu thiếu, không tràn trang; đã build lại và xem toàn bộ trang khi review. Tài liệu tham khảo chỉ gồm 8 mục: ba bài kinh điển (Clarke–Wright 1964, Uchoa 2017, PyVRP 2024) và năm mục đã xác nhận trong `lit-learned-savings.md`. Đã đối chiếu phần liên hệ tài liệu (Hamada và Kashima, Legrand) và các số W4 so với W0 với nguồn. PDF không commit (`docs/research/report/.gitignore`).

## 2026-12-27 — Chỉnh tài liệu PA1 sau review, thêm script demo bảo vệ

- Việc: sửa báo cáo, slide, ghi chú thuyết trình, README, roadmap và tài liệu sprint theo góp ý review. Điểm chính: bỏ cách nói "ngưỡng precision khoảng 0,9", thay bằng "precision cao chưa đủ" (nêu cả trung vị lẫn trung bình ở σ = 0,2); tách lợi ích danh mục k = 10 thành 48,5% do chạy nhiều bộ và +23,3 điểm phần trăm do chọn tham lam; ghi rõ kết quả nền W2 và oracle trên test đã có từ 14/12, trước khi đăng ký nhánh thăm dò. Không chạy lại thí nghiệm.
- Thêm `experiments/demo_defense.py`: so NN, W0, W2, danh mục k = 10 và W1-grid trên instance CVRPLIB, đọc kết quả validator từ JSON.
- Kiểm tra: script demo chạy được trên A-n32-k5 và P-n50-k8; slide và báo cáo build bằng xelatex không lỗi.
