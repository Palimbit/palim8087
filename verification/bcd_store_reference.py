# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded original FBSTP oracle: rational classification, decimal division.

No host FPU, modern-x87 conversion, or copy of the RTL double-dabble algorithm.
The S-29 indefinite's undefined low 64 bits are chosen zero; fractional bias
remains deliberately outside coverage.
"""
from fractions import Fraction
import random
from load_reference import decode_extended, encode_normal


def convert_bcd_store(raw, tag, invalid_mask=True):
    sign, exponent = raw >> 79, (raw >> 64) & 32767
    significand = raw & ((1 << 64)-1)
    invalid = tag == 3 or (tag == 2 and (exponent == 32767 or (exponent == 0 and significand)))
    if tag == 1 and not (raw & ((1 << 79)-1)):
        return sign << 79, 0, 0, 0
    if tag == 0 and exponent not in (0, 32767):
        invalid |= not bool(significand & (1 << 63))
        if not invalid:
            value = abs(decode_extended(raw))
            invalid = value >= 10**18
            if not invalid and value.denominator == 1:
                digits, magnitude, position = 0, value.numerator, 0
                while magnitude:
                    magnitude, digit = divmod(magnitude, 10)
                    digits |= digit << (4*position)
                    position += 1
                return (sign << 79) | digits, 0, 0, 0
    if invalid:
        # S-76: only the high 16 bits are defined, all ones. S-80 includes
        # denormal sources under I, not D, for FBSTP.
        return (0xffff << 64) if invalid_mask else 0, 1, 0, 0
    return 0, 0, 1, 0


def cases():
    rng = random.Random(0x8087bcd)
    integers = {0, 1, 2, 5, 9, 11, 123456789012345678, 999999999999999999,
                10**18, (1 << 60)-1, 1 << 60, (1 << 63)-1}
    for exponent in range(19):
        integers.update(10**exponent+d for d in (-1, 0, 1) if 10**exponent+d >= 0)
    for exponent in range(61):
        integers.update((1 << exponent)+d for d in (-1, 0, 1) if (1 << exponent)+d >= 0)
    integers.update(rng.randrange(10**18) for _ in range(80))
    for magnitude in sorted(integers):
        for sign in range(2):
            raw = (encode_normal(Fraction(magnitude)) if magnitude else 0) | (sign << 79)
            yield raw, 0 if magnitude else 1
    for value in [Fraction(1, 2), Fraction(23, 2), Fraction(25, 2),
                  Fraction(1, 1 << 16382), Fraction(10**18)-Fraction(1, 16),
                  Fraction(10**18)+Fraction(1, 16)]:
        for sign in range(2):
            yield encode_normal(-value if sign else value), 0
    for raw, tag in [(0, 3), (0x3fff8000000000000000, 3),
                     (0x7fff8000000000000000, 2), (0xffffc000000000000000, 2),
                     (0x3fff4000000000000000, 0), (0x3fff0000000000000000, 0),
                     (1, 2), (0x8000000000000000, 2), (0, 0), (1, 1),
                     (0x3fff8000000000000000, 2), (0x7fff8000000000000000, 0)]:
        yield raw, tag
