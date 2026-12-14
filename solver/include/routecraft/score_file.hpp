#pragma once

#include "routecraft/cvrp.hpp"

#include <cstddef>
#include <iosfwd>
#include <string>
#include <vector>

namespace routecraft {

// Bảng điểm cặp khách (i, j) theo chỉ số nội bộ 1 <= i < j <= n - 1,
// hỗ trợ tra cứu đối xứng table(i, j) == table(j, i) và dùng trực tiếp làm PairScore.
class PairScoreTable {
public:
    PairScoreTable() = default;
    PairScoreTable(std::size_t node_count, std::vector<double> scores);

    std::size_t node_count() const noexcept { return node_count_; }
    std::size_t pair_count() const noexcept { return scores_.size(); }

    // Trả về điểm của cặp (a, b) (đối xứng); ném std::out_of_range nếu chỉ số không hợp lệ.
    double operator()(NodeIndex a, NodeIndex b) const;

private:
    std::size_t node_count_{0};
    std::vector<double> scores_;
};

// Đọc bảng điểm cặp từ luồng CSV UTF-8 (LF hoặc CRLF).
// Dòng đầu phải chính xác là "i,j,score"; mỗi cặp 1 <= i < j <= node_count - 1
// xuất hiện đúng một lần với score là số thập phân hữu hạn.
// Ném std::runtime_error với thông điệp tiếng Việt nếu dữ liệu không hợp lệ.
PairScoreTable parse_pair_scores_csv(std::istream& input, std::size_t node_count);

// Mở và đọc bảng điểm cặp từ file CSV; ném std::runtime_error nếu không mở được hoặc sai định dạng.
PairScoreTable load_pair_scores_csv(const std::string& path, std::size_t node_count);

}  // namespace routecraft
