# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounds for positive reduced-precision F2XM1 with masked U and RC1/RC2."""
from f2xm1_nearest_boundary_reference import product_interval
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS


def ceildiv(value, unit):
    return -(-value // unit)


def evaluate(raw, pc, rc):
    if pc not in (0, 2) or rc not in (1, 2):
        raise ValueError('requires reduced precision and directed rounding')
    low, high, quantum = product_interval(raw, pc)
    quantize = ceildiv if rc == 2 else lambda value, unit: value // unit
    a, b = quantize(low, quantum), quantize(high, quantum)
    shift = 64 - PRECISIONS[pc]
    if low >= NORMAL_PRODUCT:
        return None, 'normal'
    if high >= NORMAL_PRODUCT or a != b:
        return None, 'interval'
    if rc == 2 and ceildiv(high, quantum // 2) * (quantum // 2) >= NORMAL_PRODUCT:
        return None, 'early-carry'
    assert 0 < a <= 1 << (PRECISIONS[pc] - 1)
    return a << shift, 'bounded'
