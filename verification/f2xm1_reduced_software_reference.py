# SPDX-License-Identifier: GPL-3.0-or-later
"""Reduced-precision E8087 seed transfers, using exact reference arithmetic."""
from fractions import Fraction as F

from f2xm1_reconstruction_words_reference import decode, quantize
from f2xm1_short_product_reference import denominator
from f2xm1_software_words_reference import factor_table, half_up


def evaluate(raw, pc):
    """Return the observed-profile candidate and the selected factor indices."""
    if pc not in (0,2,3):
        raise ValueError('PC must select 24, 53 or 64 bits')
    if raw in (0,1<<79):
        return raw,()
    biased=raw>>64
    if not 16320<=biased<=16382 or not raw&(1<<63) or raw>0x3ffe8000000000000000:
        raise ValueError('only canonical positive arguments from exponent -63 through 0.5')
    residual=decode(raw)
    decisions=[]
    for index,logarithm in factor_table():
        if residual>=logarithm:
            residual-=logarithm
            decisions.append(index)
    q=residual/denominator(residual)
    if pc==3:
        value=quantize(q,66)
    else:
        anchor=-15 if decisions else biased-16383
        quantum=F(2)**(anchor-(26 if pc==0 else 55))
        value=(q//quantum)*quantum
        if pc==2:
            value/=8
            if not decisions:
                # E8087 emits this unnormal storage encoding in the
                # observed PC53 no-factor path. This branch is diagnostic.
                fraction=int(value/(F(2)**(anchor-64)))
                return ((biased-1)<<64)|fraction,tuple(decisions)
    for i in reversed(decisions):
        value=quantize(value+quantize(1+value,67)/(1<<i),66)
    return (half_up(value) if value else 0),tuple(decisions)
