# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact destination-format conversion oracle; original policy limits documented."""
import random
from load_reference import decode_extended, power_two
from arithmetic_reference import number
from bcd_store_reference import convert_bcd_store, cases as bcd_cases


INDEFINITE = [0x8000, 0x80000000, 0x8000000000000000, 0xffc00000,
              0xfff8000000000000, 0xffffc000000000000000]


def round_integer(value, sign, rc):
    whole, remainder = divmod(value.numerator, value.denominator)
    increase = ((2*remainder > value.denominator or
                 (2*remainder == value.denominator and whole & 1)) if rc == 0 else
                (bool(remainder) and (sign if rc == 1 else not sign)) if rc in [1, 2] else False)
    return whole+int(increase), bool(remainder), int(increase)


def convert_store(fmt, raw, tag, rc, overflow_mask=True, underflow_mask=True, invalid_mask=True):
    # payload, flags, unsupported, magnitude increased; no microtiming oracle
    if fmt == 6:
        return convert_bcd_store(raw, tag, invalid_mask)
    if fmt > 6:
        return 0, 0, 1, 0
    if tag == 3:
        return INDEFINITE[fmt], 1, 0, 0
    if fmt == 5:
        return raw, 0, 0, 0
    sign, exp, sig = raw >> 79, (raw >> 64) & 32767, raw & ((1 << 64)-1)
    if fmt >= 3 and tag == 2:
        fraction_bits, exponent_bits = (23, 8) if fmt == 3 else (52, 11)
        payload = ((sign << (fraction_bits+exponent_bits)) |
                   ((exp >> (15-exponent_bits)) << fraction_bits) |
                   ((sig & ((1 << 63)-1)) >> (63-fraction_bits)))
        return payload, 0, 0, 0
    if tag == 1:
        return (sign << (31 if fmt == 3 else 63)) if fmt >= 3 else 0, 0, 0, 0
    if fmt < 3:
        width = [16, 32, 64][fmt]
        if tag == 2 or not sig >> 63 or not exp or exp >= 16447:
            return INDEFINITE[fmt], 1, 0, 0
        value = abs(decode_extended(raw))
        result, inexact, increase = round_integer(value, sign, rc)
        if result > (1 << (width-1)) or (not sign and result == 1 << (width-1)):
            return INDEFINITE[fmt], 1, 0, 0
        return ((-result if sign else result) & ((1 << width)-1)), 32 if inexact else 0, 0, increase
    if exp in [0, 32767]:
        return 0, 0, 1, 0
    fraction_bits, exponent_bits, bias = (23, 8, 127) if fmt == 3 else (52, 11, 1023)
    exponent = exp-16383
    if not sig >> 63 and exponent >= 1-bias:
        return INDEFINITE[fmt], 1, 0, 0
    underflow = exponent < 1-bias
    value = abs(decode_extended(raw))
    unit = power_two(max(exponent, 1-bias)-fraction_bits)
    result, inexact, increase = round_integer(value/unit, sign, rc)
    if result == 1 << (fraction_bits+1):
        result >>= 1
        exponent += 1
    if exponent > bias:
        infinity = rc in [0, 3] or (rc == 1 and sign) or (rc == 2 and not sign)
        payload = (((1 << exponent_bits)-1) << fraction_bits) if infinity else (
            (((1 << exponent_bits)-2) << fraction_bits) | ((1 << fraction_bits)-1))
        flags = (32 if rc in [1, 2] else 40) if overflow_mask else 8
        return (sign << (fraction_bits+exponent_bits)) | payload, flags, 0, int(infinity)
    target_exp = (1 if result >= 1 << fraction_bits else 0) if underflow else exponent+bias
    payload = ((sign << (fraction_bits+exponent_bits)) | (target_exp << fraction_bits) |
               (result & ((1 << fraction_bits)-1)))
    return payload, (16 if underflow else 0) | (32 if inexact and (not underflow or underflow_mask) else 0), 0, increase


def vectors():
    rng = random.Random(0x8087f57)
    one = 1 << 63
    exponents = [-16382, -1076, -1075, -1074, -1024, -1023, -1022, -1021,
                 -151, -150, -149, -128, -127, -126, -125,
                 -65, -64, -63, -2, -1, 0, 1, 14, 15, 16, 30, 31, 32, 62, 63, 64,
                 126, 127, 128, 1022, 1023, 1024, 16383]
    significands = [one, one+1, one+(1 << 39), one+(1 << 40),
                    one+(1 << 10), one+(1 << 11), (1 << 64)-1]
    for fmt in range(6):
        for exp in exponents:
            for sig in significands:
                for sign in range(2):
                    for rc in range(4):
                        yield fmt, number(sign, exp, sig), 0, rc
        for raw, tag in [(0, 1), (1 << 79, 1), (0, 3),
                         (0x7fff8000000000000000, 2), (0xffffc000000000000000, 2),
                         (0x7fffa5c1973172345678, 2), (1, 2), (one-1, 2),
                         (number(0, 0, one-1), 0), (number(1, -1100, one-1), 0),
                         (number(0, -1100, 0), 0), (0, 0), (one, 0),
                         (0x7fff8000000000000000, 0)]:
            for rc in range(4):
                yield fmt, raw, tag, rc
    for _ in range(4096):
        yield rng.randrange(6), number(rng.randrange(2), rng.randrange(-16382, 16384),
                                      one | rng.getrandbits(63)), 0, rng.randrange(4)
    for fmt in [6, 7]:
        yield fmt, 0, 1, 0
    for raw, tag in bcd_cases():
        for rc in range(4):
            yield 6, raw, tag, rc


def packed_vectors():
    for fmt, raw, tag, rc in vectors():
        # Masked and unmasked O have distinct directed-rounding flag policies.
        for masks in (range(4) if fmt in [3, 4] else [3]):
            overflow_mask, underflow_mask = masks & 1, masks >> 1
            for invalid_mask in ([0, 1] if fmt == 6 else [1]):
                payload, flags, unsupported, increase = convert_store(fmt, raw, tag, rc, overflow_mask, underflow_mask, invalid_mask)
                packed = 0
                for value, width in [(fmt, 3), (raw, 80), (tag, 2), (rc, 2), (overflow_mask, 1), (underflow_mask, 1),
                                     (invalid_mask, 1), (payload, 80), (flags, 6), (unsupported, 1), (increase, 1)]:
                    assert 0 <= value < (1 << width)
                    packed = (packed << width) | value
                yield packed
