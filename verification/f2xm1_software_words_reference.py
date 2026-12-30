# SPDX-License-Identifier: GPL-3.0-or-later
"""Rational hypothesis for the PC3 F2XM1 software reconstruction.

The three single-factor deltas are fitted to numerical observations of
E8087 1.3. They do not specify the physical 8087 constant ROM.
"""
from fractions import Fraction as F
from functools import lru_cache

from f2xm1_reconstruction_words_reference import constants, decode, exponent_of, quantize
from f2xm1_short_product_reference import denominator

LOG_DELTAS = frozenset((8, 10, 14))


@lru_cache(None)
def factor_table():
    return tuple((row['index'], F(row['word'] + 1 + (row['index'] in LOG_DELTAS),
                                 1 << (66 + row['index'])))
                 for row in constants() if 2 <= row['index'] <= 15)


def half_up(value):
    quantum = F(2) ** (exponent_of(value) - 63)
    significand = (value + quantum / 2) // quantum
    exponent = exponent_of(value)
    if significand == 1 << 64:
        significand >>= 1
        exponent += 1
    return (exponent + 16383) << 64 | significand


def stages(raw):
    residual = decode(raw)
    decisions = []
    for index, logarithm in factor_table():
        if residual > logarithm:
            residual -= logarithm
            decisions.append(index)
    divisor = denominator(residual)
    quotient = quantize(residual / divisor, 66, 'floor')
    current = quotient
    reconstruction = []
    for index in reversed(decisions):
        shifted_operand = quantize(1 + current, 67, 'floor')
        current = quantize(current + shifted_operand / (1 << index), 66, 'floor')
        reconstruction.append((index, current))
    return dict(residual=residual, decisions=tuple(decisions), divisor=divisor,
                quotient=quotient, reconstruction=reconstruction, unrounded=current,
                output=half_up(current) if current else 0)
