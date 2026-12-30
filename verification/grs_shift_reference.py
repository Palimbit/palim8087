# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact rational transfer witnesses, separate from chip control/timing."""
from fractions import Fraction
import random

MASK=(1<<68)-1

def evaluate(word,left,distance):
    if not distance or not word:return word,0,0
    if left:
        if word&1:return 0,0,1
        result=word<<distance
        if result>MASK:return 0,69-word.bit_length(),1
        return result,distance,0
    whole=word>>distance
    return whole|bool(word&((1<<distance)-1)),min(distance,67),0

def encode(value):
    whole=value.numerator//value.denominator
    prefix=whole&~1
    return prefix|int(value!=prefix)

def witnesses(word):
    if not word&1:return (Fraction(word),)
    prefix=word&~1
    return tuple(prefix+t for t in [Fraction(1,1<<256),Fraction(1,2),Fraction(1),Fraction(3,2),2-Fraction(1,1<<256)])

def inputs():
    patterns={0,1,2,3,4,7,8,15,MASK,MASK-1,MASK>>1,1<<67,(1<<66)|1,
              int('a'*17,16),int('5'*17,16)}
    for bit in range(68):patterns.update([1<<bit,MASK^(1<<bit)])
    for word in sorted(patterns):
        for distance in range(256):
            for left in [0,1]:yield word,left,distance
    rng=random.Random(0x808768)
    for _ in range(2048):yield rng.getrandbits(68),rng.randrange(2),rng.randrange(256)

def cases_and_certificate():
    cases=[];checks=0;supported=0;ambiguous=0;overflowed=0
    for word,left,distance in inputs():
        shifted,cycles,bad=evaluate(word,left,distance)
        if not bad:
            supported+=1
            factor=Fraction(2)**(distance if left else -distance)
            for value in witnesses(word):
                assert encode(value*factor)==shifted,(word,left,distance,value)
                checks+=1
        elif left and distance and word&1:
            ambiguous+=1
            # Two legal tails yield different transferred prefixes. A single
            # exact 68-GRS output cannot encode this entire scaled interval.
            a,b=Fraction(word&~1)+Fraction(1,1<<512),Fraction(word&~1)+2-Fraction(1,1<<512)
            assert encode(a*(1<<distance))!=encode(b*(1<<distance));checks+=1
        else:
            overflowed+=1;assert word<<distance>MASK;checks+=1
        cases.append((word<<85)|(left<<84)|(distance<<76)|(shifted<<8)|(cycles<<1)|bad)
    return cases,dict(vectors=len(cases),rational_witnesses=checks,supported=supported,
        ambiguous_left=ambiguous,overflowed=overflowed,original_chip_profile=False,
        original_instruction_timing=False,policy='68-bit magnitude with open OR tail (prefix,prefix+2)',
        limitation='No inverse-rotation addition/subtraction or original transfer-control selection')
