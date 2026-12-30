# SPDX-License-Identifier: GPL-3.0-or-later
"""Explicit uniform-RC 64-bit X stores; mathematical hypothesis, not chip policy."""
from fractions import Fraction
from temporary64_reference import evaluate as temporary
from grs_shift_reference import evaluate as shift
from grs_add_reference import evaluate as add
from tangent_frontend_reference import inputs as angles,evaluate as frontend
from load_reference import decode_extended
from tangent_reference import tangent_interval

def expand(data):return (data&((1<<64)-1))<<3,((data>>64)&32767)-16383

def rotate(x,y,ex,ey,i,rc):
    ox,oy=max(ex,ey-i),max(ey,ex-i);cycles=0;aligned=[]
    for word,distance in zip([x,y,y,x],[ox-ex,ox-ey+i,oy-ey,oy-ex+i]):
        value,edges,bad=shift(word,False,min(67,distance));assert not bad
        aligned.append(value);cycles+=edges+2
        if len(aligned)==2:
            data,_,bad,edges=temporary(*aligned,True,ox,rc);cycles+=edges+2
            if bad:return 0,0,ox,oy,0,1,cycles
            rx,ox=expand(data)
    ry,negative,bad,edges=add(*aligned[2:],False);cycles+=edges+2;assert not negative
    return rx,ry,ox,oy,data,bad,cycles

def evaluate(raw,rc):
    x,y,ex,ey,q,front_cycles,bad=frontend(raw);cycles=front_cycles+2
    if bad:return 0,0,1,cycles
    xdata,_,bad,edges=temporary(x,0,False,ex,rc);cycles+=edges+2
    if bad:return 0,0,1,cycles
    x,ex=expand(xdata)
    if q:
        for i in range(15,-1,-1):
            cycles+=1
            if q&(1<<(15-i)):
                x,y,ex,ey,xdata,bad,edges=rotate(x,y,ex,ey,i,rc);cycles+=edges+2
                if bad or xdata>>79:return 0,0,1,cycles
    ydata,_,bad,edges=temporary(y,0,False,ey,rc);cycles+=edges+2
    return (0,0,1,cycles) if bad else (xdata,ydata,0,cycles)

def certificate():
    profiles=[]
    for rc in range(4):
        accepted=failed=0;worst=Fraction(0);worst_raw=None
        for raw in angles():
            if frontend(raw)[-1]:continue
            x,y,bad,_=evaluate(raw,rc)
            if bad:failed+=1;continue
            accepted+=1;lo,hi=tangent_interval(decode_extended(raw));ratio=decode_extended(y)/decode_extended(x)
            error=max(abs(ratio-lo),abs(ratio-hi))/lo
            if error>worst:worst=error;worst_raw=raw
        profiles.append(dict(rc=rc,accepted=accepted,rejected=failed,maximum_relative_error=str(worst),
            maximum_error_in_2_power_minus64_units=float(worst*(1<<64)),worst_angle=f'{worst_raw:020x}' if worst_raw is not None else None,
            all_vectors_below_3_times_2_power_minus64=worst<Fraction(3,1<<64)))
    return dict(profiles=profiles,original_chip_profile=False,architectural_FPTAN=False,
        policy='same explicit RC for initial X store, each rotated X store and final Y store; maximal anchors; earlier frontend RNE64 residual unchanged',
        limitation='No selection of original transfer controls, constants, PC/RC influence, flags or timing')

def cases_and_certificate():
    rows=[];maximum=0;cancel_row=0
    for raw in angles():
        for rc in range(4):
            x,y,bad,cycles=evaluate(raw,rc)
            if cycles>maximum:maximum=cycles;cancel_row=len(rows)
            rows.append((raw<<177)|(rc<<175)|(x<<95)|(y<<15)|(bad<<14)|cycles)
    cert=certificate();cert.update(vectors=len(rows),maximum_service_edges=maximum,cancel_row=cancel_row)
    return rows,cert
