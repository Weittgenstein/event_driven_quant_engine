#include "replay.h"
#include <cmath>
#include <cstddef>
#include <limits>
#include <numeric>

namespace {
static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559);

bool positive(double x) { return std::isfinite(x) && x > 0; }
bool nonnegative(double x) { return std::isfinite(x) && x >= 0; }

bool valid_bar(const QfeInput& in, std::size_t i) {
    const auto n = in.numerator[i], d = in.denominator[i];
    const double open = in.open[i], close = in.close[i], dividend = in.dividend[i];
    if (std::isnan(open) && std::isnan(close)) {
        return dividend == 0 && n == 1 && d == 1;
    }
    return positive(open) && positive(close) && nonnegative(dividend)
        && n > 0 && d > 0 && std::gcd(n, d) == 1;
}
}

uint32_t qfe_replay_abi() { return 1; }

int qfe_validate(const QfeInput* input) {
    if (!input) return QFE_POINTER;
    const auto& in = *input;
    if (!in.times || !in.open || !in.close || !in.dividend ||
        !in.numerator || !in.denominator || !in.quantities) {
        return QFE_POINTER;
    }
    // Bound byte lengths and products before multiplying or indexing.
    constexpr auto max_items = PTRDIFF_MAX / sizeof(double);
    if (!in.sessions || !in.symbols || !in.accounts ||
        in.sessions > max_items / in.symbols || in.cells != in.sessions * in.symbols ||
        in.cells > max_items / in.accounts || in.orders != in.cells * in.accounts) {
        return QFE_SIZE;
    }
    if (in.lot <= 0 || !positive(in.capital) || !positive(in.weight) || in.weight > 1 ||
        !nonnegative(in.per_share) || !nonnegative(in.minimum) ||
        !nonnegative(in.bps) || in.bps >= 10000) {
        return QFE_CONFIG;
    }
    for (std::size_t i = 0; i < in.sessions; ++i) {
        if (in.times[i] == INT64_MIN || (i && in.times[i] <= in.times[i-1])) return QFE_TIME;
    }
    for (std::size_t i = 0; i < in.cells; ++i) {
        if (!valid_bar(in, i)) return QFE_BAR;
    }
    for (std::size_t i = 0; i < in.orders; ++i) {
        if (in.quantities[i] == INT64_MIN) return QFE_QUANTITY;
    }
    return QFE_OK;
}
