# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal preparation profile with explicit low fields; not original-chip controls."""
from fractions import Fraction
from square_x_fields_reference import C
from tangent_frontend_reference import inputs
from cordic_reduce_reference import evaluate as reduce
from tangent_reference import LIMIT,tangent_interval
from tangent_seed_reference import encode
from load_reference import decode_extended


def evaluate(raw,a,b,carry,keep):
    exponent=(raw >> 64)&32767;sig=raw&((1 << 64)-1)
    if raw >> 79 or not sig >> 63 or not 16367<=exponent<=16382 or raw>LIMIT:
        return 0,0,0,0,0,0,1,0
    residual,q,steps,bad=reduce(sig << 3,16382-exponent);assert not bad
    s=residual//8;p=s*s;high=p >> 64
    product_grs=(((p >> 63)&1) << 2)|(((p >> 62)&1) << 1)|int(bool(p&((1 << 62)-1)))
    low=product_grs if keep else a
    scaled=p//(1 << 96)
    x=C-scaled-int(low+carry<=b)
    tail=(low-b-1+carry)%8
    assert high >> 32==scaled
    return x << 3,12*s,s,product_grs,tail,q,0,steps+42


def profiles():
    return [(0,0,0,0),(0,0,1,0),(0,0,0,1),(0,7,0,1)]


def frames():
    for raw in inputs():
        for profile in profiles():yield (raw,*profile)
    # Complete field/carry cross on a nonzero and a zero copied fraction.
    for raw in [0x3FFE8000000000000000,0x3FEFFFFFFFFEAAAAAAAE]:
        for a in range(8):
            for b in range(8):
                for c in range(2):
                    for keep in range(2):yield raw,a,b,c,keep


def cases():
    for raw,a,b,c,keep in frames():
        x,y,s,g,t,q,bad,cycles=evaluate(raw,a,b,c,keep)
        row=(raw << 8)|(a << 5)|(b << 2)|(c << 1)|keep
        for value,width in [(x,68),(y,68),(s,64),(g,3),(t,3),(q,16),(bad,1),(cycles,7)]:row=(row << width)|value
        yield row


def certificate():
    worst=[Fraction(0),Fraction(0)];count=0;zero=0
    for raw in inputs():
        x,y,s,_,_,q,bad,_=evaluate(raw,0,0,0,0)
        if bad:continue
        zero+=s==0
        for borrow in [0,1]:
            # Initial low-field uncertainty has exactly two fractional endpoints.
            initial_x=(x >> 3)+(1-borrow)
            xx,yy=Fraction(initial_x,1 << 63),Fraction(y,1 << 82)
            for i in range(15,-1,-1):
                if q&(1 << (15-i)):xx,yy=xx-yy/Fraction(1 << i),yy+xx/Fraction(1 << i)
            assert xx>0 and yy>0
            ratio=decode_extended(encode(yy,3,0))/decode_extended(encode(xx,3,0))
            lo,hi=tangent_interval(decode_extended(raw))
            error=max(abs(ratio-lo),abs(ratio-hi))/lo
            assert error<Fraction(3,1 << 64)
            worst[borrow]=max(worst[borrow],error)
        count+=1
    return dict(vectors=count,zero_copied_fractions=zero,
        maximum_relative_error=[str(v) for v in worst],maximum_error_units_2minus64=[float(v*(1 << 64)) for v in worst],
        checkpoint='3*2^-64 on retained vectors',original_chip_profile=False,
        inverse_arithmetic='Exact Fraction rotations then explicit RNE64 final coordinates; not RTL reconstruction or original transfer controls.',
        scope='Two seed X endpoints, shared literal Y; not a universal bound or native FPTAN qualification.')
