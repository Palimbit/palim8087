# SPDX-License-Identifier: GPL-3.0-or-later
"""Signed result classes from Cartesian rational witnesses, not integer addition."""
import random
from grs_shift_reference import witnesses,encode

MAX=1<<68

def evaluate(a,b,subtract):
    outcomes=set()
    for x in witnesses(a):
        for y in witnesses(b):
            value=x-y if subtract else x+y
            outcomes.add(None if abs(value)>=MAX else (encode(abs(value)),int(value<0)))
    cycles=0 if a&b&1 else 2+int(subtract and (a&~1)<(b&~1))
    if len(outcomes)!=1 or None in outcomes:return 0,0,1,cycles
    assert not a&b&1,'independent unknown tails cannot determine a single result class'
    word,negative=outcomes.pop()
    return word,negative,0,cycles

def inputs():
    for a in range(32):
        for b in range(32):
            for subtract in [0,1]:yield a,b,subtract
    patterns={0,1,2,3,4,7,8,MAX-1,MAX-2,MAX//2,MAX//2-1}
    for bit in range(1,68):
        patterns.update([1<<bit,(1<<bit)+1,(1<<bit)-1,MAX-(1<<bit)])
    # Cross every bit pattern with small tails and carry/borrow neighbours.
    for a in sorted(patterns):
        for b in sorted({0,1,2,3,4,MAX-1,MAX-2,a,max(0,a-1),min(MAX-1,a+1),MAX-1-a}):
            for subtract in [0,1]:yield a,b,subtract
    rng=random.Random(0x8087ADD)
    for _ in range(2048):yield rng.getrandbits(68),rng.getrandbits(68),rng.randrange(2)

def cases():
    for a,b,sub in inputs():
        word,neg,bad,cycles=evaluate(a,b,sub)
        yield (a<<141)|(b<<73)|(sub<<72)|(word<<4)|(neg<<3)|(bad<<2)|cycles
