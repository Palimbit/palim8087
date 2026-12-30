# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative composition oracle and independent exact rotation witnesses."""
from fractions import Fraction
from functools import lru_cache
import random
from grs_shift_reference import evaluate as shift,witnesses,encode
from grs_add_reference import evaluate as add
from tangent_frontend_reference import inputs as angles,evaluate as frontend

def evaluate(x,y,ex,ey,index):
    ox,oy=max(ex,ey-index),max(ey,ex-index)
    distances=[ox-ex,ox-ey+index,oy-ey,oy-ex+index]
    cycles=0;aligned=[];result=[]
    for phase,(word,distance) in enumerate(zip([x,y,y,x],distances)):
        value,edges,bad=shift(word,False,min(67,distance));assert not bad
        aligned.append(value);cycles+=edges+2
        if phase in [1,3]:
            value,negative,bad,edges=add(aligned[-2],aligned[-1],phase==1);cycles+=edges+2
            if bad:return 0,0,ox,oy,0,1,cycles
            result.append((value,negative))
    assert not result[1][1]
    return result[0][0],result[1][0],ox,oy,result[0][1],0,cycles

@lru_cache(None)
def inputs():
    rows=set()
    values=[0,1,2,3,1<<63,1<<66,(1<<67)-1,(1<<68)-2]
    for ex,ey in [(0,0),(0,-16),(-16,0),(0,-82),(-82,0)]:
        for x in values:
            for y in values:
                for i in range(16):rows.add((x,y,ex,ey,i))
    for ex in [-131072,131071]:
        for ey in [-131072,131071]:
            for i in [0,1,15]:rows.add((1<<66,(1<<66)+1,ex,ey,i))
    rng=random.Random(0x8087C0D)
    for _ in range(1024):rows.add((rng.getrandbits(68),rng.getrandbits(68),rng.randrange(-82,2),rng.randrange(-82,2),rng.randrange(16)))
    for raw in angles():
        x,y,ex,ey,q,_,bad=frontend(raw)
        if not bad and q:
            index=max(i for i in range(16) if q&(1<<(15-i)))
            rows.add((x,y,ex,ey,index))
    return sorted(rows)

def cases_and_certificate():
    rows=[];accepted=0;rejected=0;checks=0;negative_count=0;max_cycles=0
    for x,y,ex,ey,index in inputs():
        rx,ry,ox,oy,negative,bad,cycles=evaluate(x,y,ex,ey,index);max_cycles=max(max_cycles,cycles)
        if bad:rejected+=1
        else:
            accepted+=1;negative_count+=negative
            for a in witnesses(x):
                for b in witnesses(y):
                    vx=a*Fraction(2)**(ex-ox)-b*Fraction(2)**(ey-index-ox)
                    vy=b*Fraction(2)**(ey-oy)+a*Fraction(2)**(ex-index-oy)
                    assert (encode(abs(vx)),encode(vy),int(vx<0))==(rx,ry,negative),(x,y,ex,ey,index)
                    checks+=1
        row=x
        for value,width in [(y,68),(ex&((1<<18)-1),18),(ey&((1<<18)-1),18),(index,4),
            (rx,68),(ry,68),(ox&((1<<18)-1),18),(oy&((1<<18)-1),18),(negative,1),(bad,1),(cycles,9)]:row=(row<<width)|value
        rows.append(row)
    return rows,dict(vectors=len(rows),accepted=accepted,rejected=rejected,accepted_negative_x=negative_count,
        exact_rotation_witnesses=checks,maximum_service_edges=max_cycles,
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,
        policy='one mathematical rotation, independent input OR tails, maximal source anchors, exact 68-GRS output classes',
        limitation='Rejection may be conservative after alignment; no original register rounding or full reconstruction')
