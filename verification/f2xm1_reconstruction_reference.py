# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exponential reduction/reconstruction hypothesis, not original microcode.

Nave's three-phase CORDIC description motivates the structure only. The
log2(1+2^-i) factors and Pade seed below are independently derived identities;
the paper does not specify these as the 8087's F2XM1 equations or controls.
All constants are generated with rational bounds, never read from a ROM.
"""
from fractions import Fraction
from functools import lru_cache
from f2xm1_reference import ln2_words
from f2xm1_tiny_interval_reference import UPPER
from tangent_seed_reference import encode


def power2(exponent):return Fraction(2)**exponent


def exponent_of(value):
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    return exponent-int(value<power2(exponent))


def quantize(value,bits,nearest=False):
    if not value:return value
    quantum=power2(exponent_of(value)-bits+1);scaled=value/quantum
    integer,remainder=divmod(scaled.numerator,scaled.denominator)
    if nearest:integer+=int(2*remainder>scaled.denominator or (2*remainder==scaled.denominator and integer&1))
    return integer*quantum


@lru_cache(None)
def constants():
    a,b=ln2_words();ln2low,ln2high=Fraction(a,1<<192),Fraction(b,1<<192)
    rows=[]
    for index in range(1,17):
        # ln(1+t) = 2 atanh(t/(2+t)); positive series and geometric tail.
        t=Fraction(1,1<<index);z=t/(2+t);count=72
        lo=2*sum((z**(2*k+1)/(2*k+1) for k in range(count)),Fraction())
        tail=2*z**(2*count+1)/((2*count+1)*(1-z*z))
        lower,upper=lo/ln2high,(lo+tail)/ln2low;scale=1<<(66+index)
        word=(lower*scale).numerator//(lower*scale).denominator
        assert word==(upper*scale).numerator//(upper*scale).denominator
        assert 1<<66<=word<1<<67
        rows.append(dict(index=index,word=word,lower=str(lower),upper=str(upper)))
    return rows


def decode(raw):
    exponent=raw>>64;sig=raw&((1<<64)-1)
    if not 16320<=exponent<=16382 or not sig>>63 or raw>0x3ffe8000000000000000:
        raise ValueError('general positive-normal F2XM1 research domain only')
    return sig*power2(exponent-16383-63)


def evaluate(raw,offsets=(0,)*16,product_bits=0,seed_bits=0,reconstruction_bits=0,nearest=False,trace=False,numerator_bits=0,denominator_bits=0,denominator_nearest=False,coefficient=UPPER):
    original=decode(raw);residual=original;decisions=[]
    assert len(offsets)==16 and all(v in [0,1] for v in offsets)
    for row,offset in zip(constants(),offsets):
        angle=Fraction(row['word']+offset,1<<(66+row['index']))
        if residual>angle:residual-=angle;decisions.append(row['index'])
    # This rational approximates exp(2v)-1: 6v/(3-3v+v^2).
    v=residual*Fraction(coefficient,1<<73)
    if product_bits:v=quantize(v,product_bits,nearest)
    numerator=6*v;denominator=3-3*v+v*v
    if seed_bits:numerator=quantize(numerator,seed_bits,nearest);denominator=quantize(denominator,seed_bits,nearest)
    if numerator_bits:numerator=quantize(numerator,numerator_bits)
    if denominator_bits:denominator=quantize(denominator,denominator_bits,denominator_nearest)
    states=[]
    for index in reversed(decisions):
        numerator+=(numerator+denominator)*power2(-index)
        if reconstruction_bits:numerator=quantize(numerator,reconstruction_bits,nearest)
        if trace:states.append(dict(index=index,numerator=str(numerator),denominator=str(denominator)))
    value=numerator/denominator;result=encode(value,3,0)
    record=dict(result=f'{result:020X}',decisions=decisions,residual=str(residual))
    if trace:record.update(states=states,value=str(value),product=str(v))
    return record
