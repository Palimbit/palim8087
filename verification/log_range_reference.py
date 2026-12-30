# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded E8087 logarithms with a wider range of argument offsets."""
from fractions import Fraction

from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from log_pc53_reference import MIN_EXPONENT, logarithm_offset
from log_precision_reference import DIVISION_BITS, fields
from tangent_seed_reference import encode

SCHEMA = 'palim8087-log-extended-range-v1'
FIRST_NEW_EXPONENT = -31
MAX_EXPONENT = -16


def offset_exponent(raw_x, one_plus):
    return exponent_of(abs(logarithm_offset(raw_x, one_plus)))


def admitted(raw_x, raw_y, one_plus, control):
    pc = (control >> 8) & 3
    x_bias = (raw_x >> 64) & 0x7fff
    y_bias = (raw_y >> 64) & 0x7fff
    if pc not in DIVISION_BITS or not (control & 0x20):
        return False
    if not (0 < x_bias < 0x7fff and 0 < y_bias < 0x7fff and (raw_x & raw_y) & (1 << 63)):
        return False
    if not one_plus and raw_x >> 79:
        return False
    offset = logarithm_offset(raw_x, one_plus)
    if not offset:
        return False
    exponent = exponent_of(abs(offset))
    return MIN_EXPONENT <= exponent <= MAX_EXPONENT and 2 <= y_bias + exponent <= 32763


def result(raw_x, raw_y, one_plus, control):
    if not admitted(raw_x, raw_y, one_plus, control):
        return None
    pc = (control >> 8) & 3
    offset = logarithm_offset(raw_x, one_plus)
    reduced, _, _, coefficient = fields(offset, *DIVISION_BITS[pc])
    magnitude = coefficient * Fraction(2) ** reduced * abs(decode_extended(raw_y))
    sign = (raw_y >> 79) ^ (offset < 0)
    rc = (control >> 10) & 3
    if sign and rc in (1, 2):
        rc ^= 3
    # Retain a nonzero discarded fraction below the exact product grid.
    magnitude += Fraction(2) ** (exponent_of(magnitude) - 131)
    return (sign << 79) | encode(magnitude, pc, rc)
