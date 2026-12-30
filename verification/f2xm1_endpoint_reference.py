# SPDX-License-Identifier: GPL-3.0-or-later
"""Tight upper bound of both candidate divisors for masked F2XM1."""
from f2xm1_division_exact_reference import DIVISORS, FRACTION_MASK, potentially_exact
from f2xm1_full_narrow_reference import NARROW_LOWER, UPPER, selection as previous
from f2xm1_nearest_boundary_reference import nearest_choices, preliminary
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS

# This is ceil(2**135 / smaller divisor). The bound retains both candidates
# and the existing below-ln2 interval fitted to the software.
TIGHT_UPPER = -(-NORMAL_PRODUCT // DIVISORS[0])
assert TIGHT_UPPER == UPPER - 1
assert (NORMAL_PRODUCT - 1) // TIGHT_UPPER == (NORMAL_PRODUCT - 1) // UPPER


def selection(raw, rc, pc):
    """Refine the cases the previous upper bound left uncertain."""
    word, direction = previous(raw, rc, pc)
    if direction is not None or potentially_exact(raw):
        return word, direction
    shift = 64 - PRECISIONS[pc]
    quantum = 1 << (72 + shift)
    fraction = raw & FRACTION_MASK
    low, high = fraction * NARROW_LOWER, fraction * TIGHT_UPPER
    if high >= NORMAL_PRODUCT:
        return None, None
    floor = low // quantum
    if rc == 0:
        first, last = min(nearest_choices(low, quantum)), max(nearest_choices(high, quantum))
        preliminary_high = preliminary(high, quantum)
        if first * quantum == NORMAL_PRODUCT and preliminary_high >= NORMAL_PRODUCT:
            return None, None
        direction = first - floor if preliminary_high // quantum == floor else None
    elif rc == 2:
        if high > NORMAL_PRODUCT - quantum // 2:
            return None, None
        first, last = ((value + quantum - 1) // quantum for value in (low, high))
        direction = 1 if high <= floor * quantum + quantum // 2 else None
    else:
        first, last = floor, high // quantum
        direction = 0
    return (first << shift, direction) if first and first == last else (None, None)
