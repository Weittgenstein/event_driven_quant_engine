#pragma once
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

// v1 uses native byte order, aligned C-contiguous arrays and binary64 prices.
// The caller owns all buffers and guarantees the declared lengths. The library
// reads them synchronously and retains no pointers. Check the ABI before use.
uint32_t qfe_replay_abi(void);

typedef struct QfeInput {
    uint64_t sessions, symbols, accounts, cells, orders;
    int64_t lot;
    double capital, weight, per_share, minimum, bps;
    const int64_t* times;               // [sessions], UTC nanoseconds
    const double *open, *close, *dividend; // [sessions, symbols], cells each
    const int64_t *numerator, *denominator; // [cells], reduced split ratios
    const int64_t* quantities;          // [accounts, sessions, symbols], orders
} QfeInput;

enum QfeResult {
    QFE_OK, QFE_POINTER, QFE_SIZE, QFE_CONFIG, QFE_TIME, QFE_BAR, QFE_QUANTITY
};

// An absent bar has two NaNs, no dividend and a split ratio of 1/1.
// A zero quantity denotes no instruction. Positive buys and negative sells
// are whole shares. Lot and risk checks belong to order processing.
int qfe_validate(const QfeInput* input);

#ifdef __cplusplus
}
#endif
