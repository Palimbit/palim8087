# SPDX-License-Identifier: GPL-3.0-or-later
"""PC53 fixed-scale FPATAN with an independently quantized cubic correction."""
from fractions import Fraction
from math import ceil, isqrt

J = 1 << 63
FULL = (1 << 64) - 1
SCALE = 1 << 52
CUBIC_SCALE = 1 << 39
SQUARE_SCALE = 1 << 47


def cube_floor(target):
    """Floor the cube root of a positive rational."""
    low, high = 0, 1 << ((target.numerator.bit_length()+2)//3)
    while high-low > 1:
        mid = (low+high)//2
        if mid**3 <= target:
            low = mid
        else:
            high = mid
    return low


CUBIC_PREFIXES = tuple(cube_floor(Fraction(3*k*CUBIC_SCALE**3,2)) for k in range(1,6))
SQUARE_PREFIX = isqrt(2*SQUARE_SCALE**2)


def model(a,b,gap):
    ratio = Fraction(b,a)
    q = ratio*SCALE
    normalized = ratio if b >= a else 2*ratio
    cubic_prefix = int(normalized*CUBIC_SCALE)
    uncertain = (b>=a and (gap==24 and cubic_prefix in CUBIC_PREFIXES or
                            gap==25 and cubic_prefix==CUBIC_PREFIXES[3]) or
                 (gap==29 and b<a or gap==30 and b>=a) and int(normalized*SQUARE_SCALE)==SQUARE_PREFIX)
    angle_square = ratio**2 * Fraction(2)**(59-2*gap)
    correction = ceil(ratio**3 * Fraction(2)**(49-2*gap) / 3) if angle_square >= 1 else 0
    corrected_quotient = (int(8*q)-correction)//8
    return ((16381-gap)<<64)|(corrected_quotient<<7), uncertain, correction


def qualified(raw_x,raw_y):
    gap = ((raw_x >> 64)&0x7fff) - ((raw_y >> 64)&0x7fff)
    if not 24<=gap<=30 or (raw_x | raw_y)>>79:
        return None
    if (raw_x>>64)&0x7fff==0x7fff or (raw_y>>64)&0x7fff==0 or not (raw_x & raw_y & J):
        return None
    word, uncertain, _ = model(raw_x&FULL, raw_y&FULL, gap)
    return None if uncertain else word
