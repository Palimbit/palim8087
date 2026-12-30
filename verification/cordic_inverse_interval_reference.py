# SPDX-License-Identifier: GPL-3.0-or-later
"""Outward interval reconstruction. This is an instrument, not chip rounding."""
from fractions import Fraction
from functools import lru_cache
import random
from tangent_frontend_reference import inputs as angles,evaluate as frontend
from cordic_reduce_reference import evaluate as reduce
from tangent_seed_reference import encode
from load_reference import decode_extended
from tangent_reference import tangent_interval

WIDTH=192
SCALE=180
MIN=-(1<<(WIDTH-1));MAX=(1<<(WIDTH-1))-1
MASK=(1<<WIDTH)-1

def floor(v):return v.numerator//v.denominator
def ceil(v):return -floor(-v)

def evaluate(xl,xu,yl,yu,q):
    if xl>xu or yl>yu:return (0,0,0,0,0,1)
    for step,i in enumerate(range(15,-1,-1),1):
        if q&(1<<(15-i)):
            # A rational interval matrix, independently rounded OUTWARD.
            a,b=Fraction(1,1<<i),((xl,xu),(yl,yu))
            xl,xu,yl,yu=(floor(b[0][0]-a*b[1][1]),ceil(b[0][1]-a*b[1][0]),
                         floor(b[1][0]+a*b[0][0]),ceil(b[1][1]+a*b[0][1]))
            if min(xl,xu,yl,yu)<MIN or max(xl,xu,yl,yu)>MAX:return (0,0,0,0,step,1)
    return xl,xu,yl,yu,16,0

def grs_bounds(word,exponent):
    unit=Fraction(2)**(exponent-66+SCALE)
    lo=word&~1 if word&1 else word
    hi=lo+2 if word&1 else lo
    assert (lo*unit).denominator==(hi*unit).denominator==1
    # Closed conservative hull of the open sticky interval.
    return int(lo*unit),int(hi*unit)

@lru_cache(None)
def seed_inputs():
    rows=[]
    for raw in angles():
        x,y,ex,ey,q,_,bad=frontend(raw)
        if not bad:rows.append((raw,(*grs_bounds(x,ex),*grs_bounds(y,ey),q)))
    return rows

def inputs():
    # Exhaust every decision mask, not just masks reachable from current angles.
    for q in range(65536):yield (1<<140,(1<<140)+q,1<<130,(1<<130)+q,q)
    for _,row in seed_inputs():yield row
    for q in [0,1,2,0x8000,0xffff,0x5555,0xaaaa]:
        for x,y in [(MIN,MIN),(MIN,MAX),(MAX,MAX),(MAX,MIN),(0,0),(-1,1),(1,-1)]:
            yield x,x,y,y,q
    # Negative odd numbers distinguish floor/ceil from truncation toward zero.
    for i in range(16):
        for x in [-32769,-3,-1,0,1,3,32769]:
            for y in [-32769,-3,-1,0,1,3,32769]:yield x,x,y,y,1<<(15-i)
    rng=random.Random(0x80871A7)
    for _ in range(1024):
        x,y=(rng.randrange(MIN,MAX) for _ in range(2))
        yield x,min(MAX,x+rng.randrange(32)),y,min(MAX,y+rng.randrange(32)),rng.getrandbits(16)
    yield 1,0,0,0,0
    yield 0,0,1,0,0xffff

def cases():
    for row in inputs():
        out=evaluate(*row);packed=0
        for v in row[:4]:packed=(packed<<WIDTH)|(v&MASK)
        packed=(packed<<16)|row[4]
        for v in out[:4]:packed=(packed<<WIDTH)|(v&MASK)
        yield (packed<<6)|(out[4]<<1)|out[5]

def certificate():
    worst=Fraction(0);ambiguous_x=ambiguous_y=ambiguous_either=0;tested=0;examples=[]
    for raw,row in seed_inputs():
        xl,xu,yl,yu,_,bad=evaluate(*row);assert not bad and xl>0 and yl>0
        residual,_,_,_=reduce((raw&((1<<64)-1))<<3,16382-((raw>>64)&32767))
        r=decode_extended(encode(Fraction(residual,1<<82),3,0))
        x,y=(3-r*r)/2,3*r/2
        for i in range(15,-1,-1):
            if row[4]&(1<<(15-i)):x,y=x-y/Fraction(1<<i),y+x/Fraction(1<<i)
        assert xl<=x*(1<<SCALE)<=xu and yl<=y*(1<<SCALE)<=yu
        # All possible nearest64 outputs, including the conservative closed ends.
        xlo,xhi=(encode(Fraction(v,1<<SCALE),3,0) for v in (xl,xu))
        ylo,yhi=(encode(Fraction(v,1<<SCALE),3,0) for v in (yl,yu))
        ambiguous_x+=xlo!=xhi;ambiguous_y+=ylo!=yhi
        ambiguous_either+=(xlo!=xhi or ylo!=yhi)
        if (xlo!=xhi or ylo!=yhi) and len(examples)<16:
            examples.append(dict(angle=f'{raw:020x}',x_lower=f'{xlo:020x}',x_upper=f'{xhi:020x}',
                                 y_lower=f'{ylo:020x}',y_upper=f'{yhi:020x}'))
        lower,upper=tangent_interval(decode_extended(raw))
        ratio_lo=decode_extended(ylo)/decode_extended(xhi)
        ratio_hi=decode_extended(yhi)/decode_extended(xlo)
        error=max(abs(ratio_lo-upper),abs(ratio_hi-lower))/lower
        assert error<Fraction(3,1<<64),(f'{raw:020x}',error)
        worst=max(worst,error);tested+=1
    return dict(vectors=tested,maximum_relative_error=str(worst),
        maximum_error_in_2_power_minus64_units=float(worst*(1<<64)),
        ambiguous_nearest64_x=ambiguous_x,ambiguous_nearest64_y=ambiguous_y,
        ambiguous_nearest64_either=ambiguous_either,unambiguous_nearest64_pair=tested-ambiguous_either,
        ambiguity_examples=examples,checked_relative_error_objective='3/2^64 on these vectors only',
        common_unit='2^-180',width=WIDTH,original_chip_profile=False,
        interval_policy='closed sticky hull; outward floor/ceil after each inverse rotation',
        warning='Encloses exact rotations of the seed, not unknown original intermediate rounding')
