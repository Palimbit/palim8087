# SPDX-License-Identifier: GPL-3.0-or-later
"""Own reciprocal-coordinate Pade seed hypotheses; no ROM words imported.

The rational identity x/(1/ln2-x/2+ln2*x*x/12) avoids multiplying x by ln2
before division. Constants are generated from exact project intervals.
"""
from fractions import Fraction
from f2xm1_reference import ln2_words
from f2xm1_seed_constraints import encode_ratio


def constants(mode_a='floor',mode_b='floor'):
    a,b=ln2_words();lo,hi=Fraction(a,1<<192),Fraction(b,1<<192)
    def word(low,high,scale,mode):
        low*=1<<scale;high*=1<<scale
        if mode=='nearest':low+=Fraction(1,2);high+=Fraction(1,2)
        value=low.numerator//low.denominator
        assert value==high.numerator//high.denominator
        if mode=='ceil':value+=1
        assert 1<<66<=value<1<<67
        return value
    return word(1/hi,1/lo,66,mode_a),word(lo/3,hi/3,69,mode_b)


def seed(raw,a_word,b_word,bits=0,mode='floor',final_chop=False):
    biased=raw>>64;sig=raw&((1<<64)-1)
    if not 16320<=biased<=16366 or not sig>>63:raise ValueError('positive -63..-17 seed research only')
    q=biased-16383-63;scale=71-2*q
    numerator=sig<<(scale+q)
    denominator=(a_word<<(scale-66))-(sig<<(scale+q-1))+sig*sig*b_word
    if bits:
        drop=denominator.bit_length()-bits;whole,remainder=divmod(denominator,1<<drop)
        if mode=='nearest':whole+=int(remainder>(1<<(drop-1)) or (remainder==(1<<(drop-1)) and whole&1))
        elif mode=='ceil':whole+=bool(remainder)
        elif mode=='odd':whole|=int(bool(remainder))
        elif mode!='floor':raise ValueError('quantizer')
        denominator=whole<<drop
    if not final_chop:return encode_ratio(numerator,denominator)
    exponent=numerator.bit_length()-denominator.bit_length()
    if numerator<<(-exponent)<denominator:exponent-=1
    sig=(numerator<<(63-exponent))//denominator
    return ((exponent+16383)<<64)|sig
