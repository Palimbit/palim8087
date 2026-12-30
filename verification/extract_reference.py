# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact mathematical FXTRACT oracle for documented finite-normal/true-zero inputs."""
from fractions import Fraction
from load_reference import encode_normal,decode_extended


def extract(value):
    magnitude=value&((1<<79)-1)
    if not magnitude:return value,value,1,1,False
    exponent=(value>>64)&32767;significand=value&((1<<64)-1)
    if not 0<exponent<32767 or significand<(1<<63):return 0,0,3,3,True
    # Infer the binary exponent from the exact rational, independently of the
    # RTL's exponent-field integer encoder, then reconstruct the significand.
    rational=decode_extended(value);absolute=abs(rational)
    binary_exponent=absolute.numerator.bit_length()-absolute.denominator.bit_length()
    scale=Fraction(1<<binary_exponent) if binary_exponent>=0 else Fraction(1,1<<-binary_exponent)
    if absolute<scale:binary_exponent-=1;scale/=2
    sig=encode_normal(rational/scale)
    exp=encode_normal(Fraction(binary_exponent)) if binary_exponent else 0
    assert decode_extended(sig)*scale==rational
    return sig,exp,0,0 if binary_exponent else 1,False


def inputs():
    yield 0;yield 1<<79
    for exponent in range(1,32767):
        significand=(1<<63)|((exponent*0x9e3779b97f4a7c15)&((1<<63)-1))
        for sign in range(2):yield (sign<<79)|(exponent<<64)|significand
    for exponent in [0,1,2,0x3ff8,0x3fff,0x4003,0x7ffe,0x7fff]:
        for significand in [0,1,1<<62,(1<<63)-1,1<<63,(1<<63)+1,(3<<62), (1<<64)-1]:
            for sign in range(2):yield (sign<<79)|(exponent<<64)|significand


def packed_vectors():
    for value in inputs():
        sig,exp,st,et,unsupported=extract(value)
        packed=value
        for v,width in [(sig,80),(exp,80),(st,2),(et,2),(int(unsupported),1)]:packed=(packed<<width)|v
        yield packed
