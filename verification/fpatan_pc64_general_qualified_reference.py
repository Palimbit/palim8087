# SPDX-License-Identifier: GPL-3.0-or-later
"""PC64 residue hypothesis with raw-even square and product for B<A."""
from fpatan_reduced_short_reference import J,MASK


def components(a,b,d):
    shift=int(b<a);e=d+shift
    assert 16<=e<=32 and J<=a<2*J and J<=b<2*J
    q8=(b<<(66+shift))//a;q,t=divmod(q8,8)
    coarse=q&~((1<<(30+shift))-1)
    m=q8&~1 if shift else q8
    n=(m*coarse*(1<<(65-2*e)))//(8*J*J)
    den=12*J+n
    te=t&~1 if shift else t
    off=2*int(bool(t&2)) if shift else t&1
    # Corrected value in eighths of a PC64 normalized cell. The
    # denominator term is critical at the last few cells of rational cuts.
    numerator=((8*q+te)*3-off)*den-3*n*m
    return q,t,shift,n,numerator,3*den


def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if not (0<yb<xb<0x7fff and x&y&J and 15<=d<=32 and 16<=d+int(b<a)<=32):return None
    q,t,shift,n,num,den=components(a,b,d)
    e=16383-d-shift
    if num<8*J*den:
        e-=1;num*=2
    result=(num+4*den)//(8*den)
    if e==16383-d-shift and shift:result=min(q,result)
    if result>=2*J:result>>=1;e+=1
    assert J<=result<2*J
    return (e<<64)|result,False
