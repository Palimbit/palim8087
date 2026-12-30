# SPDX-License-Identifier: GPL-3.0-or-later
"""Conservative chain plus independent exact trajectory certificates."""
from fractions import Fraction
from cordic_rotate_step_reference import evaluate as rotate
from grs_shift_reference import witnesses,encode
from tangent_frontend_reference import inputs as angles,evaluate as frontend

def evaluate(x,y,ex,ey,q):
    if not q:return x,y,ex,ey,0,0
    cycles=0
    for index in range(15,-1,-1):
        cycles+=1
        if q&(1<<(15-index)):
            x,y,ex,ey,negative,bad,edges=rotate(x,y,ex,ey,index);cycles+=edges+2
            if negative or bad:return 0,0,0,0,1,cycles
    return x,y,ex,ey,0,cycles

def inputs():
    for q in range(65536):yield 1<<66,0,0,0,q,False
    for raw in angles():
        x,y,ex,ey,q,_,bad=frontend(raw)
        if not bad:yield x,y,ex,ey,q,True
    for q in [0,1,0x8000,0xffff,0x5555,0xaaaa]:
        for x,y in [(0,0),(1,1),(2,3),(3,2),(1<<66,1<<67),((1<<68)-2,1<<66)]:yield x,y,0,-16,q,False

def cases_and_certificate():
    # Exhaust all masks mathematically. RTL exercises basis, every pair,
    # consecutive blocks, a stratified mask sample, and every frontend input.
    masks=set(range(0,65536,64))|{0,0xffff,0x5555,0xaaaa}
    for i in range(16):
        masks.add(1<<i)
        for j in range(i):masks.add((1<<i)|(1<<j))
        for width in range(1,17-i):masks.add(((1<<width)-1)<<i)
    rows=[];accepted=0;rejected=0;checks=0;front_ok=0;front_bad=0;max_cycles=0;examples=[]
    mathematical_vectors=0;rtl_accepted=0;rtl_rejected=0;front_copy=0;front_rotated_ok=0
    for x,y,ex,ey,q,front in inputs():
        mathematical_vectors+=1
        rx,ry,ox,oy,bad,cycles=evaluate(x,y,ex,ey,q);max_cycles=max(max_cycles,cycles)
        if bad:
            rejected+=1;front_bad+=front
        else:
            accepted+=1;front_ok+=front
            front_copy+=bool(front and q==0);front_rotated_ok+=bool(front and q!=0)
            for a in witnesses(x):
                for b in witnesses(y):
                    vx=a*Fraction(2)**ex;vy=b*Fraction(2)**ey
                    for i in range(15,-1,-1):
                        if q&(1<<(15-i)):vx,vy=vx-vy/Fraction(1<<i),vy+vx/Fraction(1<<i)
                    assert vx>=0 and vy>=0
                    assert (encode(vx/Fraction(2)**ox),encode(vy/Fraction(2)**oy))==(rx,ry)
                    checks+=1
            if q.bit_count()>=4 and len(examples)<8:examples.append(dict(decisions=f'{q:04x}',x=f'{rx:017x}',y=f'{ry:017x}',x_anchor=ox,y_anchor=oy))
        if not front and x==1<<66 and y==0 and ex==ey==0 and q not in masks:continue
        rtl_rejected+=bad;rtl_accepted+=not bad;row=x
        for value,width in [(y,68),(ex&((1<<18)-1),18),(ey&((1<<18)-1),18),(q,16),
            (rx,68),(ry,68),(ox&((1<<18)-1),18),(oy&((1<<18)-1),18),(bad,1),(cycles,13)]:row=(row<<width)|value
        rows.append(row)
    return rows,dict(vectors=len(rows),mathematical_vectors=mathematical_vectors,mathematical_accepted=accepted,
        mathematical_rejected=rejected,rtl_accepted=rtl_accepted,rtl_rejected=rtl_rejected,exact_trajectory_witnesses=checks,
        frontend_accepted=front_ok,frontend_rejected=front_bad,maximum_service_edges=max_cycles,accepted_chain_examples=examples,
        frontend_copy_only=front_copy,frontend_rotated_accepted=front_rotated_ok,
        rtl_mask_policy='basis, all pairs, consecutive blocks, stride64 and special masks; all frontend inputs retained',
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,
        limitation='Positive coordinates only; conservative rejection; no original intermediate register/rounding policy')
