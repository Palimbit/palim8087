# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen uniform short-multiplicand hypothesis, NOT original silicon controls.

Truncate one multiplicand to34 significant bits in each quadratic product:
floor34(r)*r, then floor34(B)*square. No per-input coefficient correction.
"""
from fractions import Fraction as F
from f2xm1_reconstruction_words_reference import A,B,quantize,reduction,packet

SHORT_B=(B>>33)<<33
assert SHORT_B==(B>>35)<<35 # bits32..35 are numerically indistinguishable here


def denominator(r):
    short=quantize(r,34,'floor')
    quadratic=F(SHORT_B,1<<71)*short*r
    return quantize(F(A,1<<66)-r/2+quadratic,67,'ceil')


def evaluate(raw):
    residual,decisions=reduction(raw)
    n=r=quantize(residual,64,'nearest');d=denominator(r);states=[]
    for index in reversed(decisions):
        n=quantize(n+(n+d)/(1<<index),68,'floor')
        states.append(dict(index=index,numerator=str(n)))
    return dict(result=f'{packet(n/d):020X}',residual=str(residual),transferred=f'{packet(r):020X}',
                short_operand=str(quantize(r,34,'floor')),denominator=int(d*(1<<66)),
                decisions=list(decisions),numerator=str(n),states=states)
