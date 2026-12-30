# SPDX-License-Identifier: GPL-3.0-or-later
"""Fraction-based reduction/seed and exact inverse rotations; no chip oracle."""
from fractions import Fraction
from functools import lru_cache
from cordic_reduce_reference import constants,evaluate as reduce
from tangent_seed_reference import encode,evaluate as seed
from tangent_reference import inputs as old_inputs,LIMIT,tangent_interval
from load_reference import decode_extended

def evaluate(raw):
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw>>79 or not sig>>63 or not 16367<=exponent<=16382 or raw>LIMIT:return 0,0,0,0,0,0,1
    value,decisions,steps,bad=reduce(sig<<3,16382-exponent);assert not bad and value and not decisions&0x8000
    exact=Fraction(value,1<<82);residual80=encode(exact,3,0)
    x,y,ex,ey,bad=seed(residual80);assert not bad
    packing_steps=2+abs(66-value.bit_length())
    return x,y,ex,ey,decisions,steps+packing_steps+41,0

@lru_cache(None)
def inputs():
    result=set(old_inputs())
    for biased in range(16367,16383):
        for bit in range(63):result.add((biased<<64)|(1<<63)|(1<<bit))
    for row in constants():
        center=encode(Fraction(row['lower']),3,0);assert center==encode(Fraction(row['upper']),3,0)
        for offset in [-2,-1,0,1,2]:result.add(center+offset)
    return sorted(result)

def cases():
    for raw in inputs():
        x,y,ex,ey,q,cycles,bad=evaluate(raw)
        yield (raw<<196)|(x<<128)|(y<<60)|((ex&((1<<18)-1))<<42)|((ey&((1<<18)-1))<<24)|(q<<8)|(cycles<<1)|bad

def reconstruction_certificate():
    worst=Fraction(0);tested=0;residual_min=None;residual_max=None
    for raw in inputs():
        if evaluate(raw)[-1]:continue
        value,q,_,_=reduce((raw&((1<<64)-1))<<3,16382-((raw>>64)&32767))
        rounded=encode(Fraction(value,1<<82),3,0);r=decode_extended(rounded)
        exponent=((rounded>>64)&32767)-16383
        residual_min=exponent if residual_min is None else min(residual_min,exponent)
        residual_max=exponent if residual_max is None else max(residual_max,exponent)
        x,y=(3-r*r)/2,3*r/2
        for index in range(15,-1,-1):
            if q&(1<<(15-index)):x,y=x-y/Fraction(1<<index),y+x/Fraction(1<<index)
        assert x>0 and y>0
        ratio=decode_extended(encode(y,3,0))/decode_extended(encode(x,3,0))
        lower,upper=tangent_interval(decode_extended(raw))
        error=max(abs(ratio-lower),abs(ratio-upper))/lower
        assert error<Fraction(3,1<<64),(f'{raw:020x}',error)
        worst=max(worst,error);tested+=1
    return dict(vectors=tested,maximum_relative_error=str(worst),objective='3/2^64',
        original_chip_profile=False,reconstruction_hardware=False,
        inverse_rotation_arithmetic='exact Fraction; simultaneous old X and Y; indices 15 down to 0',
        residual_min_exponent=residual_min,residual_max_exponent=residual_max)
