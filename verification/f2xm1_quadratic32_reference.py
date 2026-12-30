# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen new software hypothesis: floor32 quadratic, not silicon controls."""
from fractions import Fraction as F
from f2xm1_reconstruction_words_reference import A,B,quantize,packet,reduction


def denominator(r,b=B):
    quadratic=quantize(F(b,1<<71)*r*r,32,'floor')
    return quantize(F(A,1<<66)-r/2+quadratic,67,'ceil')


def evaluate(raw):
    residual,decisions=reduction(raw)
    n=r=quantize(residual,64,'nearest');d=denominator(r)
    states=[]
    for index in reversed(decisions):
        n=quantize(n+(n+d)/(1<<index),68,'floor')
        states.append(dict(index=index,numerator=str(n)))
    return dict(result=f'{packet(n/d):020X}',residual=str(residual),transferred=f'{packet(r):020X}',
                denominator=int(d*(1<<66)),decisions=list(decisions),numerator=str(n),states=states)
