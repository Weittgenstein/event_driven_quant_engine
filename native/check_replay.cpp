#include "replay.h"
#include <array>
#include <cmath>
#include <limits>

namespace {
bool near(double a, double b) { return std::abs(a - b) < 1e-10; }

int check_dividends() {
    int64_t times[] = {1, 2, 3, 4}, one[] = {1, 1, 1, 1};
    double marks[] = {1, 1, 1, 1};
    int64_t units[] = {0, 0, 113, 0}, scale[] = {1, 1, 100, 1};
    int64_t qty[] = {200000000, 0, 226000000, 0};
    QfeInput in{4, 1, 1, 4, 4, 1, 200000000, 1, 0, 0, 0,
                times, marks, marks, units, scale, one, one, qty};
    int64_t positions[4];
    uint8_t status[4];
    double prices[4], fees[4], cash[4], nav[4], commission[4], reserved[4];
    QfeOutput out{4, 4, positions, status, prices, fees, cash, nav, commission, reserved};
    // Rounding $1.13 first makes the credit one ULP short and rejects the buy.
    if (qfe_replay(&in, &out) || cash[2] != 226000000 || cash[3] != 0 ||
        status[2] != QFE_FILLED || positions[3] != 426000000) return 27;
    units[2] = INT64_MAX;
    if (qfe_replay(&in, &out) != QFE_OVERFLOW) return 28;
    units[2] = INT64_MIN;
    if (qfe_validate(&in) != QFE_BAR) return 29;
    units[2] = 2;
    if (qfe_validate(&in) != QFE_BAR) return 30;
    units[2] = 1;
    scale[2] = 0;
    if (qfe_validate(&in) != QFE_BAR) return 31;
    constexpr int64_t limit = int64_t{1} << 53;
    scale[2] = limit + 1;
    if (qfe_validate(&in) != QFE_BAR) return 32;
    qty[0] = limit;
    qty[2] = 0;
    in.capital = static_cast<double>(limit);
    scale[2] = limit;
    if (qfe_replay(&in, &out) || cash[2] != 1) return 33;
    scale[2] = 1;
    if (qfe_replay(&in, &out) || cash[2] != in.capital) return 34;
    units[2] = 2;
    if (qfe_replay(&in, &out) != QFE_OVERFLOW) return 35;
    return 0;
}

int check_accounts() {
    int64_t times[] = {1, 2, 3, 4};
    double open[] = {30, 39, 30, 39.7, 15, NAN, 16, 39};
    double close[] = {30, 39, 30, 39, 15, NAN, 16, 39};
    int64_t units[] = {0, 0, 0, 0, 1, 0, 0, 0}, scale[] = {1, 1, 1, 1, 2, 1, 1, 1};
    int64_t num[] = {1, 1, 1, 1, 2, 1, 1, 1}, den[] = {1, 1, 1, 1, 1, 1, 1, 1};
    int64_t qty[] = {10, 10, -10, 10, -20, 5, 0, 5, -1, 10, 0, 0, 0, 0, 0, 0};
    QfeInput in{4, 2, 2, 8, 16, 1, 1000, .4, 0, 1, 100,
                times, open, close, units, scale, num, den, qty};
    int64_t positions[16];
    std::array<uint8_t, 16> status;
    double prices[16], fees[16], cash[8], nav[8], commission[8], reserved[8];
    QfeOutput out{16, 8, positions, status.data(), prices, fees, cash, nav, commission, reserved};
    if (qfe_replay(&in, nullptr) != QFE_POINTER) return 14;
    auto bad = out;
    bad.snapshots = 4;
    if (qfe_replay(&in, &bad) != QFE_SIZE) return 15;
    if (qfe_replay(&in, &out) != QFE_OK) return 16;

    // The second purchase, worth 397, exceeds 40% of 991.03 after the first
    // fill's costs. In the second account it fits under 40% of 995.03.
    constexpr std::array<uint8_t, 16> expected{1, 20, 3, 4, 1, 5, 0, 2, 7, 1};
    if (status != expected || !near(reserved[0], 698.9) || reserved[3] != 0) return 17;
    if (!near(prices[0], 30.3) || fees[0] != 1 || prices[1] != 0 || fees[1] != 0) return 18;
    // A $5 credit on ten prior shares precedes the 2:1 split. The new sell
    // closes twenty shares at the next open and pays a second commission.
    if (positions[4] != 20 || !near(cash[2], 701) || !near(nav[2], 1001)) return 19;
    if (positions[6] || !near(cash[3], 1016.8) || commission[3] != 2) return 20;
    if (positions[13] != 10 || !near(nav[6], 988.03) || commission[6] != 1) return 21;
    den[4] = 3;
    if (qfe_replay(&in, &out) != QFE_FRACTIONAL) return 22;
    den[4] = 1;
    num[4] = INT64_MAX;
    if (qfe_replay(&in, &out) != QFE_OVERFLOW) return 23;
    num[4] = 2;
    open[2] = std::numeric_limits<double>::max();
    if (qfe_replay(&in, &out) != QFE_OVERFLOW) return 24;

    // A later symbol's split releases its reservation before the first
    // symbol gaps up. With no split, that same buy must be rejected.
    open[2] = 80;
    in.weight = 1;
    num[3] = 2;
    if (qfe_replay(&in, &out) || status[0] != QFE_FILLED || status[1] != QFE_SPLIT) return 25;
    num[3] = 1;
    if (qfe_replay(&in, &out) || status[0] != 19 || status[1] != QFE_FILLED) return 26;
    return 0;
}
}

int main() {
    // Return numbered failures even in Release builds with assertions disabled.
    int64_t times[] = {-1, 0};
    double open[] = {10, NAN}, close[] = {11, NAN};
    int64_t units[] = {0, 0}, scale[] = {1, 1};
    int64_t num[] = {1, 1}, den[] = {1, 1}, qty[] = {10, 0, 0, -5};
    QfeInput in{2, 1, 2, 2, 4, 1, 1000, 1, .013, 1.30, 0,
                times, open, close, units, scale, num, den, qty};

    if (qfe_replay_abi() != 2 || qfe_validate(&in) != QFE_OK) return 1;
    auto bad = in;
    bad.numerator = nullptr;
    if (qfe_validate(nullptr) != QFE_POINTER || qfe_validate(&bad) != QFE_POINTER) return 2;
    bad = in;
    bad.orders = 3;
    if (qfe_validate(&bad) != QFE_SIZE) return 3;
    bad = in;
    bad.accounts = UINT64_MAX;
    if (qfe_validate(&bad) != QFE_SIZE) return 4;
    bad = in;
    bad.symbols = 0;
    if (qfe_validate(&bad) != QFE_SIZE) return 5;
    bad = in;
    bad.capital = INFINITY;
    if (qfe_validate(&bad) != QFE_CONFIG) return 6;
    times[0] = 0;
    if (qfe_validate(&in) != QFE_TIME) return 7;
    times[0] = INT64_MIN;
    if (qfe_validate(&in) != QFE_TIME) return 8;
    times[0] = -1;
    num[0] = den[0] = 2;
    if (qfe_validate(&in) != QFE_BAR) return 9;
    den[0] = 3;
    units[1] = 1;
    if (qfe_validate(&in) != QFE_BAR) return 10;
    units[1] = 0;
    close[1] = 11;
    if (qfe_validate(&in) != QFE_BAR) return 11;
    close[1] = NAN;
    qty[3] = INT64_MIN;
    if (qfe_validate(&in) != QFE_QUANTITY) return 12;
    qty[3] = INT64_MAX;
    if (qfe_validate(&in) != QFE_OK) return 13;
    if (const auto error = check_accounts()) return error;
    return check_dividends();
}
