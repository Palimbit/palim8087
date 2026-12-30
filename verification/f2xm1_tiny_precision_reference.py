# SPDX-License-Identifier: GPL-3.0-or-later
"""Experimental pre-normalization PC cut fitted to E8087, not silicon controls.

Retain p+3 bits in the unnormalized 136-bit product, jam the discarded tail,
then normalize and round to full64. The coefficient interval stays frozen.
PC3 is identical to the earlier producer, including ambiguity diagnostics.
"""
from f2xm1_reference import PRECISIONS,pack_positive
from f2xm1_tiny_interval_reference import LOWER,UPPER


def endpoint(sig,exponent,coefficient,pc,rc):
    product=sig*coefficient
    cut=136-(PRECISIONS[pc]+3)
    retained=product>>cut<<cut
    jammed=retained|int(retained!=product)
    return pack_positive(jammed,exponent-16383-135,rc)


def evaluate(raw,rc=0,pc=3):
    if pc not in PRECISIONS or rc not in range(4):return dict(data=0,unsupported=1,ambiguous=0,cycles=0)
    if raw in [0,1<<79]:return dict(data=raw,unsupported=0,ambiguous=0,cycles=0)
    exponent=raw>>64;sig=raw&((1<<64)-1)
    if not 2<=exponent<=16319 or not sig>>63:return dict(data=0,unsupported=1,ambiguous=0,cycles=0)
    low=endpoint(sig,exponent,LOWER,pc,rc);high=endpoint(sig,exponent,UPPER,pc,rc)
    assert low<=high
    return dict(data=low if low==high else 0,unsupported=int(low!=high),ambiguous=int(low!=high),cycles=36,lower=low,upper=high)


def evaluate_minimum(raw,cw):
    """Minimum normal input in the opt-in general instruction profile."""
    if raw>>64!=1 or not raw&(1<<63) or ((cw>>8)&3) not in PRECISIONS:
        raise ValueError('requires positive minimum-exponent normal and a defined PC')
    sig=raw&((1<<64)-1)
    pc,rc=(cw>>8)&3,(cw>>10)&3
    threshold=1<<135
    low_tiny=sig*LOWER<threshold
    high_tiny=sig*UPPER<threshold
    if low_tiny!=high_tiny:
        return 0,0,'ambiguous'
    if low_tiny and cw&16:
        return 0,0,'masked-underflow'
    scale=0x6001 if low_tiny else 1
    low=endpoint(sig,scale,LOWER,pc,rc)
    high=endpoint(sig,scale,UPPER,pc,rc)
    if low!=high:
        return 0,0,'ambiguous'
    return low,(48 if low_tiny else 32),'supported'
