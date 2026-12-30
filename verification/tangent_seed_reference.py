# SPDX-License-Identifier: GPL-3.0-or-later
"""Rational Padé coordinates and interval encodings, no original-chip answers."""
from fractions import Fraction
import random
from rounding_reference import round_value
from load_reference import decode_extended

def grs(value,exponent):
    scaled=value/Fraction(2)**(exponent-66)
    whole,tail=divmod(scaled.numerator,scaled.denominator)
    word=(whole&~1)|int(bool(whole&1 or tail))
    assert 0<=word<(1<<68)
    prefix=word&~1
    if word&1:assert prefix<scaled<prefix+2
    else:assert word==scaled
    return word

def evaluate(raw):
    biased=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw>>79 or not sig>>63 or not 16301<=biased<=16367:return 0,0,0,0,1
    exponent=biased-16383
    residual=Fraction(sig)*Fraction(2)**(exponent-63)
    x=(3-residual*residual)/2;y=3*residual/2
    return grs(x,0),grs(y,exponent),0,exponent,0

def inputs():
    raw_values=set()
    for exponent in range(-82,-15):
        for sig in [1<<63,(1<<63)+1,(1<<63)+2,(1<<64)-1,(1<<64)-2,
                    0xaaaaaaaaaaaaaaaa,0xc000000000000000]:
            raw_values.add(((exponent+16383)<<64)|sig)
        for bit in range(63):raw_values.add(((exponent+16383)<<64)|(1<<63)|(1<<bit))
    rng=random.Random(0x808750ED)
    for _ in range(1024):raw_values.add((rng.randrange(16301,16368)<<64)|(1<<63)|rng.getrandbits(63))
    for exponent in [0,1,16300,16301,16318,16319,16320,16366,16367,16368,16383,32767]:
        for sig in [0,1,1<<62,1<<63,(1<<64)-1]:
            for sign in [0,1]:raw_values.add((sign<<79)|(exponent<<64)|sig)
    return sorted(raw_values)

def cases():
    for raw in inputs():
        x,y,ex,ey,unsupported=evaluate(raw)
        yield (raw<<173)|(x<<105)|(y<<37)|((ex&((1<<18)-1))<<19)|((ey&((1<<18)-1))<<1)|unsupported

def encode(value,pc,rc):
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    if value<Fraction(2)**exponent:exponent-=1
    significand,carry,_,_=round_value(value/Fraction(2)**exponent,0,pc,rc)
    return ((exponent+carry+16383)<<64)|significand

def tangent_bounds(angle):
    sine=angle;cosine=Fraction(1);sine_term=angle;cosine_term=Fraction(1)
    for n in range(1,6):
        sine_term*=-angle*angle/Fraction((2*n)*(2*n+1));sine+=sine_term
        cosine_term*=-angle*angle/Fraction((2*n-1)*(2*n));cosine+=cosine_term
    sine_next=-sine_term*angle*angle/Fraction(12*13)
    cosine_next=-cosine_term*angle*angle/Fraction(11*12)
    return sine/(cosine+cosine_next),(sine+sine_next)/cosine

def rounded_cases():
    for raw in inputs():
        if evaluate(raw)[-1]:yield 0;continue
        r=decode_extended(raw);x=(3-r*r)/2;y=3*r/2;row=0
        for pc in [0,2,3]:
            for rc in range(4):
                xb,yb=encode(x,pc,rc),encode(y,pc,rc)
                row=(row<<160)|(xb<<80)|yb
                if pc==3 and rc==0:
                    lower,upper=tangent_bounds(r);pade=y/x
                    assert 0<lower<=upper and pade<lower
                    assert (upper-pade)/lower<r**4/40
                    ratio=decode_extended(yb)/decode_extended(xb)
                    assert max(abs(ratio-lower),abs(ratio-upper))/lower<Fraction(3,1<<64)
        yield row
