# SPDX-License-Identifier: GPL-3.0-or-later
"""Directed PC64 words common to both neighboring F2XM1 divisors."""
from f2xm1_division_exact_reference import DIVISORS, FRACTION_MASK, potentially_exact
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_tiny_interval_reference import LOWER as SOFTWARE_LOWER, UPPER as SOFTWARE_UPPER

# Share the high 64 coefficient bits with the reduced envelope. An outward
# interval of exactly 256 units keeps the width a single shifted fraction.
LOWER = (SOFTWARE_LOWER & ~255) + 130
UPPER = LOWER + 256
QUANTUM = 1 << 72
assert LOWER * DIVISORS[1] <= NORMAL_PRODUCT <= UPPER * DIVISORS[0]
assert LOWER <= SOFTWARE_LOWER < SOFTWARE_UPPER <= UPPER


def endpoints(raw):
    fraction = raw & FRACTION_MASK
    return fraction * LOWER, fraction * UPPER


def admission(raw, rc):
    low, high = endpoints(raw)
    if potentially_exact(raw):
        return None, 'exact-divisor'
    if low < NORMAL_PRODUCT <= high:
        return None, 'range-boundary'
    if high >= NORMAL_PRODUCT:
        return None, 'normal'
    if rc == 2:
        if high > NORMAL_PRODUCT - QUANTUM // 2:
            return None, 'early-carry'
        first = (low + QUANTUM - 1) // QUANTUM
        last = (high + QUANTUM - 1) // QUANTUM
    else:
        first = low // QUANTUM
        last = high // QUANTUM
    if first != last or first == 0:
        return None, 'unit-boundary'
    return first, 'bounded'
