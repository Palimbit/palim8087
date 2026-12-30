# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixed-point factor hypothesis for E8087 1.3, normal offsets -15 through -2."""
from fractions import Fraction
from functools import lru_cache

from f2xm1_reconstruction_reference import exponent_of
from f2xm1_software_words_reference import factor_table
from log_pc53_reference import SCALE_SIGNIFICAND, logarithm_offset
from log_precision_reference import DIVISION_BITS
from log_tiny_boundary_reference import rounded_cell
from log_tiny_normal_reference import DIVISION, MASK


@lru_cache(None)
def terms():
    return {k: int(v * (1 << (66 + k))) for k, v in factor_table()}


def reduce_offset(offset, pc, *, extra=True):
    """Use a common binary point at 81 for the rational test model."""
    exponent = exponent_of(abs(offset))
    assert -15 <= exponent <= -2 and pc in DIVISION_BITS
    r = int(abs(offset) * (1 << 81))
    assert Fraction(r, 1 << 81) == abs(offset)
    bits, _ = DIVISION_BITS[pc]
    if offset > 0:
        den = (1 << 66) + ((r >> 15) | int(bool(r & 32767)))
        shift = 81 + exponent - bits
        r = ((r << 66) // (den << shift)) << shift
    selected = []
    for k in range(2, 16):
        step = 1 << (81 - k)
        trial = r + (r >> k) - step
        if trial >= 0:
            # A first accepted factor can straddle the original exponent.
            lost = max(0, 15 - k - int(extra and not selected and r < step))
            r = (trial >> lost) << lost
            selected.append(k)
    return r, selected


def coefficient(offset, pc, *, extra=True, drop=False):
    r, selected = reduce_offset(offset, pc, extra=extra)
    # The seed has a fixed exponent -16, even for near cancellation.
    _, bits = DIVISION_BITS[pc]
    m = r << 1
    n = m - ((m * m) >> 83)
    divisor = (3 << 65) - (m >> 16) - (((n >> 16) + 1) >> 1)
    q = (n << (bits - 1)) // divisor
    value = (q * SCALE_SIGNIFICAND) >> (bits - 4)
    point = 81
    for k in reversed(selected):
        value = (value >> (point - 66 - k)) + terms()[k]
        point = 66 + k
    if drop and value >= 1 << 67:
        value &= ~1
    return Fraction(value, 1 << point)


def predict(x, y, cw, one_plus, **options):
    offset = logarithm_offset(x, one_plus)
    pc, rc = cw >> 8 & 3, cw >> 10 & 3
    mag = coefficient(offset, pc, **options)
    sign = (y >> 79) ^ (offset < 0)
    mode = 3 - rc if sign and rc in (1, 2) else rc
    precision = DIVISION[pc][2]
    product = mag.numerator * (y & MASK)
    shift = product.bit_length() - precision
    base = (y >> 64 & 32767) + product.bit_length() - mag.denominator.bit_length() - 63
    cell, c1 = rounded_cell(product << 64, shift + 64, mode)
    carry = int(cell == 1 << precision)
    tag, flags = '3FFF', 32
    if base + carry <= 0 and cw & 16:
        before = cell >> (1 - base)
        cell, _ = rounded_cell(product << 64, shift + 65 - base, mode)
        c1 = int(cell > before)
        flags |= 16 if mode in (0, 3) else 0
        tag = 'BFFF' if cell else '7FFF'
        base = 0
    else:
        cell >>= carry
        base += carry
        if base <= 0:
            flags |= 16
            base += 0x6000
    return sign << 79 | base << 64 | cell << (64 - precision), flags, tag, c1
