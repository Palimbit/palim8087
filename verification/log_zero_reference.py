# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact-domain and signed-zero policy observed in the E8087 logarithms."""
from fractions import Fraction as F

from load_reference import decode_extended


def evaluate(operation, x, y, pc):
    bias=(x>>64)&0x7fff
    if pc not in (0,2,3) or not (0<bias<32767 and x&(1<<63)):
        return None
    if y not in (0,1<<79):
        return None
    v=decode_extended(x)
    if operation=='fyl2x' and v>0:
        negative=v<1
        # E8087 leaves P clear for exact nonzero logarithms (X=2^e, e!=0).
        p=v==1 or bool(x&((1<<63)-1))
    elif operation=='fyl2xp1' and 0<abs(v)<1 and (1-abs(v))**2>F(1,2):
        negative=v<0
        p=True
    else:
        return None
    return y^(int(negative)<<79),32 if p else 0
