# SPDX-License-Identifier: GPL-3.0-or-later
"""Software-consistent numerical hypothesis, not an identified physical 8087.

Fit using 2736 previously observed E8087 pairs. Frozen before the next oracle
campaign. Values are mathematical floor67 constants plus the listed offsets;
no Intel ROM or implementation bytes were read to obtain them.
"""
from fptan_constant_isolation_reference import evaluate as inverse
from fptan_reconstruction_reference import small_seed
from tangent_reference import LIMIT

OFFSETS=(0,1,0,0,0,1,0,0,1,1,1,1,1,1,1,1)


def evaluate(raw,trace=False):
    if raw==0:return dict(x='3FFF8000000000000000',y='00000000000000000000',route='zero')
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw<0 or raw>>79 or not sig>>63 or raw>LIMIT:raise ValueError('positive normal domain only')
    k=16383-exponent
    if 17<=k<=82:
        x,y=small_seed(raw);return dict(x=x,y=y,route='small')
    if not 1<=k<=16:raise ValueError('outside tested exponent range -82..-1')
    return dict(**inverse(raw,OFFSETS,trace),route='reconstruction')
