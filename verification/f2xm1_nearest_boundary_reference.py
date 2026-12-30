# SPDX-License-Identifier: GPL-3.0-or-later
"""Bound a possible preliminary rounding in reduced F2XM1 with U masked."""
from f2xm1_reference import PRECISIONS
from f2xm1_masked_underflow_reference import INTEGER_BIT
from f2xm1_nearest_underflow_reference import MATH_SPAN, NORMAL_PRODUCT, nearest_units
from f2xm1_reduced_underflow_reference import admission as chop_admission
from f2xm1_tiny_interval_reference import LOWER, UPPER


def product_interval(raw, pc):
    if raw >> 64 != 1 or not raw & INTEGER_BIT or pc not in (0, 2):
        raise ValueError('requires positive minimum-exponent normal and PC24/PC53')
    fraction = raw & (MATH_SPAN - 1)
    quantum = 1 << (136 - PRECISIONS[pc])
    return fraction * LOWER, fraction * UPPER + MATH_SPAN, quantum


def preliminary(product, quantum):
    half = quantum // 2
    return nearest_units(product, half) * half


def nearest_choices(product, quantum):
    """Return direct and twice-rounded units at one endpoint."""
    return nearest_units(product, quantum), nearest_units(preliminary(product, quantum), quantum)


def admission(raw, pc, rc):
    if pc not in (0, 2) or rc != 0:
        return chop_admission(raw, pc, rc)
    lower, upper, quantum = product_interval(raw, pc)
    first = min(nearest_choices(lower, quantum))
    last = max(nearest_choices(upper, quantum))
    if first != last or first == 0:
        return None
    result = first << (64 - PRECISIONS[pc])
    if result == INTEGER_BIT and preliminary(upper, quantum) >= NORMAL_PRODUCT:
        return None
    return result if result <= INTEGER_BIT else None


def rounding_direction(raw, pc, rc, result):
    if result is None or pc not in (0, 2) or rc != 0:
        return None
    lower, upper, quantum = product_interval(raw, pc)
    floor = lower // quantum
    if preliminary(upper, quantum) // quantum != floor or upper // quantum != floor:
        return None
    direction = (result >> (64 - PRECISIONS[pc])) - floor
    assert direction in (0, 1)
    return direction
