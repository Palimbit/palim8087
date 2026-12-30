# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative software coefficient envelope; not a native ln2 interval.

Both endpoints are BELOW mathematical ln2. The envelope models current E8087
observations only; it deliberately rejects undecidable last-bit results.
"""
from f2xm1_reference import ln2_words,pack_positive,rank

UPPER=ln2_words()[0]>>(192-72)
LOWER=UPPER-1
assert ln2_words()[1]>>(192-72)==UPPER


def evaluate(raw,rc=0,pc=3):
    if pc!=3 or rc not in range(4):return dict(data=0,unsupported=1,ambiguous=0,cycles=0)
    if raw in [0,1<<79]:return dict(data=raw,unsupported=0,ambiguous=0,cycles=0)
    exponent=raw>>64;sig=raw&((1<<64)-1)
    if not 2<=exponent<=16318 or not sig>>63:return dict(data=0,unsupported=1,ambiguous=0,cycles=0)
    power=exponent-16383-135
    low=pack_positive(sig*LOWER,power,rc);high=pack_positive(sig*UPPER,power,rc)
    assert rank(low)<=rank(high)
    return dict(data=low if low==high else 0,unsupported=int(low!=high),ambiguous=int(low!=high),cycles=36,lower=low,upper=high)
