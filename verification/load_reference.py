# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact arithmetic oracle for the initial load converter; no host FPU used."""
from fractions import Fraction
import random


def power_two(exponent):
    return Fraction(1 << exponent) if exponent >= 0 else Fraction(1, 1 << -exponent)


def encode_normal(value):
    """Encode an exactly representable nonzero rational by its mathematical value."""
    sign = int(value < 0)
    value = abs(value)
    exponent = value.numerator.bit_length() - value.denominator.bit_length()
    if value < power_two(exponent):
        exponent -= 1
    significand = value / power_two(exponent - 63)
    assert significand.denominator == 1
    assert (1 << 63) <= significand < (1 << 64)
    return (sign << 79) | ((exponent + 16383) << 64) | int(significand)


def decode_extended(bits):
    sign = -1 if bits >> 79 else 1
    exponent = (bits >> 64) & 0x7fff
    significand = bits & ((1 << 64) - 1)
    assert exponent != 0x7fff
    return sign * significand * power_two((exponent or 1) - 16383 - 63)


def convert(fmt, raw):
    """Return payload, tag, exception flags, unsupported and enabled-edge latency."""
    if fmt == 6:
        digits=[(raw>>(4*i))&15 for i in range(18)]
        invalid=[i for i,d in enumerate(digits) if d>9]
        if invalid:
            return 0,3,0,1,18-max(invalid)
        magnitude=sum(d*10**i for i,d in enumerate(digits))
        sign=raw>>79
        if not magnitude:return sign<<79,1,0,0,18
        result=encode_normal(Fraction(-magnitude if sign else magnitude))
        return result,0,0,0,83-magnitude.bit_length()
    if fmt < 3:
        width = [16, 32, 64][fmt]
        value = raw & ((1 << width) - 1)
        if value >= 1 << (width - 1):
            value -= 1 << width
        if not value:
            return 0, 1, 0, 0, 0
        result = encode_normal(Fraction(value))
        assert decode_extended(result) == value
        return result, 0, 0, 0, width + 1 - abs(value).bit_length() + (4 if value < 0 else 0)
    if fmt == 5:
        exponent, significand = (raw >> 64) & 32767, raw & ((1 << 64)-1)
        tag = 1 if not (raw & ((1 << 79)-1)) else 2 if exponent in [0, 32767] else 0
        flags = int(exponent == 32767 and significand != (1 << 63))
        return raw, tag, flags, 0, 0
    if fmt not in [3, 4]:
        return 0, 3, 0, 1, 0
    fraction_bits, exponent_bits, bias = (23, 8, 127) if fmt == 3 else (52, 11, 1023)
    sign = (raw >> (fraction_bits + exponent_bits)) & 1
    exponent = (raw >> fraction_bits) & ((1 << exponent_bits) - 1)
    fraction = raw & ((1 << fraction_bits) - 1)
    if exponent == (1 << exponent_bits) - 1:
        result = (sign << 79) | (32767 << 64) | (1 << 63) | (fraction << (63-fraction_bits))
        return result, 2, int(fraction != 0), 0, 0
    if exponent == 0 and fraction == 0:
        return sign << 79, 1, 0, 0, 0
    exact = ((1 << fraction_bits) if exponent else 0) + fraction
    exact = (-1 if sign else 1) * exact * power_two((exponent or 1) - bias - fraction_bits)
    if exponent:
        result = encode_normal(exact)
        flags = 0
    else:
        # Original 8087 masked denormal load retains reduced significance as
        # an unnormal, rather than quietly normalizing it like a modern oracle.
        result = (sign << 79) | ((16383 + 1 - bias) << 64) | (fraction << (63 - fraction_bits))
        assert result & (1 << 63) == 0
        flags = 2
    assert decode_extended(result) == exact
    return result, 0, flags, 0, 0


def vectors():
    rng = random.Random(0x8087)
    for raw in range(65536):
        yield 0, raw | (0xa5c31e72d409 << 16)
    for fmt, width in [(1, 32), (2, 64)]:
        values = {0, 1, -1, -(1 << (width-1)), (1 << (width-1))-1}
        for bit in range(width-1):
            for offset in [-1, 0, 1]:
                values.update([min((1 << (width-1))-1, (1 << bit)+offset), max(-(1 << (width-1)), -(1 << bit)+offset)])
        values.update(rng.randrange(-(1 << (width-1)), 1 << (width-1)) for _ in range(2048))
        for value in sorted(values):
            raw = value & ((1 << width) - 1)
            if width == 32:
                raw |= 0xc317a59e << 32
            yield fmt, raw
    for fmt, fraction_bits, exponent_bits in [(3, 23, 8), (4, 52, 11)]:
        for exponent in range(1 << exponent_bits):
            for sign in range(2):
                for fraction in [0, 1, (1 << (fraction_bits-1)), (1 << fraction_bits)-1, rng.randrange(1 << fraction_bits)]:
                    raw = (sign << (fraction_bits+exponent_bits)) | (exponent << fraction_bits) | fraction
                    if fmt == 3:
                        raw |= 0x8a5fc319 << 32
                    yield fmt, raw
    for exponent in [0, 1, 127, 16382, 16383, 16384, 32766, 32767]:
        for sign in range(2):
            for sig in [0, 1, (1 << 62), (1 << 63)-1, 1 << 63, (1 << 63)+1, (3 << 62), (1 << 64)-1]:
                yield 5, (sign << 79) | (exponent << 64) | sig
    decimal_values={0,1,10**18-1}
    for power in range(18):
        decimal_values.update([max(0,10**power-1),10**power,10**power+1])
    decimal_values.update(rng.randrange(10**18) for _ in range(1024))
    for value in sorted(decimal_values):
        bcd=sum(int(digit)<<(4*i) for i,digit in enumerate(reversed(str(value))))
        for sign in range(2):yield 6,(sign<<79)|(0x55<<72)|bcd
    for position in range(18):
        for digit in range(10,16):yield 6,(digit<<(4*position))|(0x7f<<72)
    for fmt in [7]:
        for raw in [0, 1, (1 << 64)-1]:
            yield fmt, raw


def packed_vectors():
    for fmt, raw in vectors():
        payload, tag, flags, unsupported, cycles = convert(fmt, raw)
        packed = 0
        for value, width in [(fmt, 3), (raw, 80), (payload, 80), (tag, 2),
                             (flags, 6), (unsupported, 1), (cycles, 7)]:
            assert 0 <= value < (1 << width)
            packed = (packed << width) | value
        yield packed
