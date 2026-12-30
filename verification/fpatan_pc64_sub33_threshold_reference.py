# SPDX-License-Identifier: GPL-3.0-or-later
"""Software-only E8087 1.3 candidate for PC64 raw gaps 31/32."""
from fpatan_reduced_short_reference import J,MASK

# First observed quotient cell producing a decrement, indexed by raw
# floor(Q67) tail. These are *not* the sticky-jammed GRS of the RTL.
CUT32=(0xc000000000000001,0xca62c1d6e5b52921,
       0xddb3d742c4caa73b,0xddb3d742c4caa73b,
       0xef77508b43f49205,0xef77508b43f49205,
       0x9cc470a05212e7d0,0xaaaaaaaaaaaaaaab)
CUT31_SHIFT=(0xc000000000000001,0xc000000000000001,
             0xccccccccccccccce,0xccccccccccccccce,
             0xef77508b80000000,0xef77508b80000000,2*J,2*J)


def evaluate(x,y):
    xb,yb=x>>64,y>>64; a,b=x&MASK,y&MASK
    if not (0<yb<xb<0x7fff and x&y&J):return None
    d=xb-yb;shift=b<a
    if (d,shift) not in ((32,False),(31,True)):return None
    q,t=divmod((b<<(66+shift))//a,8)
    if d==32:
        delta=int(t>=6)-int(q>=CUT32[t])
    else:
        delta=-int(q>=CUT31_SHIFT[t])
    assert J<=q+delta<2*J
    return ((16383-d-shift)<<64)|(q+delta),False
