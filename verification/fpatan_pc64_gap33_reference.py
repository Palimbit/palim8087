# SPDX-License-Identifier: GPL-3.0-or-later
"""E8087 1.3 normal PC64 FPATAN at raw exponent gap 33, Ysig>=Xsig."""
from fpatan_reduced_short_reference import J,MASK

SQUARE_PREFIX=0xb504f334


def evaluate(x,y):
    xb,yb=x>>64,y>>64; a,b=x&MASK,y&MASK
    if not (0<yb<xb<0x7fff and xb-yb==33 and x&y&J and b>=a):return None
    q,tail=divmod(b<<63,a)
    active=(b<<31)>=SQUARE_PREFIX*a
    # The residual path rounds at 3/4, not 1/2. The other path is RNE.
    increment=(4*tail>=3*a) if active else (2*tail>a or (2*tail==a and q&1))
    word=q+int(increment); assert J<=word<2*J
    return ((16383-33)<<64)|word,False
