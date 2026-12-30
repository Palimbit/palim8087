# SPDX-License-Identifier: GPL-3.0-or-later
"""Exploratory PC64 raw gap14 continuation; not selected by RTL."""
from fractions import Fraction
from binary_transcendental_reference import atan_bounds
from fpatan_pc64_first_rotation_reference import J,MASK,ANGLE,residue

# Independent atan interval at exponent -15, with OR tail.
lo,hi=atan_bounds(Fraction(1,1<<14))
C14=(int(lo*(1<<81))&~1)|1
assert (int(hi*(1<<81))&~1)|1==C14


def round_up(value,shift):
    return (value+(1<<(shift-1)))>>shift


def x_round(a,b,shift):
    z=(a<<shift)+b
    carry=int(z>=2*J<<shift)
    return round_up(z,shift+carry)<<carry


def vector(a,b):
    assert J<=a<2*J and J<=b<2*J
    if b<a:
        # i=15 only. Y'=(2B-A) scaled to raw gap15.
        x,y=x_round(a,b,29),2*b-a
        return (y<<66)//x,(15,)
    x,y=x_round(a,b,28),b-a
    if 2*y>=x:
        # i=14 then i=15, preserving both prior coordinates.
        x,y=x_round(x,y,29),2*y-x
        return (y<<66)//x,(14,15)
    return (y<<67)//x,(14,)


def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK
    if not (0<yb<xb<0x7fff and xb-yb==14 and a>=J and b>=J):return None
    q,rotations=vector(a,b)
    assert 0<=q<1<<66
    # One fixed-grid residue and the two independently bounded constants.
    # No claim that the two-rotation reconstruction preserves all hardware bits.
    total=residue(q)[2]+sum((C14<<1) if i==14 else ANGLE for i in rotations)
    carry=total.bit_length()-67
    value=(total+(4<<carry))>>(3+carry)
    if value==2*J:value=J;carry+=1
    assert J<=value<2*J
    return ((16383-16+carry)<<64)|value,False
