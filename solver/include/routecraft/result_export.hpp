#pragma once

#include "routecraft/clarke_wright.hpp"
#include "routecraft/cvrp.hpp"

#include <cstddef>
#include <optional>
#include <string>

namespace routecraft {

struct SolutionTimings {
    double construction_time_ms{};
    double validation_time_ms{};
};

// Phương pháp đã sinh nghiệm. Tham số lambda/mu/nu chỉ được xuất khi method là "cw"
// hoặc "cw-grid"; với "cw-grid" đó là bộ tốt nhất, và `grid` phải có giá trị.
// Với "cw-scores", `scores_file` chứa đường dẫn file điểm cặp đúng như CLI nhận.
struct SolutionMethod {
    std::string name{"nn"};
    double lambda{1.0};
    double mu{0.0};
    double nu{0.0};
    std::optional<ClarkeWrightGrid> grid{};
    std::size_t configurations{};
    std::optional<std::string> scores_file{};
};

std::string serialize_solution_json(
    const Instance& instance,
    const Solution& solution,
    const ValidationResult& validation,
    const SolutionTimings& timings,
    const SolutionMethod& method = {});

std::string serialize_solution_txt(
    const Instance& instance,
    const Solution& solution,
    const ValidationResult& validation,
    const SolutionTimings& timings,
    const SolutionMethod& method = {});

}
