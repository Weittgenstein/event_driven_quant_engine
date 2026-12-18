#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// v2 uses native byte order, aligned C-contiguous arrays and binary64 prices.
// The caller owns all buffers and guarantees the declared lengths. The library
// reads them synchronously and retains no pointers. Check the ABI before use.
uint32_t qfe_replay_abi(void);

typedef struct QfeInput {
    uint64_t sessions, symbols, accounts, cells, orders;
    int64_t lot;
    double capital, weight, per_share, minimum, bps;
    const int64_t* times;               // [sessions], UTC nanoseconds
    const double *open, *close;        // [sessions, symbols], cells each
    const int64_t *dividend_units, *dividend_scale; // [cells], reduced, zero = 0/1
    const int64_t *numerator, *denominator; // [cells], reduced split ratios
    const int64_t* quantities;          // [accounts, sessions, symbols], orders
} QfeInput;

enum QfeResult {
    QFE_OK, QFE_POINTER, QFE_SIZE, QFE_CONFIG, QFE_TIME, QFE_BAR, QFE_QUANTITY,
    QFE_FRACTIONAL, QFE_OVERFLOW
};

// An absent bar has two NaNs, no dividend and a split ratio of 1/1.
// Each dividend is nonnegative. Its denominator and each reduced account
// credit numerator must be <= 2^53 so only the final division rounds.
// A zero quantity denotes no instruction. Positive buys and negative sells
// are whole shares. Lot and risk checks belong to order processing.
int qfe_validate(const QfeInput* input);

// Status and actual execution costs are indexed by submission, even when
// the terminal event arrived at the following open. For rejections 6..10,
// add 10 if the order passed the close check and failed at that open.
enum QfeStatus {
    QFE_NONE = 0, QFE_FILLED, QFE_END, QFE_SPLIT, QFE_NO_OPEN, QFE_NO_CLOSE,
    QFE_LOT, QFE_SHORT, QFE_SELL_FEE, QFE_CASH, QFE_WEIGHT
};

typedef struct QfeOutput {
    uint64_t orders, snapshots;       // snapshots = accounts * sessions
    int64_t* positions;              // [orders], close holdings
    uint8_t* status;                 // [orders], QfeStatus
    double *prices, *fees;           // [orders], zero unless filled
    double *cash, *nav, *commission, *reserved; // [snapshots], close ledger
} QfeOutput;

// All output buffers must be writable and disjoint from one another and
// from input. On any nonzero return discard the entire output.
int qfe_replay(const QfeInput* input, QfeOutput* output);

#ifdef __cplusplus
}
#endif
