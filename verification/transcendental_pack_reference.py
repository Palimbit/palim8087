# SPDX-License-Identifier: GPL-3.0-or-later
"""Rational intervals for a scaled 68-bit magnitude containing an OR tail."""
from fractions import Fraction
import random
from rounding_reference import round_value,PRECISIONS


def evaluate(magnitude,exponent,sign,pc,rc):
    if pc==1 or magnitude==1:return 0,2,0,0,True
    if not magnitude:return sign<<79,1,0,0,False
    prefix=magnitude & ~1
    leading=prefix.bit_length()-1
    biased=exponent+leading-66+16383
    if not 1<=biased<=32766:return 0,2,0,0,True
    # Sample both open interval ends, its midpoint and a point below midpoint.
    # Quantization is monotone; endpoints rounding equally qualifies all tails.
    tails=(Fraction(0),) if not magnitude&1 else (
        Fraction(1,1<<512),Fraction(1),Fraction(1,2),2-Fraction(1,1<<512))
    results=set()
    for tail in tails:
        normalized=Fraction(prefix,1<<leading)+tail/Fraction(1<<leading)
        result,carry,inexact,increased=round_value(normalized,sign,pc,rc)
        if biased+carry>32766:return 0,2,0,0,True
        results.add(((sign<<79)|((biased+carry)<<64)|result,0,inexact,increased,False))
    return results.pop() if len(results)==1 else (0,2,0,0,True)


def cases():
    magnitudes={0,1,2,3,(1<<68)-1,1<<67,(1<<67)+1}
    for leading in range(1,68):
        for tail in range(8):
            magnitudes.add((1<<leading)|tail)
            magnitudes.add(((1<<(leading+1))-1)^tail)
    # Include exact ties with either retained parity at every supported PC.
    for p in PRECISIONS.values():
        for leading in range(p,68):
            quantum=1<<(leading-p+1)
            for odd in (0,1):
                base=(1<<leading)+odd*quantum+quantum//2
                magnitudes.update(base+d for d in (-2,-1,0,1,2))
    rng=random.Random(0x87a11)
    magnitudes.update(rng.getrandbits(68) for _ in range(256))
    for pc in (0,2,3,1):
        for rc in range(4):
            for sign in range(2):
                for magnitude in sorted(magnitudes):
                    # e=66-leading makes the normalized exponent zero; allows
                    # normalization paths of every length without range loss.
                    leading=max(1,(magnitude&~1).bit_length()-1)
                    yield magnitude,66-leading,sign,pc,rc
    for exponent in (-131072,-16450,-16383,-16382,16383,16384,131071):
        for magnitude in (0,1,2,3,1<<66,(1<<67)-1,(1<<68)-1):
            for pc in (0,2,3):
                for rc in range(4):
                    for sign in range(2):yield magnitude,exponent,sign,pc,rc


def packed_cases():
    for magnitude,exponent,sign,pc,rc in cases():
        result,tag,inexact,increased,unsupported=evaluate(magnitude,exponent,sign,pc,rc)
        packed=magnitude
        for value,width in ((exponent&((1<<18)-1),18),(sign,1),(pc,2),(rc,2),
                            (result,80),(tag,2),(inexact,1),(increased,1),(int(unsupported),1)):
            packed=(packed<<width)|value
        yield (packed<<7)|service_edges(magnitude,pc,rc)


def service_edges(magnitude,pc,rc):
    if pc==1 or magnitude in (0,1):return 0
    leading=(magnitude&~1).bit_length()-1
    left=max(0,66-leading)
    limit=64-PRECISIONS[pc]+(1 if rc==0 else 2)
    if magnitude&1 and left>limit:return limit+1
    return abs(66-leading)+2
