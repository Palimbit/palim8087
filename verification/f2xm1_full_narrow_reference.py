# SPDX-License-Identifier: GPL-3.0-or-later
"""Word and final increment common to the two PC64 divisor candidates."""
from f2xm1_division_exact_reference import DIVISORS, FRACTION_MASK, potentially_exact
from f2xm1_full_directed_reference import LOWER, QUANTUM, UPPER
from f2xm1_nearest_boundary_reference import nearest_choices, preliminary
from f2xm1_nearest_divisor_reference import LOWER as REDUCED_LOWER, HIGHER as REDUCED_UPPER
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS
from f2xm1_tiny_interval_reference import LOWER as SOFTWARE_LOWER, UPPER as SOFTWARE_UPPER

NARROW_LOWER = LOWER + 8
assert NARROW_LOWER * DIVISORS[1] <= NORMAL_PRODUCT <= UPPER * DIVISORS[0]
assert NARROW_LOWER <= SOFTWARE_LOWER < SOFTWARE_UPPER <= UPPER
# The two lower bounds cross the normal boundary at the same argument.
assert (NORMAL_PRODUCT-1)//NARROW_LOWER == (NORMAL_PRODUCT-1)//LOWER == (NORMAL_PRODUCT-1)//REDUCED_LOWER
assert (NORMAL_PRODUCT-1)//UPPER == (NORMAL_PRODUCT-1)//REDUCED_UPPER


def selection(raw, rc, pc=3):
    shift = 64-PRECISIONS[pc]
    quantum = QUANTUM << shift
    fraction = raw & FRACTION_MASK
    low, high = fraction*NARROW_LOWER, fraction*UPPER
    if high >= NORMAL_PRODUCT or potentially_exact(raw):
        return None, None
    floor = low//quantum
    if rc == 0:
        first, last = min(nearest_choices(low,quantum)), max(nearest_choices(high,quantum))
        high_after_first_round = preliminary(high,quantum)
        if first*quantum == NORMAL_PRODUCT and high_after_first_round >= NORMAL_PRODUCT:
            return None, None
        direction = first-floor if high_after_first_round//quantum == floor else None
    elif rc == 2:
        if high > NORMAL_PRODUCT-quantum//2:
            return None, None
        first, last = ((p+quantum-1)//quantum for p in (low,high))
        direction = 1 if high <= floor*quantum+quantum//2 else None
    else:
        first, last = floor, high//quantum
        direction = 0
    return (first<<shift,direction) if first and first == last else (None,None)
