# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer model of FYL2X/FYL2XP1 as measured on an Intel D8087-2.

Derived from the PCS 86 capture. Constants are those already used for E8087;
every structural difference from E8087 below was selected by measured words:
all divisions develop 67 bits in every precision mode, products are chopped
without a sticky bit, an exact half rounds up, the coefficient is normalized to
67 bits before the last product, and the root of two itself yields exactly one half.
"""
WORD = (1 << 64) - 1
LOW67 = (1 << 67) - 1
ONE = 1 << 63
ROOT2 = 0xb504f333f9de6484
LIMIT = 0x3ffd95f619980c4336f7
SCALE = 0x8a7fac5f0511f48d
TERMS = {2: 0x5269e12f346e2bf93, 3: 0x570068e7ef5a1e7e9, 4: 0x598fdbeb244c59f34, 5: 0x5aeb4dd63bf61cc4e,
         6: 0x5b9e5a170b48a629c, 7: 0x5bf942dbbc2145fe4, 8: 0x5c2711b5eab1dd2b8, 9: 0x5c3e0ffc29d59318f,
         10: 0x5c4994dd0fd1507ec, 11: 0x5c4f58bde55f0c2be, 12: 0x5c523b0a86ff22385, 13: 0x5c53ac47e94d8dd53,
         14: 0x5c5464ec5f4d74ca4, 15: 0x5c54c1400b92b919c}


def normal(value):
    return 0 < (value >> 64 & 32767) < 32767 and bool(value & ONE)


def admitted(x, y, one_plus):
    """Canonical operands whose answer the model defines."""
    x_zero, y_zero = x & ((1 << 79) - 1) == 0, y & ((1 << 79) - 1) == 0
    if not (y_zero or normal(y)):
        return False
    if one_plus:
        return x_zero or (normal(x) and x & ((1 << 79) - 1) <= LIMIT)
    return normal(x) and not x >> 79


def jam(value, shift):
    return value >> shift | int(value & ((1 << shift) - 1) != 0)


def coefficient(x, one_plus):
    """Return sign, value, exponent, exact: |log2| = value * 2**(exponent-65)."""
    bias, word = x >> 64 & 32767, x & WORD
    integer = 0
    if one_plus:
        below, magnitude, exponent = x >> 79, word << 3, bias - 16383
        sign = below
    else:
        below = int(word >= ROOT2)
        integer = bias - 16383 + below
        sign = int(bias < 16383)
        if word == ROOT2 or word == ONE:
            # These skip the fraction: log2(X) is taken as k+1/2 or as k.
            half = word == ROOT2
            count = abs(2 * (bias - 16383) + half)
            if count == 0:
                return 0, 0, 0, True
            size = count.bit_length()
            return sign, count << (67 - size), size - 3, True
        offset = (1 << 64) - word if below else word - ONE
        exponent = offset.bit_length() - (65 if below else 64)
        magnitude = offset << (67 - offset.bit_length())
    distance = min(-exponent, 70)
    factored = -15 <= exponent <= -2
    if factored:
        exponent = -16
    if not below:
        quotient = (magnitude << 66) // (1 << 66 | jam(magnitude, distance))
        if quotient >> 66:
            magnitude = quotient
        else:
            magnitude, distance = quotient << 1, distance + 1
            exponent -= not factored
    first, taken = 0, set()
    if factored:
        index = 2 if distance == 2 else distance - 1
        residue = magnitude << (distance == 2)
        while True:
            reduced = residue + (residue >> index)
            if reduced >> 67:
                residue_next = reduced & LOW67
                if first or residue >> 67 or index == 15:
                    residue_next &= ~1
                first = first or index
                taken.add(index)
            else:
                residue_next = residue & LOW67
            if index == 15:
                break
            residue, index = residue_next << 1, index + 1
        magnitude, distance = residue_next, 16
    numerator = magnitude - (magnitude * magnitude >> 67 + distance)
    correction = numerator >> distance
    divisor = (3 << 65) - (magnitude >> distance) - (correction + 1 >> 1)
    value = ((numerator << 66) // divisor * SCALE >> 64) << 1
    if first:
        for index in range(15, first - 1, -1):
            value += TERMS[index] if index in taken else 0
            if index != first:
                value, exponent = value >> 1, exponent + 1
    if integer:
        size = abs(integer).bit_length()
        whole, scale = abs(integer) << (67 - size), size - 2
        part = jam(value, min(scale - exponent, 68))
        value = whole - part if (integer < 0) ^ below else whole + part
        exponent = scale
    # The register holds 67 bits with the leading one at the top.
    if value >> 67:
        value, exponent = value >> 1, exponent + 1
    while not value >> 66:
        value, exponent = value << 1, exponent - 1
    return sign, value, exponent, False


def round_word(value, drop, rounding, sign):
    if drop <= 0:
        return value << -drop, 0, 0
    tail = value & ((1 << drop) - 1)
    up = {0: tail >> (drop - 1), 1: sign and tail != 0, 2: not sign and tail != 0, 3: 0}[rounding]
    return (value >> drop) + int(up), int(up), int(tail != 0)


def logarithm(x, y, control, one_plus):
    """Return result word, tag, exception bits and C1 (None when not defined here)."""
    sign, value, exponent, exact = coefficient(x, one_plus) if x & ((1 << 79) - 1) else (x >> 79, 0, 0, True)
    sign ^= y >> 79
    if value == 0 or y & WORD == 0:
        # A zero log leaves the sign of Y alone, not a product sign.
        return sign << 79, 1, None, None
    precision, rounding = control >> 8 & 3, control >> 10 & 3
    bits = (24, None, 53, 64)[precision]
    product = (y & WORD) * value
    product >>= 64
    exponent += (y >> 64 & 32767) + product.bit_length() - 65
    rounded, up, tail = round_word(product, product.bit_length() - bits, rounding, sign)
    # Only k and k+1/2 can give an exact answer, as seen at the root of two.
    # Bits chopped from the product do not raise P there: only the rounding tail does.
    inexact = 0 if exact and not tail else 0x20
    final, full = exponent + (rounded >> bits), rounded
    if rounded >> bits:
        rounded >>= 1
    directed = rounding in (1, 2)
    if final >= 32767:
        if control & 8:
            away = not directed or (rounding == 1) == bool(sign)
            packed = 0x7fff << 64 | ONE if away else 0x7ffe << 64 | WORD
            return sign << 79 | packed, 2 if away else 0, inexact | (0 if directed else 8), up
        return sign << 79 | (final - 24576) << 64 | rounded << (64 - bits), 0, inexact | 8, up
    if final <= 0:
        if control & 16:
            # C1 compares with the word already rounded to full length.
            shift = 1 - exponent
            rounded, up, _ = round_word(product, product.bit_length() - bits + shift, rounding, sign)
            up = int(up and rounded << shift != full)
            rounded <<= 64 - bits
            return sign << 79 | rounded, 2 if rounded else 1, inexact | (0 if directed else 16), up
        return sign << 79 | (final + 24576) << 64 | rounded << (64 - bits), 0, inexact | 16, up
    return sign << 79 | final << 64 | rounded << (64 - bits), 0, inexact, up
