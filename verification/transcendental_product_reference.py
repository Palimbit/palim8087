# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact integer products; neither an 8087 microcode model nor a float oracle."""
import random

MASK=(1<<64)-1
def cases():
    pairs=set()
    def add(a,b):
        assert 0<=a<=MASK and 0<=b<=MASK
        pairs.add((a,b));pairs.add((b,a))
    boundaries={0,1,2,3,MASK,MASK-1,0xaaaaaaaaaaaaaaaa,0x5555555555555555}
    for bit in range(64):
        for offset in [-1,0,1]:
            value=(1<<bit)+offset
            if 0<=value<=MASK:boundaries.add(value)
    for a in sorted(boundaries):
        add(a,a)
        for b in [0,1,2,3,MASK,MASK-1,0xaaaaaaaaaaaaaaaa,0x5555555555555555]:add(a,b)
    for a_bit in range(64):
        for b_bit in range(64):add(1<<a_bit,1<<b_bit)
    rng=random.Random(0x808764128)
    for _ in range(2048):
        a,b=rng.getrandbits(64),rng.getrandbits(64)
        add(a,b);add(a,a)
    for a,b in sorted(pairs):
        product=a*b
        assert 0<=product<(1<<128)
        # Independent residues check fixture width/serialization as well.
        for prime in [65521,65519,65497]:assert product%prime==((a%prime)*(b%prime))%prime
        yield (a<<192)|(b<<128)|product
