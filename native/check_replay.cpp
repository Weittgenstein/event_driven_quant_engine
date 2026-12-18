#include "replay.h"
#include <cmath>

int main() {
    // Return numbered failures even in Release builds with assertions disabled.
    int64_t times[] = {-1, 0};
    double open[] = {10, NAN}, close[] = {11, NAN}, dividend[] = {0, 0};
    int64_t num[] = {1, 1}, den[] = {1, 1}, qty[] = {10, 0, 0, -5};
    QfeInput in{2, 1, 2, 2, 4, 1, 1000, 1, .013, 1.30, 0,
                times, open, close, dividend, num, den, qty};

    if (qfe_replay_abi() != 1 || qfe_validate(&in) != QFE_OK) return 1;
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
    dividend[1] = 1;
    if (qfe_validate(&in) != QFE_BAR) return 10;
    dividend[1] = 0;
    close[1] = 11;
    if (qfe_validate(&in) != QFE_BAR) return 11;
    close[1] = NAN;
    qty[3] = INT64_MIN;
    if (qfe_validate(&in) != QFE_QUANTITY) return 12;
    qty[3] = INT64_MAX;
    if (qfe_validate(&in) != QFE_OK) return 13;
}
