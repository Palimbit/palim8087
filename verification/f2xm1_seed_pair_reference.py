# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact rational N/D bundle oracle; explicit hypothesis, NOT native controls."""
from fractions import Fraction as F
from f2xm1_reconstruction_words_reference import transfer, quantize, reconstruct, A, B
from f2xm1_reciprocal_seed_reference import constants

BHIGH=constants('nearest','ceil')[1]
assert BHIGH==B+1 and B&7==0


def evaluate(value, decisions=0, quadratic32=False):
    assert 0<=value<1<<68 and 0<=decisions<1<<16
    t=transfer(value)
    if t['unsupported']:
        return dict(data=0,numerator=0,denominator_lower=0,denominator_upper=0,
                    decisions=decisions,unsupported=1,cycles=2)
    n=t['numerator'];r=F(n,1<<83)
    from f2xm1_quadratic32_reference import denominator
    ds=[int((denominator(r,b) if quadratic32 else
             quantize(F(A,1<<66)-r/2+F(b,1<<71)*r*r,67,'ceil'))*(1<<66)) for b in [B,BHIGH]]
    small=not n or t['data']>>64<=16317
    if small:assert ds==[A,A]
    return dict(data=t['data'],numerator=n,denominator_lower=ds[0],denominator_upper=ds[1],
                decisions=decisions,unsupported=0,cycles=t['cycles']+(2 if small else 108))


def chain(value,first,quadratic32=False):
    from exponential_reduce_reference import evaluate as reduce
    residual,mask,cycles,bad=reduce(value,first)
    if bad:return dict(numerator_lower=0,numerator_upper=0,denominator_lower=0,
                       denominator_upper=0,unsupported=1,cycles=2)
    pair=evaluate(residual,mask,quadratic32)
    lo=reconstruct(pair['numerator'],pair['denominator_lower'],mask)
    hi=reconstruct(pair['numerator'],pair['denominator_upper'],mask)
    return dict(numerator_lower=lo['numerator'],numerator_upper=hi['numerator'],
                denominator_lower=pair['denominator_lower'],denominator_upper=pair['denominator_upper'],
                unsupported=0,cycles=cycles+pair['cycles']+22)
