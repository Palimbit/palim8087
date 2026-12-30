# SPDX-License-Identifier: GPL-3.0-or-later
"""PC64 masked F2XM1 under both divisor and preliminary-rounding bounds."""
from f2xm1_division_exact_reference import potentially_exact
from f2xm1_full_directed_reference import QUANTUM, admission as directed, endpoints
from f2xm1_nearest_boundary_reference import nearest_choices, preliminary
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT


def admission(raw, rc):
    if rc in (1, 2):
        return directed(raw, rc)
    low, high = endpoints(raw)
    if potentially_exact(raw):
        return None, 'exact-divisor'
    if low < NORMAL_PRODUCT <= high:
        return None, 'range-boundary'
    if high >= NORMAL_PRODUCT:
        return None, 'normal'
    if rc == 3:
        first, last = low // QUANTUM, high // QUANTUM
    else:
        first = min(nearest_choices(low, QUANTUM))
        last = max(nearest_choices(high, QUANTUM))
    if first != last or first == 0:
        return None, 'unit-boundary'
    if rc == 0:
        # The interval spans at least half a cell for normalized input.
        # An odd nearest result has a strictly smaller common preimage.
        assert not first & 1
        if first == 1 << 63 and preliminary(high, QUANTUM) >= NORMAL_PRODUCT:
            return None, 'early-carry'
    return first, 'bounded'


def nearest_direction(raw, result):
    low, high = endpoints(raw)
    floor = low // QUANTUM
    if high // QUANTUM != floor or preliminary(high, QUANTUM) // QUANTUM != floor:
        return None
    increment = result - floor
    assert increment in (0, 1)
    return increment
