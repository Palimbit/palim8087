# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer model of F2XM1 as measured on an Intel D8087-2 (PCS 86 capture).

From 2^-63 up to 1/2 the chip follows the E8087 1.3 reconstruction at full
precision and ignores PC and RC: half a unit of the 64-bit word is added and
the word is chopped, and C1 is cleared. Below 2^-63 it divides X by the 64-bit
log2(e) and rounds like FYL2X, honoring PC, RC and the underflow mask.
"""
from log_physical_reference import TERMS, WORD, ONE, round_word

LOG2E = 0x5c551d94ae0bf85de          # denominator constant, Q66
LOG2E_SHORT = 0xb8aa3b295c17f0bb << 3  # the 64-bit constant of the tiny path
QUADRATIC = 0x764c0ffa8 >> 1          # 34 leading bits of the quadratic coefficient
GENERAL = 16320                       # smallest biased exponent of the general path


def admitted(x):
    """Signed zeros and positive normals up to 1/2."""
    if x & ((1 << 79) - 1) == 0:
        return True
    bias = x >> 64 & 32767
    return not x >> 79 and bool(x & ONE) and 0 < bias and x <= 0x3ffe8000000000000000


def reduce(m, e):
    """Residual and taken factors. Returns (Rn, er, taken): r = Rn*2^(er-66)."""
    taken = []
    if e < -15:
        return m << 3, e, taken
    residual = m << 3                 # scale 2^(66+k) at k=-e
    for k in range(-e, 16):
        if k > 1 and residual >= TERMS[k]:   # log2(1.5) exceeds 1/2
            residual -= TERMS[k]
            taken.append(k)
        if k < 15:
            residual <<= 1
    if not residual:
        return 0, 0, taken
    er = residual.bit_length() - 82     # value residual*2^-81
    return residual << (67 - residual.bit_length()), er, taken


def denominator(rn, er):
    """ceil67(log2e - r/2 + K*floor34(r)*r) in Q66."""
    product = QUADRATIC * (rn >> 33) * rn      # 2^66*K*short*r scaled by 2^(71-2er)
    shift = 71 - 2 * er
    linear = rn << shift >> (1 - er)          # 2^65*r on the same scale (exact)
    difference = product - linear
    return LOG2E - (-difference >> shift)     # ceil of a negative difference


def general(m, e):
    rn, er, taken = reduce(m, e)
    if rn:
        divisor = denominator(rn, er)
        shift = 65 if rn >= divisor else 66
        value, exponent = (rn << shift) // divisor, er + 65 - shift   # value*2^(exponent-65)
    else:
        value, exponent = 0, 0
    for k in reversed(taken):
        # y + floor67(1+y)/2^k, kept to 66 significant bits by chopping
        fraction = value << (exponent + 1) if exponent + 1 >= 0 else value >> -(exponent + 1)
        one_plus = 1 << 66 | fraction             # floor67(1+y), 66 fractional bits
        grid = min(exponent - 65, -66 - k)
        total = (value << (exponent - 65 - grid)) + (one_plus << (-66 - k - grid))
        size = total.bit_length()
        value, exponent = total >> (size - 66), grid + size - 1
    if not value:
        return 0
    # Add half a unit of the 64-bit word, then chop. PC and RC are ignored.
    word = (value + 2) >> 2
    if word >> 64:
        word, exponent = word >> 1, exponent + 1
    return (exponent + 16383) << 64 | word


def f2xm1(x, control):
    """Return result word, tag, exception bits and C1."""
    if x & ((1 << 79) - 1) == 0:
        return x, 1, 0, 0
    bias, m = x >> 64 & 32767, x & WORD
    if bias >= GENERAL:
        word = general(m, bias - 16383)
        return word, 0, 0x20, 0
    precision, rounding = control >> 8 & 3, control >> 10 & 3
    bits = (24, None, 53, 64)[precision]
    quotient, remainder = divmod(m << 70, LOG2E_SHORT)
    size = quotient.bit_length()                      # 67 or 68
    value = quotient >> (size - 67) | int(remainder != 0 or (size == 68 and quotient & 1))
    exponent = bias - 16383 + size - 68               # leading bit of value
    rounded, up, _ = round_word(value, 67 - bits, rounding, 0)
    final = exponent + 16383 + (rounded >> bits)
    if rounded >> bits:
        rounded >>= 1
    if final > 0:
        return final << 64 | rounded << (64 - bits), 0, 0x20, up
    if not control & 16:
        return (final + 24576) << 64 | rounded << (64 - bits), 0, 0x30, up
    # Gradual underflow. C1 reports an increment that the full-length
    # rounding had not already made.
    full = round_word(value, 67 - bits, rounding, 0)[0] << (67 - bits)
    shift = min(67 - bits + 1 - (exponent + 16383), 68)
    small, up, _ = round_word(value, shift, rounding, 0)
    up = int(up and small << shift != full)
    return small << (64 - bits), 2 if small else 1, 0x20 | (0 if rounding in (1, 2) else 16), up
