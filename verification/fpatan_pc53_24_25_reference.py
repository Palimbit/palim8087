# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded software-reference model for the two smallest fixed-scale gaps."""
from fractions import Fraction
from math import ceil

from fpatan_pc53_residue_reference import J, SCALE, cube_floor

PREFIX_SCALE=1<<10
ROOT_PREFIXES=tuple(cube_floor(Fraction(3*k*PREFIX_SCALE**3,2)) for k in range(1,6))


def thresholds(gap):
    return ROOT_PREFIXES if gap==24 else (ROOT_PREFIXES[3],)


def expected(a,b,gap):
    ratio=Fraction(b,a)
    band=int(ratio*PREFIX_SCALE)
    uncertain=any(abs(band-root)<=1 for root in thresholds(gap))
    coefficient=ceil(ratio**3 * Fraction(2)**(49-2*gap) / 3)
    octants=8*b*SCALE//a
    word=((16381-gap)<<64)|(((octants-coefficient)//8)<<7)
    return word, uncertain, coefficient


def qualified(x,y):
    sx,sy=((w>>64)&0x7fff for w in (x,y))
    if not (0<sy<sx<0x7fff and sx-sy in (24,25)) or (x|y)>>79 or not x&y&J:
        return None
    word, uncertain, _ = expected(x&(2*J-1),y&(2*J-1),sx-sy)
    return None if uncertain else word
