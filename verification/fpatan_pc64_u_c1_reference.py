# SPDX-License-Identifier: GPL-3.0-or-later
"""PC64 U masked: distinguish final increment from carry of rounded normal quotient."""
J=1<<63
MASK=(1<<64)-1

def evaluate(x,y,rc):
    a,b=x&MASK,y&MASK;d=(x>>64&32767)-(y>>64&32767);norm=int(b<a);e=16383-d-norm
    if not (a>=J and b>=J and e<=0):return None
    n=b<<max(0,16445-d);den=a<<max(0,d-16445);q,t=divmod(n,den)
    direct_inc=int((rc==2 and t!=0) or (rc==0 and 2*t>=den));value=q+direct_inc
    q0,t0=divmod(b<<(63+norm),a);inc0=int((rc==2 and t0!=0) or (rc==0 and (2*t0>a or (2*t0==a and q0&1))))
    before=(q0+inc0)>>(1-e);c1=int(value>before)
    return value,32 if value==0 else 48,'7FFF' if value==0 else 'BFFF',c1,direct_inc
