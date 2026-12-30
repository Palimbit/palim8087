# SPDX-License-Identifier: GPL-3.0-or-later
"""Predicates for masked-range-independent FYL2X near a power of two."""
from fractions import Fraction as F

from f2xm1_reconstruction_reference import exponent_of
from fyl2x_power_two_reference import J, MASK, evaluate
from load_reference import decode_extended


def near_power(raw):
    bias=(raw >> 64)&0x7fff
    sig=raw&MASK
    if raw >> 79 or not 1<=bias<=32766 or sig<J:
        return None
    if J < sig <= J+8:
        power=bias-16383
    elif sig>=2*J-8:
        power=bias-16382
    else:
        return None
    return power if 32<=abs(power)<=16383 else None


def qualified(raw_x,raw_y,rc):
    power=near_power(raw_x)
    bias_y=(raw_y>>64)&0x7fff
    if power is None or not 1<=bias_y<=32766 or not raw_y&J:
        return None
    value=abs(power*decode_extended(raw_y))
    exponent=exponent_of(value)
    # A relative radius of 2^-58 is less than 64 full-precision units
    # after normalizing. PC53 changes every 2048 of those units.
    tail=int(value*F(2)**(63-exponent))&2047
    certain=(tail<960 or tail>1088) if rc==0 else (64<tail<1984)
    if not certain:
        return None
    result,tag,flags,unsupported=evaluate(((power+16383)<<64)|J,raw_y,2,rc)
    if unsupported or tag!=0 or flags!=32 or (result>>64)&0x7fff>=32767:
        return None
    # Exclude any directed masked overflow returning largest finite.
    if exponent>=16384:
        return None
    return result
