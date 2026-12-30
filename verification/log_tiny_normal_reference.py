# SPDX-License-Identifier: GPL-3.0-or-later
"""Tiny FYL2XP1 normal-product integer reference: shifts vanish below -78."""
J=1<<63
MASK=(1<<64)-1
SCALE=0x8A7FAC5F0511F48D
DIVISION={0:(26,27,24),2:(58,59,53),3:(66,67,64)}


def coefficient(raw_x,pc):
    e=(raw_x>>64&32767)-16383
    if pc not in DIVISION or not -16382<=e<=-79 or not raw_x&J:return None
    m=raw_x&MASK;r,q,p=DIVISION[pc]
    if raw_x>>79:m66=m<<3
    else:
        # Jam the positive offset into the last retained denominator bit.
        rec=(m<<(r+3))//((1<<66)+1)
        if rec<1<<r:rec<<=1;e-=1
        m66=rec<<(66-r)
    quotient=(m66<<q)//(3<<66)
    return e,(quotient*SCALE)>>(q-4)


def evaluate(x,y,cw):
    pc=cw>>8&3;rc=cw>>10&3;v=coefficient(x,pc);yb=y>>64&32767;xe=(x>>64&32767)-16383
    if v is None or not (0<yb<32767 and y&J and 2<=yb+xe<=32763):return None
    e,c=v;sign=(x^y)>>79;p=DIVISION[pc][2];effective=3-rc if sign and rc in (1,2) else rc
    product=c*(y&MASK);length=product.bit_length();exp=yb+e+length-129;shift=length-p
    cell,tail=divmod(product,1<<shift)
    inc=int(effective==2 or (effective==0 and 2*tail>=1<<shift))
    cell+=inc
    if cell==1<<p:cell>>=1;exp+=1
    assert 0<exp<32767 and cell.bit_length()==p
    return (sign<<79)|(exp<<64)|(cell<<(64-p)),32,'3FFF',inc
