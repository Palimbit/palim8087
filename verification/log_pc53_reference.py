# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer model of the small PC53 logarithm product observed in E8087 1.3."""
from fractions import Fraction

from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from tangent_seed_reference import encode

SCALE_SIGNIFICAND = 0x8A7FAC5F0511F48D
MIN_EXPONENT = -78
MAX_EXPONENT = -32


def quotient_fields(offset):
    exponent = exponent_of(abs(offset))
    magnitude = int(abs(offset) * Fraction(2) ** (63 - exponent))
    positive = offset > 0
    reduced_exponent = exponent
    denominator = 0
    if positive:
        alignment = -exponent - 3
        lost = magnitude & ((1 << alignment) - 1)
        denominator = (1 << 66) + ((magnitude >> alignment) | bool(lost))
        reciprocal = (magnitude << 61) // denominator
        reduced_exponent -= reciprocal < (1 << 58)
        magnitude = reciprocal << (5 + exponent - reduced_exponent)

    # Truncate the aligned correction before subtracting it from 2*m.
    square = magnitude * magnitude >> (61 - reduced_exponent)
    numerator = (magnitude << 3) - square
    base_denominator = (3 << 65) - (magnitude >> (-reduced_exponent - 3))
    # Retain one extra fractional position during the second alignment.
    tail = numerator >> -reduced_exponent
    divisor = base_denominator - ((tail + 1) >> 1)
    quotient = (numerator << 58) // divisor
    coefficient = (quotient * SCALE_SIGNIFICAND) >> 55
    return reduced_exponent, denominator, square, numerator, base_denominator, tail, divisor, quotient, coefficient


def logarithm_offset(raw_x, one_plus):
    value = decode_extended(raw_x)
    return value if one_plus else value - 1


def admitted(raw_x, raw_y, one_plus, control):
    x_bias = (raw_x >> 64) & 0x7fff
    y_bias = (raw_y >> 64) & 0x7fff
    if control & 0x320 != 0x220 or not 0 < x_bias < 0x7fff or not 0 < y_bias < 0x7fff:
        return False
    if not (raw_x & raw_y) & (1 << 63):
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
    offset = logarithm_offset(raw_x, one_plus)
    adjusted, *_, coefficient = quotient_fields(offset)
    value = Fraction(coefficient) * Fraction(2) ** (adjusted - 65) * abs(decode_extended(raw_y))
    negative = (raw_y >> 79) ^ (offset < 0)
    rc = (control >> 10) & 3
    effective = rc ^ 3 if negative and rc in (1, 2) else rc
    return negative << 79 | encode(value, 2, effective)
