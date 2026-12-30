# SPDX-License-Identifier: GPL-3.0-or-later
"""Small logarithm quotient with independently selectable division precision."""
from fractions import Fraction
from math import floor

from f2xm1_reconstruction_reference import exponent_of
from log_pc53_reference import MAX_EXPONENT, MIN_EXPONENT, SCALE_SIGNIFICAND, logarithm_offset
from load_reference import decode_extended
from tangent_seed_reference import encode


DIVISION_BITS = {0: (26, 27), 2: (58, 59), 3: (66, 67)}

def truncate(value, bits):
    scale = 1 << bits
    return Fraction(floor(value * scale), scale)


def fields(offset, reciprocal_bits, quotient_bits):
    f = exponent_of(abs(offset))
    power = Fraction(2) ** f
    magnitude = abs(offset) / power
    if offset > 0:
        units = (1 + offset) * (1 << 66)
        denominator = Fraction(floor(units) | (units.denominator != 1), 1 << 66)
        magnitude = truncate(magnitude / denominator, reciprocal_bits)
        if magnitude < 1:
            magnitude *= 2
            power /= 2
            f -= 1
    a = magnitude * power
    numerator = 2 * magnitude - truncate(magnitude * a, 65)
    base_divisor = 3 - truncate(2 * a, 65)
    divisor = truncate(base_divisor - truncate(numerator * power / 2, 66), 65)
    quotient = truncate(numerator / (2 * divisor), quotient_bits)
    coefficient = truncate(quotient * Fraction(SCALE_SIGNIFICAND, 1 << 61), 65)
    return f, numerator, quotient, coefficient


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


def result(raw_x, raw_y, one_plus, control, *, sticky=True):
    if not admitted(raw_x, raw_y, one_plus, control):
        return None
    pc = (control >> 8) & 3
    offset = logarithm_offset(raw_x, one_plus)
    exponent, _, _, coefficient = fields(offset, *DIVISION_BITS[pc])
    magnitude = coefficient * Fraction(2) ** exponent * abs(decode_extended(raw_y))
    sign = (raw_y >> 79) ^ (offset < 0)
    rc = (control >> 10) & 3
    if sign and rc in (1, 2):
        rc ^= 3
    if sticky:
        # The scale/product path carries a nonzero discarded fraction.
        # This epsilon lies below the least bit of the exact integer product.
        magnitude += Fraction(2) ** (exponent_of(magnitude) - 131)
    return (sign << 79) | encode(magnitude, pc, rc)
