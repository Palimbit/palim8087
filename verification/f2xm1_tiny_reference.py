# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen linear software hypothesis, not recovered Intel controls or ROM.

Train on existing PC3 tiny normal outputs, then freeze before fresh capture.
Other inputs, precision modes, underflow and exception policy are excluded.
"""
from f2xm1_reference import ln2_words,pack_positive

COEFFICIENT=ln2_words()[0]>>(192-67)


def evaluate(raw,rc=0,pc=3,offset=0):
    if pc!=3 or rc not in range(4):raise ValueError('full64 control only')
    if raw in [0,1<<79]:return raw
    exponent=raw>>64;sig=raw&((1<<64)-1)
    if not 2<=exponent<=16318 or not sig>>63:raise ValueError('tiny positive normals, normal output only')
    return pack_positive(sig*(COEFFICIENT+offset),exponent-16383-130,rc)
