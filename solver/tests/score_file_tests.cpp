#include "routecraft/score_file.hpp"

#include "routecraft/clarke_wright.hpp"
#include "routecraft/distance.hpp"
#include "routecraft/result_export.hpp"
#include "routecraft/validator.hpp"
#include "routecraft/vrp_parser.hpp"

#include <cmath>
#include <cstddef>
#include <exception>
#include <filesystem>
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using routecraft::Instance;
using routecraft::NodeIndex;
using routecraft::PairScoreTable;
using routecraft::Solution;

std::string fixture_dir;

void require(bool condition, const std::string& message) {
    if (!condition) {
        throw std::runtime_error(message);
    }
}

void require_parse_fails(
    const std::string& csv,
    std::size_t node_count,
    const std::string& expected_substring,
    const std::string& context) {
    std::istringstream input(csv);
    try {
        static_cast<void>(routecraft::parse_pair_scores_csv(input, node_count));
    } catch (const std::runtime_error& error) {
        const std::string message = error.what();
        require(message.find(expected_substring) != std::string::npos,
                context + ": thông điệp lỗi '" + message + "' không chứa '" + expected_substring + "'");
        return;
    }
    throw std::runtime_error(context + ": đáng lẽ phải ném std::runtime_error");
}

void require_same_solution(const Solution& a, const Solution& b, const std::string& message) {
    require(a.routes.size() == b.routes.size(), message + ": khác số tuyến");
    for (std::size_t index = 0; index < a.routes.size(); ++index) {
        require(a.routes[index].stops == b.routes[index].stops,
                message + ": khác tuyến " + std::to_string(index));
    }
}

void test_valid_file_and_symmetric_lookup() {
    const std::string csv =
        "i,j,score\n"
        "2,3,-1.25\n"
        "1,2,4.5\n"
        "1,3,0.0e0\n";
    std::istringstream input(csv);
    const PairScoreTable table = routecraft::parse_pair_scores_csv(input, 4);
    require(table.node_count() == 4, "số node phải là 4");
    require(table.pair_count() == 3, "số cặp phải là 3");
    require(table(1, 2) == 4.5 && table(2, 1) == 4.5, "tra cứu đối xứng (1,2)");
    require(table(1, 3) == 0.0 && table(3, 1) == 0.0, "tra cứu đối xứng (1,3)");
    require(table(2, 3) == -1.25 && table(3, 2) == -1.25, "tra cứu đối xứng (2,3)");

    bool rejected = false;
    try {
        static_cast<void>(table(0, 1));
    } catch (const std::out_of_range&) {
        rejected = true;
    }
    require(rejected, "tra cứu depot 0 phải ném out_of_range");
}

void test_crlf_and_trailing_empty_line() {
    const std::string crlf_csv =
        "i,j,score\r\n"
        "1,2,3.5\r\n"
        "1,3,+2.0e1\r\n"
        "2,3,-0.5\r\n"
        "\r\n";
    std::istringstream input(crlf_csv);
    const PairScoreTable table = routecraft::parse_pair_scores_csv(input, 4);
    require(table(1, 2) == 3.5, "CRLF (1,2)");
    require(table(1, 3) == 20.0, "CRLF (1,3)");
    require(table(2, 3) == -0.5, "CRLF (2,3)");

    // Dòng trống ở giữa file phải bị từ chối và chỉ rõ số dòng.
    const std::string mid_blank =
        "i,j,score\n"
        "1,2,3.5\n"
        "\n"
        "1,3,2.0\n"
        "2,3,1.0\n";
    require_parse_fails(mid_blank, 4, "dòng 3", "dòng trống giữa file");
}

void test_bad_header() {
    require_parse_fails("", 4, "dòng 1", "file rỗng");
    require_parse_fails("i,j,value\n1,2,1\n1,3,1\n2,3,1\n", 4, "dòng 1", "sai tên cột");
    require_parse_fails("i, j, score\n1,2,1\n1,3,1\n2,3,1\n", 4, "dòng 1", "dư khoảng trắng header");
}

void test_wrong_field_count() {
    require_parse_fails("i,j,score\n1,2\n1,3,1\n2,3,1\n", 4, "dòng 2", "2 trường");
    require_parse_fails("i,j,score\n1,2,1,9\n1,3,1\n2,3,1\n", 4, "dòng 2", "4 trường");
    require_parse_fails("i,j,score\n1\n", 4, "dòng 2", "1 trường");
}

void test_invalid_pair_order_and_range() {
    require_parse_fails("i,j,score\n2,2,1.0\n", 4, "dòng 2", "i == j");
    require_parse_fails("i,j,score\n3,1,1.0\n", 4, "dòng 2", "i > j");
    require_parse_fails("i,j,score\n0,1,1.0\n", 4, "dòng 2", "i == 0");
    require_parse_fails("i,j,score\n1,4,1.0\n", 4, "dòng 2", "j == node_count");
    require_parse_fails("i,j,score\n-1,2,1.0\n", 4, "dòng 2", "i âm");
    require_parse_fails("i,j,score\n1,2a,1.0\n", 4, "dòng 2", "j có ký tự thừa");
}

void test_missing_and_duplicate_pairs() {
    const std::string missing =
        "i,j,score\n"
        "1,2,1.0\n"
        "2,3,2.0\n";
    require_parse_fails(missing, 4, "(1, 3)", "thiếu cặp phải báo cặp đầu tiên bị thiếu");

    const std::string duplicate =
        "i,j,score\n"
        "1,2,1.0\n"
        "1,3,2.0\n"
        "1,2,3.0\n"
        "2,3,4.0\n";
    require_parse_fails(duplicate, 4, "dòng 4", "trùng cặp phải báo số dòng");
}

void test_invalid_scores() {
    const std::vector<std::string> bad_scores{
        "nan", "NaN", "inf", "-inf", "+inf", "infinity", "1.5x", "0x1p2", "", " 1.5", "1.5 ", "1e309", "1e"};
    for (const std::string& bad : bad_scores) {
        const std::string csv =
            "i,j,score\n"
            "1,2,1.0\n"
            "1,3," + bad + "\n"
            "2,3,2.0\n";
        require_parse_fails(csv, 4, "dòng 3", "score không hợp lệ: '" + bad + "'");
    }
}

void test_one_customer_zero_pairs() {
    std::istringstream input("i,j,score\n");
    const PairScoreTable table = routecraft::parse_pair_scores_csv(input, 2);
    require(table.pair_count() == 0, "1 khách hàng có 0 cặp");
    require_parse_fails("i,j,score\n1,2,1.0\n", 2, "dòng 2", "1 khách hàng không được có dòng cặp");
}

void test_missing_file_throws_runtime_error() {
    bool threw = false;
    try {
        static_cast<void>(routecraft::load_pair_scores_csv("khong-ton-tai-sprint3.csv", 4));
    } catch (const std::runtime_error&) {
        threw = true;
    }
    require(threw, "mở file không tồn tại phải ném std::runtime_error");
}

void test_classic_savings_equivalence_on_fixtures() {
    // Kiểm tra trực tiếp với fixture sprint3-toy-scores.csv trên sprint1-toy.vrp.
    const Instance toy = routecraft::parse_cvrplib_file(std::filesystem::path(fixture_dir) / "sprint1-toy.vrp");
    const PairScoreTable toy_table = routecraft::load_pair_scores_csv(
        (std::filesystem::path(fixture_dir) / "sprint3-toy-scores.csv").string(), toy.nodes.size());
    const Solution w0_toy = routecraft::solve_clarke_wright_w0(toy).solution;
    const Solution csv_toy = routecraft::solve_clarke_wright(toy, toy_table).solution;
    require_same_solution(csv_toy, w0_toy, "sprint1-toy với sprint3-toy-scores.csv phải trùng W0");
    require(routecraft::validate_solution(toy, csv_toy).feasible, "nghiệm sprint1-toy phải hợp lệ");

    // Tạo CSV savings gốc d(0,i)+d(0,j)-d(i,j) cho thêm các fixture khác và kiểm tra trùng W0.
    const std::vector<std::string> names{
        "sprint1-depot-not-first.vrp", "sprint1-full-capacity.vrp", "sprint1-noncontiguous-ids.vrp",
        "sprint1-one-customer.vrp"};
    for (const std::string& name : names) {
        const Instance instance = routecraft::parse_cvrplib_file(std::filesystem::path(fixture_dir) / name);
        const routecraft::DistanceMatrix distances(instance);
        std::ostringstream csv;
        csv << "i,j,score\n";
        for (NodeIndex i = 1; i < instance.nodes.size(); ++i) {
            for (NodeIndex j = i + 1; j < instance.nodes.size(); ++j) {
                const auto savings = distances(0, i) + distances(0, j) - distances(i, j);
                csv << i << ',' << j << ',' << savings << '\n';
            }
        }
        std::istringstream input(csv.str());
        const PairScoreTable table = routecraft::parse_pair_scores_csv(input, instance.nodes.size());
        const Solution w0 = routecraft::solve_clarke_wright_w0(instance).solution;
        const Solution from_csv = routecraft::solve_clarke_wright(instance, table).solution;
        require_same_solution(from_csv, w0, name + " phải trùng W0");
        require(routecraft::validate_solution(instance, from_csv).feasible, name + " phải hợp lệ");
    }
}

void test_cw_scores_export_format() {
    const Instance instance = routecraft::parse_cvrplib_file(std::filesystem::path(fixture_dir) / "sprint1-toy.vrp");
    const PairScoreTable table = routecraft::load_pair_scores_csv(
        (std::filesystem::path(fixture_dir) / "sprint3-toy-scores.csv").string(), instance.nodes.size());
    const routecraft::ClarkeWrightResult solved = routecraft::solve_clarke_wright(instance, table);
    const routecraft::ValidationResult validation = routecraft::validate_solution(instance, solved.solution);
    require(validation.feasible, "tiền điều kiện export: nghiệm phải hợp lệ");

    routecraft::SolutionMethod method;
    method.name = "cw-scores";
    method.scores_file = "dir\\sprint3-toy-scores.csv";

    const std::string json = routecraft::serialize_solution_json(instance, solved.solution, validation, {}, method);
    require(json.find("\"method\": \"cw-scores\"") != std::string::npos, "JSON phải ghi method cw-scores");
    require(json.find("\"parameters\": {\"scores_file\": \"dir\\\\sprint3-toy-scores.csv\"}") != std::string::npos,
            "JSON phải ghi parameters.scores_file đúng và thoát dấu gạch chéo");

    const std::string txt = routecraft::serialize_solution_txt(instance, solved.solution, validation, {}, method);
    require(txt.find("Method: cw-scores\n") != std::string::npos, "TXT phải ghi Method: cw-scores");
    require(txt.find("Parameters: scores_file=dir\\sprint3-toy-scores.csv\n") != std::string::npos,
            "TXT phải ghi Parameters: scores_file=...");
}

struct TestCase {
    const char* name;
    std::function<void()> run;
};

}  // namespace

int main(int argc, char* argv[]) {
    if (argc != 2) {
        std::cerr << "Cách dùng: routecraft_score_file_tests <thư mục fixtures>\n";
        return 2;
    }
    fixture_dir = argv[1];

    const std::vector<TestCase> test_cases{
        {"file_hop_le_va_tra_cuu_doi_xung", test_valid_file_and_symmetric_lookup},
        {"crlf_va_dong_trong_cuoi_file", test_crlf_and_trailing_empty_line},
        {"tieu_de_sai", test_bad_header},
        {"sai_so_truong", test_wrong_field_count},
        {"chi_so_khong_hop_le", test_invalid_pair_order_and_range},
        {"thieu_va_trung_cap", test_missing_and_duplicate_pairs},
        {"score_khong_hop_le", test_invalid_scores},
        {"mot_khach_khong_co_cap", test_one_customer_zero_pairs},
        {"file_khong_ton_tai", test_missing_file_throws_runtime_error},
        {"tuong_duong_w0_tren_fixture", test_classic_savings_equivalence_on_fixtures},
        {"xuat_json_txt_cw_scores", test_cw_scores_export_format},
    };

    int failed_tests = 0;
    for (const TestCase& test_case : test_cases) {
        try {
            test_case.run();
            std::cout << "[PASS] " << test_case.name << '\n';
        } catch (const std::exception& exception) {
            ++failed_tests;
            std::cerr << "[FAIL] " << test_case.name << ": " << exception.what() << '\n';
        }
    }
    return failed_tests == 0 ? 0 : 1;
}
