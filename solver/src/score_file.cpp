#include "routecraft/score_file.hpp"

#include <charconv>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <istream>
#include <limits>
#include <stdexcept>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

namespace routecraft {
namespace {

[[noreturn]] void fail(const std::string& message) {
    throw std::runtime_error("File điểm cặp không hợp lệ: " + message);
}

[[noreturn]] void fail(std::size_t line_number, const std::string& message) {
    fail("dòng " + std::to_string(line_number) + ": " + message);
}

std::size_t expected_pair_count(std::size_t node_count) {
    if (node_count < 3) {
        return 0;
    }
    const std::size_t customers = node_count - 1;
    if (customers > std::numeric_limits<std::size_t>::max() / (customers - 1)) {
        throw std::runtime_error("Số lượng khách hàng quá lớn để cấp phát bảng điểm cặp");
    }
    return customers * (customers - 1) / 2;
}

// Chỉ số tuyến tính cho cặp (i, j) với 1 <= i < j < node_count.
std::size_t pair_index(NodeIndex i, NodeIndex j, std::size_t node_count) noexcept {
    const std::size_t customers = node_count - 1;
    const std::size_t a = i - 1;
    const std::size_t b = j - 1;
    return a * customers - a * (a + 1) / 2 + (b - a - 1);
}

void strip_trailing_cr(std::string& line) {
    if (!line.empty() && line.back() == '\r') {
        line.pop_back();
    }
}

bool parse_node_index(std::string_view text, NodeIndex& out) {
    if (text.empty()) {
        return false;
    }
    NodeIndex value = 0;
    const char* begin = text.data();
    const char* end = begin + text.size();
    const auto conversion = std::from_chars(begin, end, value);
    if (conversion.ec != std::errc{} || conversion.ptr != end) {
        return false;
    }
    out = value;
    return true;
}

// Kiểm tra cú pháp số thập phân (không nhận khoảng trắng, hex float, NaN, inf).
bool is_valid_decimal_number(std::string_view text) {
    if (text.empty()) {
        return false;
    }
    std::size_t pos = 0;
    if (text[pos] == '+' || text[pos] == '-') {
        ++pos;
    }
    std::size_t digits_before = 0;
    while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {
        ++pos;
        ++digits_before;
    }
    std::size_t digits_after = 0;
    if (pos < text.size() && text[pos] == '.') {
        ++pos;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {
            ++pos;
            ++digits_after;
        }
    }
    if (digits_before == 0 && digits_after == 0) {
        return false;
    }
    if (pos < text.size() && (text[pos] == 'e' || text[pos] == 'E')) {
        ++pos;
        if (pos < text.size() && (text[pos] == '+' || text[pos] == '-')) {
            ++pos;
        }
        std::size_t exp_digits = 0;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {
            ++pos;
            ++exp_digits;
        }
        if (exp_digits == 0) {
            return false;
        }
    }
    return pos == text.size();
}

bool parse_finite_decimal(const std::string& text, double& out) {
    if (!is_valid_decimal_number(text)) {
        return false;
    }
    char* end = nullptr;
    const double value = std::strtod(text.c_str(), &end);
    if (end != text.c_str() + text.size() || !std::isfinite(value)) {
        return false;
    }
    out = value;
    return true;
}

}  // namespace

PairScoreTable::PairScoreTable(std::size_t node_count, std::vector<double> scores)
    : node_count_(node_count), scores_(std::move(scores)) {
    if (scores_.size() != expected_pair_count(node_count_)) {
        throw std::invalid_argument("Kích thước bảng điểm cặp không khớp số node");
    }
}

double PairScoreTable::operator()(NodeIndex a, NodeIndex b) const {
    if (a == 0 || b == 0 || a >= node_count_ || b >= node_count_ || a == b) {
        throw std::out_of_range(
            "Chỉ số cặp khách hàng không hợp lệ: (" + std::to_string(a) + ", " + std::to_string(b) + ")");
    }
    if (a > b) {
        std::swap(a, b);
    }
    return scores_[pair_index(a, b, node_count_)];
}

PairScoreTable parse_pair_scores_csv(std::istream& input, std::size_t node_count) {
    if (node_count == 0) {
        fail("số node của instance phải lớn hơn 0");
    }

    const std::size_t total_pairs = expected_pair_count(node_count);
    std::vector<double> scores(total_pairs, 0.0);
    std::vector<std::uint8_t> seen(total_pairs, 0);

    std::string line;
    std::size_t line_number = 0;
    if (!std::getline(input, line)) {
        if (input.bad()) {
            fail("lỗi khi đọc dữ liệu điểm cặp");
        }
        fail(1, "thiếu dòng tiêu đề 'i,j,score'");
    }
    ++line_number;
    strip_trailing_cr(line);
    if (line != "i,j,score") {
        fail(line_number, "tiêu đề phải chính xác là 'i,j,score'");
    }

    std::size_t loaded_pairs = 0;
    bool saw_empty_line = false;
    std::size_t empty_line_number = 0;

    while (std::getline(input, line)) {
        ++line_number;
        strip_trailing_cr(line);

        if (line.empty()) {
            if (saw_empty_line) {
                fail(line_number, "chỉ cho phép tối đa một dòng trống ở cuối file");
            }
            saw_empty_line = true;
            empty_line_number = line_number;
            continue;
        }
        if (saw_empty_line) {
            fail(empty_line_number, "không được có dòng trống ở giữa file");
        }

        const std::size_t first_comma = line.find(',');
        if (first_comma == std::string::npos) {
            fail(line_number, "phải có đúng 3 trường i,j,score");
        }
        const std::size_t second_comma = line.find(',', first_comma + 1);
        if (second_comma == std::string::npos) {
            fail(line_number, "phải có đúng 3 trường i,j,score");
        }
        if (line.find(',', second_comma + 1) != std::string::npos) {
            fail(line_number, "phải có đúng 3 trường i,j,score");
        }

        const std::string_view i_field(line.data(), first_comma);
        const std::string_view j_field(line.data() + first_comma + 1, second_comma - first_comma - 1);
        const std::string score_field = line.substr(second_comma + 1);

        NodeIndex i = 0;
        NodeIndex j = 0;
        if (!parse_node_index(i_field, i)) {
            fail(line_number, "chỉ số i phải là số nguyên không âm hợp lệ");
        }
        if (!parse_node_index(j_field, j)) {
            fail(line_number, "chỉ số j phải là số nguyên không âm hợp lệ");
        }

        if (node_count < 3) {
            fail(line_number, "instance không có cặp khách hàng nào hợp lệ");
        }
        if (i < 1 || i >= node_count || j < 1 || j >= node_count) {
            fail(line_number,
                 "chỉ số khách phải nằm trong khoảng [1, " + std::to_string(node_count - 1) + "]");
        }
        if (i >= j) {
            fail(line_number,
                 "cặp chỉ số phải thỏa mãn i < j (nhận " + std::to_string(i) + ", " + std::to_string(j) + ")");
        }

        double score = 0.0;
        if (!parse_finite_decimal(score_field, score)) {
            fail(line_number, "score phải là số thập phân hữu hạn");
        }

        const std::size_t index = pair_index(i, j, node_count);
        if (seen[index] != 0) {
            fail(line_number,
                 "trùng cặp (" + std::to_string(i) + ", " + std::to_string(j) + ")");
        }
        seen[index] = 1;
        scores[index] = score;
        ++loaded_pairs;
    }

    if (input.bad()) {
        fail("lỗi khi đọc dữ liệu điểm cặp");
    }

    if (loaded_pairs != total_pairs) {
        for (NodeIndex i = 1; i < node_count; ++i) {
            for (NodeIndex j = i + 1; j < node_count; ++j) {
                if (seen[pair_index(i, j, node_count)] == 0) {
                    fail("thiếu cặp (" + std::to_string(i) + ", " + std::to_string(j) +
                         ") (thiếu tổng cộng " + std::to_string(total_pairs - loaded_pairs) + " cặp)");
                }
            }
        }
    }

    return PairScoreTable(node_count, std::move(scores));
}

PairScoreTable load_pair_scores_csv(const std::string& path, std::size_t node_count) {
    std::ifstream input(path, std::ios::binary);
    if (!input.is_open()) {
        throw std::runtime_error("Không thể mở file điểm cặp: " + path);
    }
    return parse_pair_scores_csv(input, node_count);
}

}  // namespace routecraft
