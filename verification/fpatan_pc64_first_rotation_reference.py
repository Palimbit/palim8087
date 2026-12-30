# SPDX-License-Identifier: GPL-3.0-or-later
"""Empirical E8087 1.3 PC64 first FPATAN vectoring rotation at raw gap 15.

The residual does not use the normal quotient grid: the square and products
stay at raw gap 15 even when the resulting significand begins with zeros.
"""
from fpatan_reduced_short_reference import J, MASK

ANGLE = (0xfffffffeaaaaaaad << 3) | 7


def coordinates(a,b,tie_even=False):
    assert J <= a <= b < 2*J
    wide = (a<<30)+b
    scale = int(wide >= (2*J)<<30)
    shift = 30+scale
    x,tail = divmod(wide,1<<shift)
    midpoint = 1<<(shift-1)
    if tail>midpoint or (tail==midpoint and (not tie_even or x&1)):
        x+=1
    if x==2*J:
        x=J
        scale+=1
    return x,scale,b-a


def raw_quotient(a,b,tie_even=False):
    x,scale,y=coordinates(a,b,tie_even)
    return (y<<66)//(x<<scale)


def residue(q,even_square=False,even_product=False,raw_product=False):
    square_q=q&~1 if even_square else q
    h=(q>>3)&~((1<<30)-1)
    n=(square_q*h)>>94
    assert not (even_product and raw_product)
    # The squared fraction uses literal Q. In the second product only,
    # the odd tail represents Q-1/3 (not Q and not Q-1).
    m3=3*(q&~1 if even_product else q)-(0 if even_product or raw_product else q&1)
    den=12*J+n
    num=n*m3+(q&1)*den
    delta=(num+3*den-1)//(3*den)
    return n,delta,2*(q-delta)


def result_from_q(q,even_square=False,even_product=False,raw_product=False):
    _,_,aligned=residue(q,even_square,even_product,raw_product)
    raw=ANGLE+aligned
    carry=int(raw>=16*J)
    step=8<<carry
    value=(raw+step//2)//step
    if value==2*J:
        value=J
        carry+=1
    assert J<=value<2*J
    return ((16383-16+carry)<<64)|value


def evaluate(x,y,tie_even=False,even_square=False,even_product=False):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK
    if not (0<yb<xb<0x7fff and xb-yb==15 and J<=a<=b<2*J):
        return None
    return result_from_q(raw_quotient(a,b,tie_even),even_square,even_product),False
