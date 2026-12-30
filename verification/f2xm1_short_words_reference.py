# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exact word contract for frozen short-multiplier software hypothesis."""
from fractions import Fraction as F
from f2xm1_short_product_reference import denominator
from f2xm1_reconstruction_words_reference import transfer,reconstruct,A
from exponential_reduce_reference import evaluate as reduce
from f2xm1_quotient_reference import pair as quotient_pair


def pair(value,decisions=0):
    t=transfer(value)
    if t['unsupported']:
        return dict(data=0,numerator=0,denominator_lower=0,denominator_upper=0,
                    decisions=decisions,unsupported=1,cycles=2)
    d=int(denominator(F(t['numerator'],1<<83))*(1<<66))
    small=not t['numerator'] or t['data']>>64<=16317
    if small:assert d==A
    return dict(data=t['data'],numerator=t['numerator'],denominator_lower=d,denominator_upper=d,
                decisions=decisions,unsupported=0,cycles=t['cycles']+(2 if small else 108))


def chain(value,first):
    residual,mask,cycles,bad=reduce(value,first)
    if bad:return dict(numerator_lower=0,numerator_upper=0,denominator_lower=0,denominator_upper=0,unsupported=1,cycles=2)
    p=pair(residual,mask);n=reconstruct(p['numerator'],p['denominator_lower'],mask)
    return dict(numerator_lower=n['numerator'],numerator_upper=n['numerator'],denominator_lower=p['denominator_lower'],
                denominator_upper=p['denominator_upper'],unsupported=0,cycles=cycles+p['cycles']+22)


def result(value,first):
    words=chain(value,first)
    if words['unsupported']:
        return dict(data_lower=0,data_upper=0,inexact_lower=0,inexact_upper=0,unsupported=1,cycles=words['cycles']+2)
    p=quotient_pair(words['numerator_lower'],words['denominator_lower'],words['numerator_upper'],words['denominator_upper'])
    return {**p,'cycles':words['cycles']+p['cycles']+4}
