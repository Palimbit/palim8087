# SPDX-License-Identifier: GPL-3.0-or-later
"""Own positive Q83/Q66 quotient contracts; no native F2XM1 rounding policy."""
from fractions import Fraction as F
from tangent_seed_reference import encode
from f2xm1_seed_pair_reference import chain


def quotient(n,d,rc=0):
    assert 0<=n<1<<87 and 0<=d<1<<67 and 0<=rc<4
    if d<1<<66:return dict(data=0,inexact=0,unsupported=1,cycles=0)
    if not n:return dict(data=0,inexact=0,unsupported=0,cycles=0)
    value=F(n,d<<17);code=encode(value,3,rc)
    packed=F(code&((1<<64)-1))*F(2)**((code>>64)-16383-63)
    return dict(data=code,inexact=int(packed!=value),unsupported=0,cycles=154-n.bit_length())


def pair(nlo,dlo,nhi,dhi,rc=0):
    lo,hi=quotient(nlo,dlo,rc),quotient(nhi,dhi,rc)
    return dict(data_lower=lo['data'],data_upper=hi['data'],inexact_lower=lo['inexact'],inexact_upper=hi['inexact'],
                unsupported=lo['unsupported']|hi['unsupported'],cycles=max(lo['cycles'],hi['cycles'])+2)


def result(value,first,quadratic32=False):
    words=chain(value,first,quadratic32)
    if words['unsupported']:
        return dict(data_lower=0,data_upper=0,inexact_lower=0,inexact_upper=0,unsupported=1,cycles=words['cycles']+2)
    packed=pair(words['numerator_lower'],words['denominator_lower'],words['numerator_upper'],words['denominator_upper'])
    return {**packed,'cycles':words['cycles']+packed['cycles']+4}
