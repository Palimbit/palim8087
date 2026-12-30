# SPDX-License-Identifier: GPL-3.0-or-later
"""E8087 PC24 middle FPATAN for normal positive X,Y, raw gaps 33..63."""
from fpatan_reduced_short_reference import J,MASK

CUT=4*(1<<26)//3
SQUARE_CELL=0x5a82799


def evaluate(x,y):
    xb,yb=x>>64,y>>64
    if not (0<yb<xb<0x7fff and x&y&J and 33<=xb-yb<=63):return None
    a,b=x&MASK,y&MASK; shift=b<a; q=(b<<26)//a
    if xb-yb==33 and q>SQUARE_CELL:q-=1
    if q>CUT:q&=~1
    return ((16383-(xb-yb)-shift)<<64)|(q<<(37+shift)),False
