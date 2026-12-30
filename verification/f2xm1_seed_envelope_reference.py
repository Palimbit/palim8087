# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen reciprocal-coordinate software seed envelope, not silicon controls."""
from f2xm1_reciprocal_seed_reference import constants,seed

A,BLOW=constants('nearest','floor')
_,BHIGH=constants('nearest','ceil')
assert BHIGH==BLOW+1


def denominator(raw,b):
    e=(raw>>64)-16383;sig=raw&((1<<64)-1)
    d=-e-2;k=133-e;s=131-2*e;product=sig*sig*b
    mask=(1<<d)-1;linear=sig>>d;fraction=sig&mask
    top=(product>>k)&mask;sticky=bool(product&((1<<k)-1))
    return A-linear+(product>>s)+int(fraction<top or (fraction==top and sticky))


def evaluate(raw,pc=3):
    if pc!=3 or not 16320<=raw>>64<=16366 or not raw&(1<<63):return dict(data=0,unsupported=1,ambiguous=0,cycles=0)
    lo=seed(raw,A,BHIGH,67,'ceil');hi=seed(raw,A,BLOW,67,'ceil')
    assert lo<=hi
    return dict(data=lo if lo==hi else 0,unsupported=int(lo!=hi),ambiguous=int(lo!=hi),cycles=172,lower=lo,upper=hi,
        denominator_low=denominator(raw,BLOW),denominator_high=denominator(raw,BHIGH))
