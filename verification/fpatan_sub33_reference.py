# SPDX-License-Identifier: GPL-3.0-or-later
"""Empirical E8087 1.3 FPATAN below raw gap 33 (positive normals)."""
from fpatan_reduced_short_reference import J,MASK

SQUARE_CELL32=0x2d413cc
MIDDLE_CUT=0x5555555
SQUARE_PREFIX=0xb504f334


def evaluate(x,y,pc):
    xb,yb=x>>64,y>>64; a,b=x&MASK,y&MASK; d=xb-yb
    if not (0<yb<xb<0x7fff and x&y&J):return None
    if pc==0 and 24<=d<=32:
        q=(b<<26)//a
        w=q-int(d<32 or q>SQUARE_CELL32)
        if q>MIDDLE_CUT:w&=~1
        # The cell decrement can cross either normalization boundary.
        shift=int(w<1<<26)+int(w<1<<25)
        return ((16383-d-shift)<<64)|(w<<(37+shift)),False
    if pc==3 and d==32 and b<a:
        q,t=divmod(b<<64,a)
        active=(b<<32)>=SQUARE_PREFIX*a
        increment=4*t>=3*a if active else 2*t>a or (2*t==a and q&1)
        return ((16383-33)<<64)|(q+int(increment)),False
    return None
