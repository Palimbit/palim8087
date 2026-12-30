# SPDX-License-Identifier: GPL-3.0-or-later
"""Revised zero-Y model after the first independent holdout rejected v1."""
from fpatan_reduced_short_reference import J


def evaluate(x, y):
    xb = x >> 64
    if not (0 < xb < 0x7fff and x & J and (y & ((1 << 79)-1)) == 0):
        return None
    if xb < 64:
        word = (16381-max(15, xb)) << 64
    else:
        word = y | (max(0, 16382-xb) << 64)
    return word, 32, '3FFF' if (word >> 64) & 0x7fff else '7FFF', 0
