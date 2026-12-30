# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent interval criterion for reduced F2XM1 with U masked and RC0."""
from f2xm1_reference import PRECISIONS, relative_bounds
from f2xm1_masked_underflow_reference import INTEGER_BIT
from f2xm1_reduced_underflow_reference import admission as chop_admission
from f2xm1_tiny_interval_reference import LOWER, UPPER

SCALE = 72
MATH_SPAN = 1 << 64
NORMAL_PRODUCT = 1 << 135


def nearest_units(product, quantum):
    units, remainder = divmod(product, quantum)
    half = quantum // 2
    return units + (remainder > half or remainder == half and units % 2 == 1)


def limits(raw, pc):
    """For canonical minimum-exponent inputs, enclose both rounding orders."""
    if raw >> 64 != 1 or not raw & INTEGER_BIT or pc not in (0, 2):
        raise ValueError('requires positive minimum-exponent normal and PC24/PC53')
    fraction = raw & (MATH_SPAN - 1)
    shift = 64 - PRECISIONS[pc]
    quantum = 1 << (SCALE + shift)
    early_quantum = quantum // 8
    lower = fraction * LOWER
    upper = fraction * UPPER
    earliest = nearest_units(lower // early_quantum * early_quantum, quantum) << shift
    latest = nearest_units(upper + MATH_SPAN, quantum) << shift
    return earliest, latest


def mathematical_bounds(raw, pc):
    """Round the independent exact-math interval once on the denormal grid."""
    lower, upper, bits, _ = relative_bounds(raw)
    shift = 64 - PRECISIONS[pc]
    quantum = 1 << (bits + shift)
    fraction = raw & (MATH_SPAN - 1)
    return (nearest_units(fraction * lower, quantum) << shift,
            nearest_units(fraction * upper, quantum) << shift)


def admission(raw, pc, rc):
    if pc not in (0, 2) or rc != 0:
        return chop_admission(raw, pc, rc)
    lower, upper = limits(raw, pc)
    return lower if 0 < lower == upper < INTEGER_BIT else None
