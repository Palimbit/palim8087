# SPDX-License-Identifier: GPL-3.0-or-later
"""Software-fit proxy, not a claim that native 8087 has a 72-bit datapath."""
from f2xm1_reference import ln2_words,pack_positive

COEFFICIENT=ln2_words()[0]>>(192-72)
assert ln2_words()[1]>>(192-72)==COEFFICIENT


def evaluate(raw,rc=0,pc=3,offset=0):
    if pc!=3 or rc not in range(4):raise ValueError('full64 control only')
    if raw in [0,1<<79]:return raw
    exponent=raw>>64;sig=raw&((1<<64)-1)
    if not 2<=exponent<=16318 or not sig>>63:raise ValueError('tiny positive normals, normal output only')
    return pack_positive(sig*(COEFFICIENT+offset),exponent-16383-135,rc)
