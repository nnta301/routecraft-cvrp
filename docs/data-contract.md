# Hợp đồng dữ liệu v0 (dự kiến)

Đây là quy ước trao đổi dữ liệu dự kiến, **chưa phải API hay JSON Schema đã triển khai**.

## Input instance

JSON dự kiến gồm `instance` (tên/định danh), `capacity` (số nguyên dương), `nodes` (mảng node) và ánh xạ ID. Mỗi node có `internal_index` (số nguyên), `original_id` (ID nguồn, chuỗi hoặc số), `x`, `y` (số thực, đơn vị tọa độ), `demand` (số nguyên không âm) và `is_depot` (boolean). Depot luôn có `internal_index: 0`; chỉ có một depot. Các node còn lại được lập chỉ mục liên tiếp nội bộ.

Thứ tự phần tử trong `nodes` không quyết định định danh node. Mọi `NodeIndex` trong route phải được phân giải qua trường `Node::internal_index`; các chỉ số nội bộ phải duy nhất và liên tiếp từ `0` đến `DIMENSION - 1`.

Parser `.vrp` dự kiến chuyển dữ liệu nguồn sang quy ước này và giữ ánh xạ sang `original_id`. `DIMENSION` bao gồm depot. Input lỗi khi thiếu/nhân bản chỉ số, thiếu depot, capacity không dương, nhu cầu âm, hoặc có khách có `demand > capacity`.

## Output

`method` là `nn` hoặc `cw`. Khi `method` là `cw` (Clarke–Wright parallel), JSON có thêm object `parameters` gồm `lambda`, `mu`, `nu` là số hữu hạn (mặc định 1, 0, 0, tương đương savings gốc), ví dụ `"parameters": {"lambda": 1, "mu": 0, "nu": 0}`; với `nn` không có `parameters`. Output TXT của `cw` có thêm dòng `Parameters: lambda=..., mu=..., nu=...` sau dòng `Method`.

`method` còn có thể là `cw-grid`: chạy W1 với mọi bộ trong một lưới tham số, trong một tiến trình, và xuất nghiệm tốt nhất (quãng đường nhỏ nhất; hòa thì ít tuyến hơn; hòa nữa thì bộ đứng trước trong thứ tự lưới: λ ngoài cùng, rồi μ, rồi ν, đều tăng dần). JSON có `parameters` là bộ tốt nhất và object `grid`: `"grid": {"lambda": {"start": 0.1, "stop": 2, "step": 0.1}, "mu": {...}, "nu": {...}, "configurations": 8820}`. Giá trị thứ k của một trục là `start + k*step`, số giá trị là `llround((stop - start)/step) + 1`; lưới mặc định là lưới G (λ 0,1–2,0; μ và ν 0–2,0; bước 0,1; 8.820 bộ). `timings_ms.construct` là thời gian toàn bộ lưới (loại trừ ghi file CSV nếu có). Output TXT có thêm dòng `Parameters: ...` của bộ tốt nhất và `Grid configurations: N`. CLI: `--grid-lambda`, `--grid-mu`, `--grid-nu` dạng `START:STOP:STEP`; step không dương, giá trị không hữu hạn, start > stop, quá 1.000.000 bộ, dùng `--grid-*` với method khác, hoặc dùng `--lambda/--mu/--nu` với `cw-grid` đều là lỗi cú pháp (mã 2). Tùy chọn `--grid-out <file.csv>` (chỉ hợp lệ với `--method cw-grid`, đường dẫn không rỗng, không lặp; vi phạm trả mã 2) ghi kết quả của mọi bộ tham số trong lưới ra file CSV (kết thúc dòng LF) với dòng tiêu đề chính xác `lambda,mu,nu,total_distance,num_routes`, theo đúng thứ tự lưới; các giá trị `lambda`, `mu`, `nu` lấy trực tiếp từ `start + k*step` của solver và định dạng với 17 chữ số có nghĩa (`%.17g`, `locale::classic`) để bảo toàn tròn trịa giá trị `double` khi đọc lại. Output JSON/TXT trên stdout không đổi; nếu không mở hoặc không ghi được file `--grid-out` thì trả mã 1 kèm thông điệp `Lỗi: ...`.

`method` còn có thể là `cw-scores`: chạy Clarke–Wright parallel với thứ tự ưu tiên ghép đọc từ file CSV điểm cặp (`--scores <file.csv>`), giữ nguyên quy tắc chỉ xét các cặp có savings thật dương, kiểm tra sức chứa và xử lý hòa của `cw`. File CSV (UTF-8, kết thúc dòng LF hoặc CRLF) phải có dòng đầu chính xác là `i,j,score`, tiếp theo là đúng 3 trường `i,j,score` theo chỉ số nội bộ (`1 <= i < j <= n - 1`), mỗi cặp xuất hiện đúng một lần (thiếu hoặc trùng đều báo lỗi), `score` là số thập phân hữu hạn; cho phép một dòng trống ở cuối file. Output JSON có `"method": "cw-scores"` và `"parameters": {"scores_file": "<đường dẫn đúng như CLI nhận>"}`; output TXT có thêm dòng `Parameters: scores_file=<đường dẫn>` sau dòng `Method`. `timings_ms.construct` chỉ đo thời gian solver và loại trừ việc đọc file điểm. CLI: `--scores <file.csv>` bắt buộc và chỉ dùng với `--method cw-scores`; dùng `--lambda/--mu/--nu` hoặc `--grid-*` với `cw-scores` đều là lỗi cú pháp (mã 2); lỗi mở hoặc định dạng file điểm trả mã 1 kèm thông điệp `Lỗi: ...`.

Output JSON có `routes`, `route_loads`, `route_distances`, `total_distance`, `num_routes`, `feasible`, `instance`, `method`, `timings_ms` và `node_ids`. `routes` dùng **chỉ số nội bộ** và luôn chứa `0` đầu/cuối; `node_ids` là mảng object có `internal_index` và `original_id` để khôi phục ID nguồn. Ví dụ minh họa:

```json
{
  "instance": "toy-01",
  "method": "nn",
  "routes": [[0, 2, 1, 0]],
  "route_loads": [7],
  "route_distances": [18],
  "total_distance": 18,
  "num_routes": 1,
  "feasible": true,
  "timings_ms": {"construct": 1.2, "improve": 0.0, "validate": 0.1},
  "node_ids": [
    {"internal_index": 0, "original_id": "42"},
    {"internal_index": 1, "original_id": "7"},
    {"internal_index": 2, "original_id": "99"}
  ]
}
```

`route_loads`, `route_distances` tương ứng cùng thứ tự với `routes`; khoảng cách là số nguyên đơn vị tọa độ theo `EUC_2D`. Validator luôn tính lại ba số liệu này từ `instance` và `routes`, không tin các số liệu đã khai báo bởi nghiệm; CLI xuất số liệu đã tính lại. `num_routes` là số tuyến; `feasible` phản ánh validator. `timings_ms` chứa `construct`, `improve` và `validate`; Sprint 1 đặt `improve` bằng `0.0` vì chưa có pha cải thiện. Các thời gian là số thực không âm, chỉ đo thời gian solver theo pha và loại trừ đọc/ghi file, khởi động subprocess và mạng.

TXT phục vụ người đọc phải dùng `original_id`, kèm tải và khoảng cách từng tuyến. JSON giữ chỉ số nội bộ để không mơ hồ, cùng ánh xạ ID trong dữ liệu instance/metadata khi cần khôi phục ID nguồn. Lỗi dự kiến trả mã/thông điệp có thể máy đọc được; không được xuất nghiệm khả thi giả khi input không hợp lệ.
