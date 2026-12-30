# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate general PC64 FPATAN vectoring, inferred from E8087 1.3.

Retain the interval-generated constants and explicit observed tail deltas.
X is rounded on the *old* scale before its first normalization; a later
addition uses the new, doubled scale. All coordinates are effective integers
on the original X scale (Y anchored to the current rotation index).
"""
from fpatan_pc64_fixed_vector_reference import J,MASK,C,round64,vector as previous_vector
from fpatan_pc64_first_rotation_reference import residue

DELTA={1:1,3:-1,4:-1,5:1,7:-1,8:1}
C_OBS={i:C[i]+DELTA.get(i,0) for i in C}


def vector(a,b,d):
    assert J<=a<2*J and J<=b<2*J and 0<=d<=15 and (d>0 or b<a)
    start=d+int(b<a);assert 1<=start<=15
    x,y=a,b<<(start-d);path=[];first=None
    for i in range(start,16):
        if i!=start:y<<=1
        if y>=x:
            z=(x<<(2*i))+y
            direct=round64(z,2*i)
            if x<2*J and z>=2*J<<(2*i):
                # Round first, then normalize by dropping the newly low bit.
                new=((z+(1<<(2*i-1)))>>(2*i))&~1
                first=(i,new>>1,direct>>1)
                xnew=new
            else:xnew=direct
            y-=x;x=xnew;path.append(i)
            # With X on a doubled grid, the aligned Y and X are both even.
            # Before that, any residue exceeding 64 bits is impossible.
            assert y<2*J or not y&1
        assert 0<=y<x and x.bit_length()<=65
    q=(y<<66)//x;assert 0<=q<1<<66
    return q,tuple(path),first


def pack(q,path):
    val=residue(q)[2]+sum(C_OBS[i]<<(15-i) for i in path);shift=val.bit_length()-67
    word=(val+(4<<shift))>>(3+shift)
    if word==2*J:word=J;shift+=1
    assert J<=word<2*J
    return (16383-16+shift)<<64|word


def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb
    if not (0<yb<=xb<0x7fff and 0<=d<=15 and J<=a<2*J and J<=b<2*J and (d>0 or b<a) and (d<15 or b>=a)):return None
    q,path,_=vector(a,b,d);return pack(q,path),False


def old_rounding(a,b,d):
    q,path=previous_vector(a,b,d);return pack(q,path)
