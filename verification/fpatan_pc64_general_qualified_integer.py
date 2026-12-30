# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded serial PC64 residue with raw-even multiplicand."""
from fpatan_reduced_short_reference import J,MASK


def mul67x35(a,b):
    assert 0<=a<1<<67 and 0<=b<1<<35
    value=0
    for bit in range(35):
        if b>>bit&1:value+=a<<bit
    assert value<1<<102
    return value


def div104x67(a,b):
    assert 0<=a<1<<104 and 0<b<1<<67
    # 38 quotient bits, after taking the upper 66 numerator bits.
    rem=a>>38;assert rem<b
    q=0
    for bit in reversed(range(38)):
        rem=(rem<<1)|(a>>bit&1);q<<=1
        if rem>=b:rem-=b;q|=1
    assert 0<=rem<b and a==q*b+rem
    return q,rem


def ceil24(v):
    return -((-v)//24)


def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK;d=xb-yb;shift=int(b<a);e=d+shift
    if not (0<yb<xb<0x7fff and x&y&J and 15<=d<=32 and 16<=e<=32):return None
    q8=(b<<(66+shift))//a;q,t=divmod(q8,8)
    coarse_hi=q>>(30+shift)
    m=q8&~1 if shift else q8
    n=mul67x35(m,coarse_hi)>>(34-shift+2*e)
    assert 0<=n<1<<35
    den=12*J+n
    prod=mul67x35(m,n);k,r=div104x67(3*prod,den)
    assert k<1<<37
    k1=k+int(r!=0)
    k2=2*k+(0 if r==0 else 1 if 2*r<=den else 2)
    te=t&~1 if shift else t;off=2*int(bool(t&2)) if shift else t&1
    # Integer ceiling before the constant division preserves the exact
    # rational word, including the two different normalization grids.
    exp=16383-e
    if k1+off-3*te>24*(q-J):
        result=2*q-ceil24(k2+2*off-6*te-12);exp-=1
    else:
        result=q-ceil24(k1+off-3*te-12)
        if shift:result=min(q,result)
    if result>=2*J:result>>=1;exp+=1
    assert J<=result<2*J
    return (exp<<64)|result,False
