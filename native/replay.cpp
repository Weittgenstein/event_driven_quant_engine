#include "replay.h"
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <limits>
#include <numeric>
#include <vector>

namespace {
static_assert(sizeof(double) == 8 && std::numeric_limits<double>::is_iec559);
constexpr int64_t exact_limit = int64_t{1} << 53;

bool positive(double x) { return std::isfinite(x) && x > 0; }
bool nonnegative(double x) { return std::isfinite(x) && x >= 0; }

bool valid_bar(const QfeInput& in, std::size_t i) {
    const auto n = in.numerator[i], d = in.denominator[i];
    const auto units = in.dividend_units[i], scale = in.dividend_scale[i];
    const double open = in.open[i], close = in.close[i];
    if (std::isnan(open) && std::isnan(close)) {
        return units == 0 && scale == 1 && n == 1 && d == 1;
    }
    return positive(open) && positive(close)
        && units >= 0 && scale > 0 && scale <= exact_limit && std::gcd(units, scale) == 1
        && n > 0 && d > 0 && std::gcd(n, d) == 1;
}
}

uint32_t qfe_replay_abi() { return 2; }

int qfe_validate(const QfeInput* input) {
    if (!input) return QFE_POINTER;
    const auto& in = *input;
    if (!in.times || !in.open || !in.close || !in.dividend_units || !in.dividend_scale ||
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

namespace {
double checked(double value) {
    if (!std::isfinite(value)) throw QFE_OVERFLOW;
    return value;
}

struct Holding {
    int64_t shares = 0;
    double mark = 0, reserve = 0;

    double credit(int64_t units, int64_t scale) const {
        if (!units || !shares) return 0;
        // Cancel before multiplying. Both operands of the division are exact
        // binary64 integers, avoiding an earlier rounding of the per-share rate.
        const auto factor = std::gcd(shares, scale);
        const auto count = shares / factor;
        if (count > exact_limit / units) throw QFE_OVERFLOW;
        return static_cast<double>(count * units) / static_cast<double>(scale / factor);
    }

    void split(int64_t n, int64_t d) {
        // Reduced fraction, so division must be exact before multiplication.
        if (shares % d) throw QFE_FRACTIONAL;
        if (shares / d > INT64_MAX / n) throw QFE_OVERFLOW;
        shares = shares / d * n;
    }
};

// Sum in symbol order with compensation, including after fills release cash.
template<class Value>
double total(const std::vector<Holding>& holdings, Value value) {
    double sum = 0, error = 0;
    for (const auto& holding : holdings) {
        const auto x = value(holding);
        const auto next = sum + x;
        error += (sum >= x) ? (sum - next) + x : (x - next) + sum;
        sum = next;
    }
    return checked(sum + error);
}

struct Quote {
    int64_t change;
    double price, fee, gross;
};

class Account {
    const QfeInput& in;
    QfeOutput& out;
    std::vector<Holding> holdings;
    double cash, commission = 0;
    static constexpr double tolerance = 1e-8;
    static constexpr uint8_t pending = 255;

    double nav() const {
        return checked(cash + total(holdings, [](const Holding& h) {
            return static_cast<double>(h.shares) * h.mark;
        }));
    }

    double reserved() const {
        return total(holdings, [](const Holding& h) { return h.reserve; });
    }

    Quote quote(double mark, int64_t change) const {
        const auto quantity = static_cast<double>(std::abs(change));
        const auto price = mark * (1 + (change > 0 ? in.bps : -in.bps) / 10000);
        if (!positive(price)) throw QFE_OVERFLOW;
        const auto fee = std::max(in.minimum, checked(quantity * in.per_share));
        return {change, price, fee, checked(quantity * price)};
    }

    uint8_t rejection(const Holding& h, const Quote& q) const {
        const auto amount = std::abs(q.change);
        if (amount % in.lot && q.change != -h.shares) return QFE_LOT;
        const double other = reserved() - h.reserve;
        if (q.change < 0) {
            if (amount > h.shares) return QFE_SHORT;
            return checked(cash + q.gross - q.fee) < other - tolerance ? QFE_SELL_FEE : QFE_NONE;
        }
        if (checked(q.gross + q.fee) > cash - other + tolerance) return QFE_CASH;
        if (amount > INT64_MAX - h.shares) throw QFE_OVERFLOW;
        const auto value = checked(static_cast<double>(h.shares + amount) * h.mark);
        const auto after = checked(nav() - q.fee - static_cast<double>(amount) * (q.price - h.mark));
        return after <= 0 || value > in.weight * after + tolerance ? QFE_WEIGHT : QFE_NONE;
    }

    void match(Holding& h, double open, std::size_t order) {
        if (std::isnan(open)) {
            out.status[order] = QFE_NO_OPEN;
            return;
        }
        const auto q = quote(open, in.quantities[order]);
        if (const auto reason = rejection(h, q)) {
            out.status[order] = static_cast<uint8_t>(10 + reason);
            return;
        }
        // Charges change the cash account. Every check at this open uses
        // the same unslipped marks and the shares after all preceding fills.
        cash = checked(cash - ((q.change > 0 ? q.gross : -q.gross) + q.fee));
        commission = checked(commission + q.fee);
        h.shares += q.change;
        out.status[order] = QFE_FILLED;
        out.prices[order] = q.price;
        out.fees[order] = q.fee;
    }

    void opening(std::size_t bars, std::size_t prior) {
        // All split cancellations release reservations before the first match.
        for (std::size_t s = 0; s < holdings.size(); ++s) {
            auto& h = holdings[s];
            const auto i = bars + s;
            cash = checked(cash + h.credit(in.dividend_units[i], in.dividend_scale[i]));
            if (in.numerator[i] != in.denominator[i]) {
                h.split(in.numerator[i], in.denominator[i]);
                if (out.status[prior + s] == pending) out.status[prior + s] = QFE_SPLIT;
                h.reserve = 0;
            }
            if (!std::isnan(in.open[i])) h.mark = in.open[i];
        }
        for (std::size_t s = 0; s < holdings.size(); ++s) {
            if (out.status[prior + s] == pending) {
                match(holdings[s], in.open[bars + s], prior + s);
                holdings[s].reserve = 0;
            }
        }
    }

    uint8_t submit(Holding& h, double close, int64_t change, bool last) {
        if (!change) return QFE_NONE;
        if (std::isnan(close)) return QFE_NO_CLOSE;
        const auto q = quote(close, change);
        if (const auto reason = rejection(h, q)) return reason;
        if (change > 0) h.reserve = q.gross + q.fee;
        if (last) return QFE_END;
        return pending;
    }

public:
    Account(const QfeInput& input, QfeOutput& output)
        : in(input), out(output), holdings(in.symbols), cash(in.capital) {}

    void run(std::size_t account) {
        for (std::size_t t = 0; t < in.sessions; ++t) {
            const auto bars = t * in.symbols;
            const auto row = account * in.sessions + t;
            const auto orders = row * in.symbols;
            const bool last = t + 1 == in.sessions;
            // Accounts start flat with no working orders.
            if (t) opening(bars, orders - in.symbols);
            for (std::size_t s = 0; s < holdings.size(); ++s) {
                const auto close = in.close[bars + s];
                if (!std::isnan(close)) holdings[s].mark = close;
            }
            for (std::size_t s = 0; s < holdings.size(); ++s) {
                const auto k = orders + s;
                out.positions[k] = holdings[s].shares;
                out.prices[k] = out.fees[k] = 0;
                out.status[k] = submit(holdings[s], in.close[bars+s], in.quantities[k], last);
            }
            out.cash[row] = cash;
            out.nav[row] = nav();
            out.commission[row] = commission;
            out.reserved[row] = last ? 0 : reserved();
        }
    }
};
}

int qfe_replay(const QfeInput* input, QfeOutput* output) {
    if (const auto error = qfe_validate(input)) return error;
    if (!output || !output->positions || !output->status || !output->prices || !output->fees ||
        !output->cash || !output->nav || !output->commission || !output->reserved) return QFE_POINTER;
    if (output->orders != input->orders ||
        output->snapshots != input->accounts * input->sessions) return QFE_SIZE;
    try {
        for (std::size_t a = 0; a < input->accounts; ++a) Account(*input, *output).run(a);
        return QFE_OK;
    } catch (QfeResult code) {
        return code;
    } catch (...) {
        // Includes failed allocation of the per-account working set.
        return QFE_OVERFLOW;
    }
}
