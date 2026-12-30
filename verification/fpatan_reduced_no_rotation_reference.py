# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate reduced-PC FPATAN without rotations, raw d15(B<A)..23."""
from fpatan_reduced_vectoring_reference import J,MASK,ceil

def components(a,b,d,low=11,high=36):
    q=(b<<66)//a
    n=((q>>low)*(q>>high))>>(103-low-high+2*(d-15))
    return q,n

def evaluate(x,y,pc,low=11,high=36,clear=True,den_mode='observed'):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if not (0<yb<xb<0x7fff and J<=a<2*J and J<=b<2*J and
            15<=d<=24 and (d>15 or b<a) and pc in (0,2)):return None
    q,n=components(a,b,d,low,high)
    if pc==0:
        cell=q>>40;w=cell-1
        if clear and cell>0x5555555:w&=~1
        sh=int(w<1<<26)+int(w<1<<25)
        return ((16383-d-sh)<<64)|(w<<(37+sh)),False
    q55=q>>11
    den=12*J+(n if den_mode=='observed' else 0 if den_mode=='zero' else n<<6)
    k=ceil(n*q55,den)
    return ((16381-d)<<64)|(((q55-k)>>3)<<7),False
