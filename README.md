# RouteCraft CVRP

RouteCraft CVRP là đề tài nghiên cứu và cài đặt các heuristic cho **Capacitated Vehicle Routing Problem (CVRP)**, kết hợp một ứng dụng web để trực quan hóa và so sánh kết quả.

## Mục tiêu

Trọng tâm học thuật của dự án là xây dựng, kiểm chứng và thực nghiệm các heuristic trên mô hình CVRP một kho. Ứng dụng web là lớp hỗ trợ nhập dữ liệu, chạy solver và trình bày kết quả; không thay thế phần đánh giá thuật toán.

## Phạm vi mô hình

- Một depot, dưới 100 khách hàng; nhu cầu biết trước và không được chia nhỏ.
- Xe đồng nhất với tải trọng tối đa `Q`; mỗi tuyến xuất phát/kết thúc tại depot và không vượt `Q`.
- Tối thiểu hóa tổng khoảng cách với khoảng cách đối xứng `EUC_2D`: làm tròn từng cạnh đến số nguyên gần nhất trước khi cộng.
- Không ấn định trước số xe; số tuyến khả thi là một kết quả cần báo cáo.
- Chưa bao gồm time windows, nhiều depot, đội xe không đồng nhất, split delivery hoặc khoảng cách đường bộ.

## Hướng kỹ thuật dự kiến

Solver C++ dùng chung lõi cho CLI và web. Các cấu hình nghiên cứu dự kiến là Nearest Neighbor (NN), NN + 2-opt, Clarke–Wright Savings parallel (CW), và CW + 2-opt. Backend FastAPI dự kiến gọi executable bằng `subprocess` với danh sách đối số; frontend dùng React + TypeScript.

## Trạng thái thực tế

Repository có nền tảng C++17 build ngoài source tree: thư viện tĩnh `routecraft_core`, CLI `routecraft` và bộ kiểm thử CTest + Python `unittest` chạy trên workflow GitHub Actions (`Debug` và `Release`).

- **Lõi C++17 (`solver/`):** mô hình dữ liệu CVRP một depot (quy ước depot nội bộ `0`, lưu `original_id`), tiện ích khoảng cách `EUC_2D` làm tròn từng cạnh, parser `.vrp` kiểm tra dữ liệu đầu vào, và **validator độc lập** tính lại tổng quãng đường, tải tuyến và tính khả thi trước khi xuất kết quả.
- **Các chế độ giải hiện có trên CLI (`routecraft solve`):**
  - `--method nn`: Nearest Neighbor tất định có xét tải trọng.
  - `--method cw`: Clarke–Wright Savings song song, hỗ trợ tham số `--lambda L --mu M --nu N` (mặc định `1, 0, 0`, tương đương `W0`).
  - `--method cw-grid`: quét toàn bộ lưới tham số `W1` trong một tiến trình (mặc định lưới `G` gồm 8.820 bộ, hỗ trợ `--grid-lambda/--grid-mu/--grid-nu` và `--grid-out`).
  - `--method cw-scores`: Clarke–Wright song song nhận bảng điểm cặp khách hàng từ tệp CSV (`--scores <file.csv>`), phục vụ thực nghiệm học điểm ghép (`W4`).
- **Hạ tầng thực nghiệm & Báo cáo (`experiments/`, `docs/research/`):** bộ dữ liệu chuẩn CVRPLIB `A/B/P` (73 bài), bộ sinh dữ liệu kiểu X (`500/100/200`), chuỗi thực nghiệm Phương án 1 (PA1 — học điểm ghép cho Clarke–Wright, chẩn đoán và danh mục tĩnh `k = 10`), cùng báo cáo LaTeX (`docs/research/report/pa1/pa1-report.tex`), bộ slide (`docs/research/slides/pa1/pa1.tex`) và ghi chú thuyết trình (`docs/research/slides/pa1/speaker-notes.md`).
- **Chưa triển khai (kế hoạch tiếp theo):** pha cải thiện cục bộ `2-opt`/relocate, backend FastAPI, frontend React + TypeScript và đóng gói Docker (xem [Lộ trình](docs/roadmap.md)).

## Trạng thái hiện tại

- Sprint 1 ([CVRP Baseline CLI](docs/sprints/sprint-01.md)): đã đóng.
- Sprint 2 ([Hạ tầng thực nghiệm](docs/sprints/sprint-02.md)): đã đóng.
- Sprint 3 ([Học điểm cho Clarke–Wright, bản thu nhỏ](docs/sprints/sprint-03.md)): đã đóng (hoàn tất chuỗi thực nghiệm, báo cáo viết và slide bảo vệ Project 1).
- Tiếp theo: Sprint 4 (đánh giá local search `2-opt`/`relocate` sau bước dựng nghiệm CW; sau đó mở rộng dữ liệu, PA2 và lớp web trực quan hóa theo [Lộ trình](docs/roadmap.md)). Xem [lịch sử Sprint](docs/sprints/README.md) và quy ước nhánh/commit tại [CONTRIBUTING.md](CONTRIBUTING.md).

## Build và kiểm tra

Từ root repository, các lệnh sau cấu hình, biên dịch và chạy test đã đăng ký:

```text
cmake -S . -B build/Debug -DCMAKE_BUILD_TYPE=Debug -DBUILD_TESTING=ON
cmake --build build/Debug
ctest --test-dir build/Debug --output-on-failure

cmake -S . -B build/Release -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=ON
cmake --build build/Release
ctest --test-dir build/Release --output-on-failure
```

`configure` tạo cấu hình build, `build` biên dịch target, còn CTest chạy các test đã đăng ký. Dùng `Debug` cho phát triển/gỡ lỗi; `Release` là cấu hình dự kiến dùng cho thực nghiệm sau này. Với generator một cấu hình, executable nằm ở `build/<config>/bin/<config>/routecraft` (`routecraft.exe` trên Windows), vì `RUNTIME_OUTPUT_DIRECTORY` được đặt là `bin/$<CONFIG>` với mọi generator.

## Chạy solver và demo bảo vệ

Sau khi build, chạy pipeline parser → solver → validator độc lập → xuất kết quả:

```powershell
.\build\Release\bin\Release\routecraft.exe solve --input .\data\benchmarks\cvrplib\A\A-n32-k5.vrp --method nn --format txt
.\build\Release\bin\Release\routecraft.exe solve --input .\data\benchmarks\cvrplib\A\A-n32-k5.vrp --method cw --lambda 1.169 --mu 0.165 --nu 1.141 --format json
.\build\Release\bin\Release\routecraft.exe solve --input .\data\benchmarks\cvrplib\A\A-n32-k5.vrp --method cw-grid --format json
```

Chạy script demo nhanh so sánh trực tiếp `NN`, `W0`, `W2`, `Portfolio k = 10` và `W1-grid (8.820 bộ)` trên bộ chuẩn CVRPLIB:

```powershell
python .\experiments\demo_defense.py
python .\experiments\demo_defense.py --instance .\data\benchmarks\cvrplib\P\P-n50-k8.vrp
```

`--method` nhận `nn`, `cw` (Clarke–Wright parallel với `--lambda L --mu M --nu N`, mặc định `1, 0, 0`), `cw-grid` (quét lưới `W1` 8.820 bộ trong một tiến trình, hỗ trợ `--grid-lambda`, `--grid-mu`, `--grid-nu` dạng `START:STOP:STEP` và `--grid-out`), hoặc `cw-scores` (nhận điểm cặp khách hàng từ `--scores <file.csv>`). Các tham số của từng method không dùng lẫn với method khác (mã lỗi 2). Định dạng nhận `json` hoặc `txt`. JSON dùng chỉ số nội bộ trong `routes`, đồng thời có `node_ids` để khôi phục ID nguồn; TXT hiển thị ID nguồn, tải và quãng đường từng tuyến. Kết quả chỉ được ghi ra stdout sau khi validator độc lập xác nhận nghiệm khả thi; lỗi ghi ra stderr.

## Tài liệu

- [Đề xuất nghiên cứu](docs/proposal.md)
- [Giao thức thực nghiệm](docs/experiment-protocol.md)
- [Yêu cầu](docs/requirements.md)
- [Kiến trúc dự kiến](docs/architecture.md)
- [Hợp đồng dữ liệu v0](docs/data-contract.md)
- [Phát triển và môi trường](docs/development.md)
- [Lộ trình](docs/roadmap.md)
- [Quy ước dữ liệu](data/README.md)
- [Báo cáo viết PA1 (LaTeX)](docs/research/report/pa1/pa1-report.tex)
- [Slide bảo vệ PA1 (Beamer)](docs/research/slides/pa1/pa1.tex)
- [Ghi chú thuyết trình & Q&A](docs/research/slides/pa1/speaker-notes.md)
