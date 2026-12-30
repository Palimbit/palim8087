# SPDX-License-Identifier: GPL-3.0-or-later
"""E8087 reduced-PC FPATAN tiny quotient candidate; not native silicon."""
from fpatan_reduced_short_reference import J,MASK,BITS

def evaluate(x,y,pc,rc,um,tie_even=False):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK
    if pc not in BITS or not (0<yb<xb<0x7fff and J<=a<2*J and J<=b<2*J):return None
    d=xb-yb;normalize=int(b<a);exp=16383-d-normalize
    if exp>0:return None
    if not um:
        q,rem=divmod(b<<BITS[pc],a);inc=int(rc==2 and rem!=0)
        value=((exp+24576)<<64)|(q<<(63-BITS[pc]+normalize))|inc
        return value,48,'3FFF',inc
    # Subnormal rounding is on the absolute requested precision grid,
    # not the truncated intermediate quotient's normal precision.
    precision=24 if pc==0 else 53
    shift=precision+16381-d
    n,den=(b<<shift,a) if shift>=0 else (b,a<<-shift)
    cell,tail=divmod(n,den)
    inc=int((rc==2 and tail!=0) or (rc==0 and
        (2*tail>den or (2*tail==den and (not tie_even or cell&1)))))
    value=(cell+inc)<<(64-precision)
    return value,32 if value==0 else 48,'7FFF' if value==0 else 'BFFF',inc
