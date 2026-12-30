# SPDX-License-Identifier: GPL-3.0-or-later
"""FRNDINT oracle: the D8087-2 rule, with normalized output for valid unnormals."""
from itertools import product
import random
from arithmetic_reference import number
from scale_round_reference import rndint


def evaluate(raw,rc,dm):
    """FRNDINT after FLD, as measured on the D8087-2: see scale_round_reference.rndint.

    Returns result, tag, flags, unsupported, C1 and a nonzero count when the
    unit rounds. Unchanged operands come back as they were.
    """
    exp=(raw>>64)&32767
    tag=1 if raw&((1<<79)-1)==0 else 2 if exp in (0,32767) else 0
    data,result_tag,flags,write,c1,unsupported=rndint(raw,tag,rc<<10|(0x3f if dm else 0x3d))
    if not write:
        data,result_tag=raw,tag
    return data,result_tag,flags,int(unsupported),c1,1 if write else 0


def packed_vectors():
    rng=random.Random(0x8087fcfc)
    one=1<<63
    cases=[]
    for exp,sig,sign,rc,dm in product([0,1,100,16318,16319,16380,16381,16382,16383,16384,
                                     16444,16445,16446,16447,20000,32766,32767],
                                    [0,1,one-1,one,one+1,one+(one>>1),(1<<64)-1],range(2),range(4),range(2)):
        cases.append(((sign<<79)|(exp<<64)|sig,rc,dm))
    for _ in range(2048):
        cases.append((number(rng.randrange(2),rng.randrange(-16382,16384),rng.getrandbits(64)),rng.randrange(4),rng.randrange(2)))
    for raw,rc,dm in cases:
        result,tag,flags,unsupported,increase,cycles=evaluate(raw,rc,dm)
        packed=0
        for value,width in [(raw,80),(rc,2),(dm,1),(result,80),(tag,2),(flags,6),
                            (unsupported,1),(increase,1),(cycles,7)]:
            assert 0<=value<(1<<width)
            packed=(packed<<width)|value
        yield packed
