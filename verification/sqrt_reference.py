# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer-square and exact-rational oracle; no floating-point square root."""
from itertools import product
from math import isqrt
import random
from arithmetic_reference import number
from load_reference import decode_extended,power_two
from special_reference import classify,INDEFINITE


def evaluate(raw,pc,rc,affine,dm):
    if pc==1:
        return 0,3,0,1,0,0
    kind=classify(raw)
    if kind=='zero':
        return raw,1,0,0,0,0
    if kind=='denormal' and not dm:
        return 0,3,2,0,0,0
    if kind=='nan':
        return raw,2,1,0,0,0
    if kind=='infinity' and affine and not raw >> 79:
        return raw,2,0,0,0,0
    if raw >> 79 or kind!='normal':
        return INDEFINITE,2,1,0,0,0
    value=decode_extended(raw)
    exponent=(((raw >> 64)&32767)-16383)//2
    precision={0:24,2:53,3:64}[pc]
    square_units=value/power_two(2*(exponent-precision+1))
    floor=isqrt(square_units.numerator//square_units.denominator)
    assert floor*floor*square_units.denominator<=square_units.numerator
    assert (floor+1)**2*square_units.denominator>square_units.numerator
    inexact=floor*floor*square_units.denominator!=square_units.numerator
    midpoint_comparison=4*square_units.numerator-square_units.denominator*(2*floor+1)**2
    increased=(midpoint_comparison>0 or (midpoint_comparison==0 and floor&1)) if rc==0 else inexact if rc==2 else False
    rounded=floor+int(increased)
    if rounded==1<<precision:
        rounded>>=1;exponent+=1
    payload=((exponent+16383)<<64)|(rounded<<(64-precision))
    return payload,0,32 if inexact else 0,0,int(increased),68


def vectors():
    one=1<<63
    for exp,sig,pc,rc in product([-16382,-16381,-1023,-2,-1,0,1,2,127,1023,16382,16383],
                                [one,one+1,one+(one>>2),one+(one>>1),(1<<64)-1], [0,2,3],range(4)):
        yield number(0,exp,sig),pc,rc,0,1
    for raw,pc,rc,affine,dm in product([0,1<<79,1,one-1,number(0,0,one-1),number(1,0,one),
                                      0x7fff8000000000000000,0xffff8000000000000000,
                                      0x7fff8000000000000001,INDEFINITE], [0,1,2,3],range(4),range(2),range(2)):
        yield raw,pc,rc,affine,dm
    rng=random.Random(0x8087fafa)
    for _ in range(2048):
        yield number(0,rng.randrange(-16382,16384),one|rng.getrandbits(63)),rng.choice([0,2,3]),rng.randrange(4),rng.randrange(2),1


def packed_vectors():
    for raw,pc,rc,affine,dm in vectors():
        payload,tag,flags,unsupported,increased,cycles=evaluate(raw,pc,rc,affine,dm)
        packed=0
        for value,width in [(raw,80),(pc,2),(rc,2),(affine,1),(dm,1),(payload,80),
                            (tag,2),(flags,6),(unsupported,1),(increased,1),(cycles,7)]:
            assert 0<=value<(1<<width)
            packed=(packed<<width)|value
        yield packed
