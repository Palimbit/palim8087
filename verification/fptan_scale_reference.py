# SPDX-License-Identifier: GPL-3.0-or-later
"""Packing/scale contract from documented assignments; no original rounding oracle."""
from fractions import Fraction
import random
from functools import lru_cache
from tangent_seed_reference import encode
from tangent_frontend_reference import inputs as angles,evaluate as frontend
from tangent64_reference import rotate,expand
from temporary64_reference import evaluate as temporary
from load_reference import decode_extended
from tangent_reference import tangent_interval
from grs_shift_reference import witnesses

def evaluate(x,y,biased,first):
    e=biased-16383+first
    if x<(1<<62) or y<(1<<66) or not 1<=biased<=32766 or e+16383+int(y>=1<<67)>32766:return 0,0,1
    xv=Fraction(x,1<<63)
    # The exact literal point and every OR-tail witness must chop to one result.
    answers={encode(v*Fraction(2)**(e-66),3,3) for v in witnesses(y)}
    assert len(answers)==1
    return encode(xv,3,3),answers.pop(),0

@lru_cache(None)
def frame(raw,rc):
    x0,y0,ex0,ey0,q,_,bad=frontend(raw);assert not bad
    e=((raw>>64)&32767)-16383;first_index=-e-1;first=int(bool(q&(1<<(15-first_index))))
    if q:
        last=min(i for i in range(16) if q&(1<<(15-i)))
        assert -last==e+first
    else:assert e==-16 and first==0
    xdata,_,bad,_=temporary(x0,0,False,ex0,rc);assert not bad
    x,ex=expand(xdata);y,ey=y0,ey0
    if q:
        for i in range(15,-1,-1):
            if q&(1<<(15-i)):
                x,y,ex,ey,xdata,bad,_=rotate(x,y,ex,ey,i,rc);assert not bad and not xdata>>79
                assert ex==0 # vector certificate only; no universal hardware assertion
    assert ex==0 and ey==e+first
    return x>>3,y,(raw>>64)&32767,first

@lru_cache(None)
def frames():
    return [(raw,rc,*frame(raw,rc)[:2],frame(raw,rc)[3]) for raw in angles() if not frontend(raw)[-1] for rc in range(4)]

def copy_exit(raw,rc):
    x,y,ex,ey,q,edges,bad=frontend(raw);cycles=edges+2
    if bad:return 0,0,1,cycles
    data,_,bad,edges=temporary(x,0,False,ex,rc);assert not bad;cycles+=edges+2
    x,ex=expand(data)
    if q:
        for i in range(15,-1,-1):
            cycles+=1
            if q&(1<<(15-i)):
                x,y,ex,ey,data,bad,edges=rotate(x,y,ex,ey,i,rc);assert not bad and not data>>79;cycles+=edges+2
    assert ex==0
    first=int(bool(q&(1<<(((raw>>64)&32767)-16367))))
    rx,ry,bad=evaluate(x>>3,y,(raw>>64)&32767,first)
    return rx,ry,bad,cycles+3

def copy_cases():
    rows=[];maximum=0;cancel_row=0
    for raw in angles():
        for rc in range(4):
            x,y,bad,cycles=copy_exit(raw,rc)
            if cycles>maximum:maximum=cycles;cancel_row=len(rows)
            rows.append((raw<<177)|(rc<<175)|(x<<95)|(y<<15)|(bad<<14)|cycles)
    return rows,dict(vectors=len(rows),maximum_service_edges=maximum,cancel_row=cancel_row)

def inputs():
    xs={0,1,(1<<62)-1,1<<62,(1<<62)+1,(1<<63)-1,1<<63,(1<<63)+1,(1<<64)-1}
    ys={0,1,(1<<66)-1,1<<66,(1<<66)+1,(1<<67)-1,1<<67,(1<<67)+1,(1<<68)-1}
    for x in sorted(xs):
        for y in sorted(ys):
            for e in [0,1,16367,16382,32765,32766,32767]:
                for first in [0,1]:yield x,y,e,first
    for raw,rc,x,y,first in frames():yield x,y,(raw>>64)&32767,first
    rng=random.Random(0x8087F1A)
    for _ in range(512):yield rng.getrandbits(64),rng.getrandbits(68),rng.randrange(32768),rng.randrange(2)

def cases_and_certificate():
    rows=[];accepted=0
    for x,y,e,first in inputs():
        rx,ry,bad=evaluate(x,y,e,first);accepted+=not bad
        row=x
        for v,w in [(y,68),(e,15),(first,1),(rx,80),(ry,80),(bad,1)]:row=(row<<w)|v
        rows.append(row)
    profiles=[]
    for rc in range(4):
        worst=Fraction(0);compared=first_taken=0
        for raw,mode,x,y,first in frames():
            if mode!=rc:continue
            rx,ry,bad=evaluate(x,y,(raw>>64)&32767,first);assert not bad
            # X's physical internal anchor is 1; assigned external anchor is 0.
            xi=Fraction(x,1<<62)
            assert decode_extended(rx)*2==xi
            # All possible tails stay within one copied 64-bit bin, at half scale.
            ulp=Fraction(2)**(((ry>>64)&32767)-16383-63)
            for value in witnesses(y):
                internal=value*Fraction(2)**(((raw>>64)&32767)-16383+first+1-66)
                assert 0<=internal-2*decode_extended(ry)<2*ulp
            lo,hi=tangent_interval(decode_extended(raw));ratio=decode_extended(ry)/decode_extended(rx)
            worst=max(worst,max(abs(ratio-lo),abs(ratio-hi))/lo);compared+=1;first_taken+=first
        profiles.append(dict(x_rc_hypothesis=rc,vectors=compared,first_angle_used=first_taken,
            maximum_relative_error=str(worst),maximum_error_in_2_power_minus64_units=float(worst*(1<<64)),
            below_3_times_2_power_minus64_on_these_vectors=worst<Fraction(3,1<<64)))
    return rows,dict(vectors=len(rows),accepted=accepted,frontend_frames=len(frames()),profiles=profiles,
        source_backed_scale_inference=True,physical_chip_scale_verified=False,original_rounding_profile=False,architectural_FPTAN=False,
        policy='literal fraction field copies; input exponent + first-angle event + Y overflow; earlier X rounding remains an explicit hypothesis')
