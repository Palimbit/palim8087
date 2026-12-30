# SPDX-License-Identifier: GPL-3.0-or-later
"""Exploratory fixed-grid vectoring for PC64 FPATAN. Not selected by RTL."""
from fractions import Fraction
from binary_transcendental_reference import atan_bounds
from fpatan_pc64_first_rotation_reference import J,MASK,residue,ANGLE


def constants():
    result={}
    for i in range(1,16):
        lo,hi=atan_bounds(Fraction(1,1<<i));scale=1<<(67+i)
        word=(int(lo*scale)&~1)|1
        assert word==((int(hi*scale)&~1)|1)
        result[i]=word
    assert result[15]==ANGLE
    return result


C=constants()


def round64(n,shift=0):
    # n is an exact nonnegative value scaled by 2^shift. At this grid
    # only coordinates exceeding 64 bits require normalization.
    carry=max(0,n.bit_length()-shift-64)
    scale=1<<(shift+carry)
    return ((n+scale//2)//scale)<<carry


def vector(a,b,d):
    assert J<=a<2*J and J<=b<2*J and 0<=d<=15 and (d>0 or b<a)
    start=d+int(b<a);assert 1<=start<=15
    x,y=a,b<<(start-d);path=[]
    for i in range(start,16):
        if i!=start:y<<=1
        if y>=x:
            old_x,old_y=x,y
            x=round64((old_x<<(2*i))+old_y,2*i)
            y=round64(old_y-old_x)
            path.append(i)
        assert 0<=y<x and x.bit_length()<=65,(d,i,x,y)
    q=(y<<66)//x
    assert 0<=q<1<<66
    return q,tuple(path)


def pack(q,path):
    total=residue(q)[2]+sum(C[i]<<(15-i) for i in path)
    carry=total.bit_length()-67
    value=(total+(4<<carry))>>(3+carry)
    if value==2*J:value=J;carry+=1
    assert J<=value<2*J
    return (16383-16+carry)<<64|value


def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if not (0<yb<=xb<0x7fff and 0<=d<=14 and J<=a<2*J and J<=b<2*J and (d>0 or b<a)):return None
    q,path=vector(a,b,d);return pack(q,path),False
