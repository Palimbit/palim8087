# SPDX-License-Identifier: GPL-3.0-or-later
"""F2XM1 nearest bounds including both neighboring 64-bit reciprocal divisors."""
from f2xm1_nearest_boundary_reference import admission as prior_admission
from f2xm1_nearest_boundary_reference import nearest_choices, preliminary
from f2xm1_nearest_underflow_reference import MATH_SPAN, NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS, ln2_words
from f2xm1_tiny_interval_reference import UPPER


# Q72 coefficients. They share their multiplier with the older path.
LOWER = UPPER & ~255
HIGHER = LOWER + 512
_LOG_LO, _LOG_HI = ln2_words()
_DIVISOR_SCALE = 1 << (192 + 63)
_DIVISOR = _DIVISOR_SCALE // _LOG_HI
assert _DIVISOR == _DIVISOR_SCALE // _LOG_LO
assert LOWER * (_DIVISOR + 1) <= NORMAL_PRODUCT <= HIGHER * _DIVISOR
assert LOWER <= UPPER - 1 < UPPER + 1 <= HIGHER


def product_bounds(raw, pc):
    if raw >> 64 != 1 or not raw & (1 << 63) or pc not in (0, 2):
        raise ValueError('requires positive minimum-exponent normal and PC24/PC53')
    fraction = raw & (MATH_SPAN - 1)
    quantum = 1 << (136 - PRECISIONS[pc])
    return fraction * LOWER, fraction * HIGHER, quantum


def uncertain_range(raw, pc, rc, cw):
    if pc not in (0, 2) or rc != 0 or not cw & 16:
        return False
    low, high, _ = product_bounds(raw, pc)
    return low < NORMAL_PRODUCT <= high


def admission(raw, pc, rc):
    if pc not in (0, 2) or rc != 0:
        return prior_admission(raw, pc, rc)
    low, high, quantum = product_bounds(raw, pc)
    if high >= NORMAL_PRODUCT:
        return None
    word = min(nearest_choices(low, quantum))
    if word == 0 or word != max(nearest_choices(high, quantum)):
        return None
    result = word << (64 - PRECISIONS[pc])
    if result == 1 << 63 and preliminary(high, quantum) >= NORMAL_PRODUCT:
        return None
    return result


def rounding_direction(raw, pc, rc, result):
    if result is None or pc not in (0, 2) or rc != 0:
        return None
    low, high, quantum = product_bounds(raw, pc)
    floor = low // quantum
    if preliminary(high, quantum) // quantum != floor or high // quantum != floor:
        return None
    direction = (result >> (64 - PRECISIONS[pc])) - floor
    assert direction in (0, 1)
    return direction
