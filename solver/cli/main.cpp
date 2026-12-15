#include "routecraft/clarke_wright.hpp"
#include "routecraft/nearest_neighbor.hpp"
#include "routecraft/result_export.hpp"
#include "routecraft/score_file.hpp"
#include "routecraft/validator.hpp"
#include "routecraft/version.hpp"
#include "routecraft/vrp_parser.hpp"

#include <chrono>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iomanip>
#include <iostream>
#include <locale>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace {

void print_help(std::ostream& stream) {
    stream << "Cách dùng: routecraft [--help|-h|--version] | solve --input <file.vrp> --method nn|cw|cw-grid|cw-scores [--lambda L] [--mu M] [--nu N] [--grid-lambda S:E:STEP] [--grid-mu S:E:STEP] [--grid-nu S:E:STEP] [--grid-out <file.csv>] [--scores <file.csv>] --format json|txt\n"
           << "\n"
           << "Lệnh:\n"
           << "  --help, -h   Hiển thị hướng dẫn này.\n"
           << "  --version    Hiển thị phiên bản.\n"
           << "  solve        Đọc CVRP, chạy Nearest Neighbor (nn) hoặc Clarke–Wright parallel (cw, cw-grid, cw-scores) và xuất nghiệm.\n"
           << "\n"
           << "--lambda, --mu, --nu (mặc định 1, 0, 0) chỉ dùng với --method cw.\n"
           << "cw-grid chạy cả lưới W1 trong một tiến trình và xuất nghiệm tốt nhất; --grid-lambda, --grid-mu, --grid-nu\n"
           << "(dạng START:STOP:STEP, mặc định 0.1:2:0.1, 0:2:0.1, 0:2:0.1) và --grid-out <file.csv> chỉ dùng với --method cw-grid.\n"
           << "cw-scores chạy Clarke–Wright theo thứ tự điểm cặp đọc từ file CSV; --scores <file.csv> bắt buộc và chỉ dùng với --method cw-scores.\n"
           << "--format nhận json hoặc txt.\n";
}

bool parse_finite(const std::string& text, double& value) {
    if (text.empty()) return false;
    char* end = nullptr;
    value = std::strtod(text.c_str(), &end);
    return end == text.c_str() + text.size() && std::isfinite(value);
}

// START:STOP:STEP, ba số hữu hạn.
bool parse_range(const std::string& text, routecraft::ParameterRange& range) {
    const std::size_t first = text.find(':');
    if (first == std::string::npos) return false;
    const std::size_t second = text.find(':', first + 1);
    if (second == std::string::npos || text.find(':', second + 1) != std::string::npos) return false;
    return parse_finite(text.substr(0, first), range.start) &&
           parse_finite(text.substr(first + 1, second - first - 1), range.stop) &&
           parse_finite(text.substr(second + 1), range.step);
}

int usage_error(std::string_view message) {
    std::cerr << "Lỗi: " << message << "\n";
    print_help(std::cerr);
    return 2;
}

// Ghi chi phí từng bộ tham số của lưới W1 ra CSV (kết thúc dòng LF, độ chính xác 17 chữ số có nghĩa).
void write_grid_csv(
    const std::string& path,
    const std::vector<routecraft::ClarkeWrightGridEntry>& entries) {
    std::ofstream output(path, std::ios::binary | std::ios::trunc);
    if (!output.is_open()) {
        throw std::runtime_error("Không thể mở file để ghi kết quả lưới: " + path);
    }
    output.imbue(std::locale::classic());
    output << std::setprecision(17);
    output << "lambda,mu,nu,total_distance,num_routes\n";
    for (const routecraft::ClarkeWrightGridEntry& entry : entries) {
        output << entry.parameters.lambda << ','
               << entry.parameters.mu << ','
               << entry.parameters.nu << ','
               << entry.total_distance << ','
               << entry.num_routes << '\n';
    }
    output.flush();
    if (!output) {
        throw std::runtime_error("Lỗi khi ghi file kết quả lưới: " + path);
    }
}

int solve(int argc, char* argv[]) {
    std::string input_path;
    std::string method;
    std::string format;
    bool input_seen = false;
    bool method_seen = false;
    bool format_seen = false;
    routecraft::ClarkeWrightParameters parameters;
    bool lambda_seen = false;
    bool mu_seen = false;
    bool nu_seen = false;
    routecraft::ClarkeWrightGrid grid;
    bool grid_lambda_seen = false;
    bool grid_mu_seen = false;
    bool grid_nu_seen = false;
    std::string grid_out_path;
    bool grid_out_seen = false;
    std::string scores_path;
    bool scores_seen = false;
    for (int index = 2; index < argc; index += 2) {
        if (index + 1 >= argc) return usage_error("Thiếu giá trị cho tham số");
        const std::string_view option{argv[index]};
        const std::string value{argv[index + 1]};
        if (option == "--input" && !input_seen) {
            input_seen = true;
            input_path = value;
        } else if (option == "--method" && !method_seen) {
            method_seen = true;
            method = value;
        } else if (option == "--format" && !format_seen) {
            format_seen = true;
            format = value;
        } else if (option == "--scores" && !scores_seen) {
            scores_seen = true;
            scores_path = value;
        } else if (option == "--grid-out" && !grid_out_seen) {
            grid_out_seen = true;
            grid_out_path = value;
        } else if ((option == "--grid-lambda" && !grid_lambda_seen) ||
                   (option == "--grid-mu" && !grid_mu_seen) ||
                   (option == "--grid-nu" && !grid_nu_seen)) {
            routecraft::ParameterRange range;
            if (!parse_range(value, range)) {
                return usage_error("Giá trị của " + std::string(option) + " phải có dạng START:STOP:STEP (số hữu hạn)");
            }
            if (option == "--grid-lambda") { grid_lambda_seen = true; grid.lambda = range; }
            else if (option == "--grid-mu") { grid_mu_seen = true; grid.mu = range; }
            else { grid_nu_seen = true; grid.nu = range; }
        } else if ((option == "--lambda" && !lambda_seen) ||
                   (option == "--mu" && !mu_seen) ||
                   (option == "--nu" && !nu_seen)) {
            double number = 0.0;
            if (!parse_finite(value, number)) {
                return usage_error("Giá trị của " + std::string(option) + " phải là số hữu hạn");
            }
            if (option == "--lambda") { lambda_seen = true; parameters.lambda = number; }
            else if (option == "--mu") { mu_seen = true; parameters.mu = number; }
            else { nu_seen = true; parameters.nu = number; }
        }
        else return usage_error("Tham số không hỗ trợ hoặc bị lặp: " + std::string(option));
    }
    if (!input_seen || !method_seen || !format_seen ||
        input_path.empty() || method.empty() || format.empty()) {
        return usage_error("solve yêu cầu --input, --method và --format");
    }
    if (method != "nn" && method != "cw" && method != "cw-grid" && method != "cw-scores") {
        return usage_error("--method chỉ nhận nn, cw, cw-grid hoặc cw-scores");
    }
    if (method != "cw" && (lambda_seen || mu_seen || nu_seen)) {
        return usage_error("--lambda, --mu, --nu chỉ dùng với --method cw");
    }
    if (method != "cw-grid" && (grid_lambda_seen || grid_mu_seen || grid_nu_seen)) {
        return usage_error("--grid-lambda, --grid-mu, --grid-nu chỉ dùng với --method cw-grid");
    }
    if (method != "cw-grid" && grid_out_seen) {
        return usage_error("--grid-out chỉ dùng với --method cw-grid");
    }
    if (grid_out_seen && grid_out_path.empty()) {
        return usage_error("Đường dẫn của --grid-out không được rỗng");
    }
    if (method != "cw-scores" && scores_seen) {
        return usage_error("--scores chỉ dùng với --method cw-scores");
    }
    if (method == "cw-scores" && (!scores_seen || scores_path.empty())) {
        return usage_error("--method cw-scores yêu cầu --scores <file.csv>");
    }
    if (method == "cw-grid") {
        try {
            routecraft::validate_clarke_wright_grid(grid);
        } catch (const std::invalid_argument& exception) {
            return usage_error(exception.what());
        }
    }
    if (format != "json" && format != "txt") return usage_error("--format chỉ nhận json hoặc txt");

    try {
        const routecraft::Instance instance = routecraft::parse_cvrplib_file(input_path);
        routecraft::Solution solution;
        double construction_time_ms = 0.0;
        routecraft::SolutionMethod solution_method{method, parameters.lambda, parameters.mu, parameters.nu};
        std::vector<routecraft::ClarkeWrightGridEntry> grid_entries;
        if (method == "cw") {
            routecraft::ClarkeWrightResult result = routecraft::solve_clarke_wright_w1(instance, parameters);
            solution = std::move(result.solution);
            construction_time_ms = result.construction_time_ms;
        } else if (method == "cw-grid") {
            routecraft::ClarkeWrightGridResult result =
                routecraft::solve_clarke_wright_w1_grid(instance, grid, grid_out_seen);
            solution = std::move(result.solution);
            construction_time_ms = result.construction_time_ms;
            solution_method.lambda = result.best_parameters.lambda;
            solution_method.mu = result.best_parameters.mu;
            solution_method.nu = result.best_parameters.nu;
            solution_method.grid = grid;
            solution_method.configurations = result.configurations;
            grid_entries = std::move(result.entries);
        } else if (method == "cw-scores") {
            const routecraft::PairScoreTable score_table =
                routecraft::load_pair_scores_csv(scores_path, instance.nodes.size());
            routecraft::ClarkeWrightResult result =
                routecraft::solve_clarke_wright(instance, std::cref(score_table));
            solution = std::move(result.solution);
            construction_time_ms = result.construction_time_ms;
            solution_method.scores_file = scores_path;
        } else {
            routecraft::NearestNeighborResult result = routecraft::solve_nearest_neighbor(instance);
            solution = std::move(result.solution);
            construction_time_ms = result.construction_time_ms;
        }
        const auto validation_started = std::chrono::steady_clock::now();
        const routecraft::ValidationResult validation = routecraft::validate_solution(instance, solution);
        const auto validation_finished = std::chrono::steady_clock::now();
        const routecraft::SolutionTimings timings{
            construction_time_ms,
            std::chrono::duration<double, std::milli>(validation_finished - validation_started).count(),
        };
        if (!validation.feasible) {
            std::cerr << "Lỗi: Nghiệm bị validator từ chối:\n";
            for (const std::string& error : validation.errors) std::cerr << "- " << error << "\n";
            return 1;
        }
        if (grid_out_seen) {
            write_grid_csv(grid_out_path, grid_entries);
        }
        if (format == "json") {
            std::cout << routecraft::serialize_solution_json(instance, solution, validation, timings, solution_method);
        } else {
            std::cout << routecraft::serialize_solution_txt(instance, solution, validation, timings, solution_method);
        }
        return 0;
    } catch (const std::exception& exception) {
        std::cerr << "Lỗi: " << exception.what() << "\n";
        return 1;
    }
}

}  // namespace

int main(int argc, char* argv[]) {
    if (argc == 1) {
        print_help(std::cerr);
        return 2;
    }

    const std::string_view argument{argv[1]};
    if (argument == "--help" || argument == "-h") {
        if (argc != 2) return usage_error("--help không nhận thêm tham số");
        print_help(std::cout);
        return 0;
    }
    if (argument == "--version") {
        if (argc != 2) return usage_error("--version không nhận thêm tham số");
        std::cout << "routecraft " << routecraft::version() << "\n";
        return 0;
    }
    if (argument == "solve") {
        return solve(argc, argv);
    }

    return usage_error("Tùy chọn hoặc lệnh không hỗ trợ");
}
