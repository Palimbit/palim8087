# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit bit fields and conditional transfer hypotheses, no chip answers."""
import random

C = 3 << 62


def evaluate(square_word, shift, sum_grs, b_grs, carry):
    if shift < 16:
        return 0,0,0,square_word & 7,1
    # Independent oracle: divide once by a power of two in arbitrary precision,
    # then perform signed subtraction of bit patterns (not sticky intervals).
    q=(square_word >> 3)//(1 << (2*shift))
    bit_result=(C-q)*8 + sum_grs-b_grs-1+carry
    x,grs=divmod(bit_result,8)
    assert x==C-q-int(sum_grs+carry<=b_grs) and 1 << 63 <= x < 1 << 64
    return q,x,grs,square_word & 7,0


def square_word(s):
    p=s*s
    return ((p >> 62) << 1) | int(bool(p & ((1 << 62)-1)))


def inputs():
    values=set()
    fractions=[0,1,3,(1 << 32)-1,1 << 32,(1 << 63),(1 << 64)-1]
    for h in fractions:
        for k in [16,17,30,31,32,33,62,63]:
            for product_grs in range(8):
                for a in range(8):
                    for b in range(8):
                        for carry in range(2):values.add(((h << 3)|product_grs,k,a,b,carry))
    rng=random.Random(0x8087F13D)
    sigs={1 << 63,(1 << 63)+1,(1 << 64)-1,0xaaaaaaaaaaaaaaaa,0xb504f333f9de6484}
    sigs.update(rng.getrandbits(64) for _ in range(1024))
    for s in sigs:
        w=square_word(s)
        for k in [16,30,31,32,63]:
            for carry in range(2):values.add((w,k,w&7,rng.randrange(8),carry))
    for k in [0,1,15]:
        for tail in range(8):values.add(((1 << 67)-1,k,tail,7-tail,tail&1))
    return sorted(values)


def cases():
    for row in inputs():
        w,k,a,b,c=row;q,x,g,original,bad=evaluate(*row)
        # Input 80 bits; output 135 bits.
        packed=(w << 13)|(k << 7)|(a << 4)|(b << 1)|c
        packed=(packed << 135)|(q << 71)|(x << 7)|(g << 4)|(original << 1)|bad
        yield packed
