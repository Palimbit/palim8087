# SPDX-License-Identifier: GPL-3.0-or-later
"""Reduced no-rotation model extended to the historical PC53 fixed grid."""
from fpatan_reduced_no_rotation_reference import J,MASK,ceil,components,evaluate as early

def evaluate(x,y,pc):
    if pc==0:return early(x,y,pc)
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if not (pc==2 and 0<yb<xb<0x7fff and J<=a<2*J and J<=b<2*J and
            15<=d<=63 and (d>15 or b<a)):return None
    q,n=components(a,b,d);q55=q>>11
    k=ceil(n*q55,12*J+n)
    return ((16381-d)<<64)|(((q55-k)>>3)<<7),False
