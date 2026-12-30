# SPDX-License-Identifier: GPL-3.0-or-later
"""Monotone open interval limits and direct Fraction quantization to temporary64."""
from fractions import Fraction
import random
from grs_shift_reference import witnesses
from rounding_reference import round_value
from transcendental_pack_reference import service_edges,evaluate as pack

EPS=Fraction(1,1<<256)

def quantize(value,exponent,rc):
    if not value:return 0,1
    negative=value<0;value=abs(value)*Fraction(2)**(exponent-66)
    e=value.numerator.bit_length()-value.denominator.bit_length()
    if value<Fraction(2)**e:e-=1
    sig,carry,_,_=round_value(value/Fraction(2)**e,negative,3,rc)
    if not 1<=e+carry+16383<=32766:return None
    return (int(negative)<<79)|((e+carry+16383)<<64)|sig,0

def finite_endpoint(value,exponent):
    if value>=1<<69:return (value>>2)|bool(value&3),exponent+2
    if value>=1<<68:return (value>>1)|bool(value&1),exponent+1
    if value>=1<<67:return value,exponent
    return value<<1,exponent-1

def evaluate(a,b,sub,exponent,rc):
    pa,pb=a&~1,b&~1;sa,sb=a&1,b&1;opened=bool(sa or sb)
    lo=pa-pb-2*sb if sub else pa+pb
    hi=pa-pb+2*sa if sub else pa+pb+2*(sa+sb)
    if lo<0<hi or (lo==0 and hi!=0) or (hi==0 and lo!=0):return 0,2,1,1
    negative=hi<=0 and lo<0
    ml,mu=(-hi,-lo) if negative else (lo,hi)
    mode=0 if rc==0 else (2 if (rc==1 and negative) or (rc==2 and not negative) else 1)
    cycles=1;answers=[]
    for upper,value in enumerate([ml,mu]):
        word,anchor=finite_endpoint(value,exponent)
        if value and not -131072<=anchor<=131071:return 0,2,1,cycles+1
        k=value.bit_length()-1
        tie=k>=64 and value% (1<<(k-63))==1<<(k-64)
        effective_rc=(3 if upper else 2) if mode==0 and opened and tie else (0 if mode==0 else 3 if mode==1 else 2)
        closed,_,_,_,bad=pack(word,anchor,0,3,effective_rc)
        cycles+=service_edges(word,3,effective_rc)+2
        if bad:return 0,2,1,cycles
        # Direct one-sided limit; do not reproduce RTL neighbour adjustment.
        signed_value=Fraction(value)+( -EPS if upper else EPS) if opened else Fraction(value)
        answer=quantize(-signed_value if negative else signed_value,exponent,rc)
        if answer is None:return 0,2,1,cycles
        # Guard excludes range-boundary neighbours outside the normal contract.
        assert not closed>>79
        answers.append(answer)
    if answers[0]!=answers[1]:return 0,2,1,cycles
    data,tag=answers[0]
    for x in witnesses(a):
        for y in witnesses(b):assert quantize(x-y if sub else x+y,exponent,rc)==(data,tag)
    return data,tag,0,cycles

def inputs():
    patterns={0,1,2,3,4,7,8,(1<<68)-1,(1<<68)-2,1<<67,1<<66}
    for k in range(60,68):
        for d in [-3,-2,-1,0,1,2,3,4,6,7,8]:patterns.add((1<<k)+d)
    for a in sorted(patterns):
        for b in [0,1,2,3,4,a,max(0,a-1),(1<<66)|1]:
            for sub in [0,1]:
                for rc in range(4):yield a,b,sub,0,rc
    for ex in [-131072,-16452,-16383,-16382,-82,0,16382,16383,131071]:
        for a,b in [(0,0),(2,0),(1<<66,0),((1<<67)-1,1),((1<<68)-1,(1<<68)-1)]:
            for sub in [0,1]:
                for rc in range(4):yield a,b,sub,ex,rc
    rng=random.Random(0x808764)
    for _ in range(1024):yield rng.getrandbits(68),rng.getrandbits(68),rng.randrange(2),rng.randrange(-82,2),rng.randrange(4)

def cases_and_certificate():
    rows=[];accepted=both_tails=negatives=0;max_cycles=0
    for a,b,sub,ex,rc in inputs():
        data,tag,bad,cycles=evaluate(a,b,sub,ex,rc);max_cycles=max(max_cycles,cycles)
        if not bad:accepted+=1;both_tails+=bool(a&b&1);negatives+=bool(data>>79)
        row=a
        for v,w in [(b,68),(sub,1),(ex&((1<<18)-1),18),(rc,2),(data,80),(tag,2),(bad,1),(cycles,8)]:row=(row<<w)|v
        rows.append(row)
    return rows,dict(vectors=len(rows),accepted=accepted,accepted_two_independent_tails=both_tails,
        accepted_negative=negatives,maximum_service_edges=max_cycles,precision=64,
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,
        numeric_flags=False,policy='unique data/tag under explicit RC; normal results and exact zero; conservative endpoint range guard')
