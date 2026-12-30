# SPDX-License-Identifier: GPL-3.0-or-later
"""Learn a signed log coefficient, then test it with undisclosed multipliers."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reference import ln2_words
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_rounding_order import coefficient_cell, intersection, inverse, on_grid, round_grid
from tangent_seed_reference import encode


def precision64(value):
    step=Fraction(2)**(exponent_of(value)-63)
    return round(value/step)*step


def scale_profile(word):
    """Test one final chop after scaling by the mathematical ROM factor."""
    lo,hi=ln2_words()
    base=precision64(3*Fraction(1<<193,lo+hi))
    low,high,li,ui=inverse(word,67,'down')
    preimage=(low/base,high/base,li,ui)
    return {f'preproduct_pc{p}':on_grid(preimage,p) for p in (60,64,66,67)}


def make_row(name,x,y,rc):
    return dict(operation=name,x=f'{x:020X}',y=f'{y:020X}',control=f'{0x2ff|rc<<10:04X}')


def normal_state(obs):
    return obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--output',required=True,type=Path)
    args=ap.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        ap.error('new output below build required')
    sources=(*SOURCE_FILES,'tools/probe_log_signed_holdout.py','tools/probe_log_exponent58.py',
             'tools/probe_log_rounding_order.py','tools/probe_log_intermediate_coefficient.py')
    hashes=source_hashes(sources)
    rng=Random(0x8087_67F2)
    reference=load_reference(start=0x61900,segment_gap=80)
    totals=Counter()
    learned,held,subjects=[],[],[]
    for exponent,negative,variant in product((-67,-60,-59,-58,-56,-52,-45,-38,-32),range(2),range(3)):
        raw=rng.randrange(1,J)
        if variant==1 and exponent>=-63:
            raw=(raw>>-exponent)<<-exponent
        elif variant==2:
            raw=(1<<62)+rng.randrange(-31,32)
        m=Fraction(J+raw,J)
        offset,x,alternate=operands(exponent,m,negative)
        lo,hi=sorted(abs(s) for s in log2_bounds(offset,offset=True))
        scale=1<<-exponent
        estimate=(lo+hi)*scale/2
        quantum=Fraction(2)**(exponent_of(estimate)-63)
        collected=[(estimate-1024*quantum,estimate+1024*quantum,True,True)]
        for i in range(21):
            c=intersection(collected)
            if c is None:
                break
            rc=i%4
            y=normal((-5,0,41)[i%3],next_multiplier((c[0]+c[1])/2,rng,rc)-J,(i//3)%2)
            req=make_row('fyl2xp1',x,y,rc)
            obs=observe(reference,req)
            assert normal_state(obs)
            a,b,li,ui=coefficient_cell(int(obs['result'],16),y,2,rc,None)
            collected.append((a*scale,b*scale,li,ui))
            learned.append(dict(req,**obs))
        final_interval=intersection(collected)
        totals['subjects']+=1
        subject=dict(exponent=exponent,negative=bool(negative),x=f'{x:020X}')
        if final_interval is None:
            totals['incompatible']+=1
            subjects.append(subject)
            continue
        a,b=round_grid(*final_interval,67)
        if a!=b:
            totals['not_unique67']+=1
            subjects.append(subject)
            continue
        coeff=a
        totals['unique67']+=1
        candidates=scale_profile(coeff)
        for name,value in candidates.items():
            totals[name]+=value
        subject.update(coefficient=str(coeff),scale_hypotheses=candidates)
        for rc,sign,side in product(range(4),range(2),(-1,1)):
            mantissa=next_multiplier(coeff,rng,magnitude_rc(sign^negative,rc))+side
            y=normal((-197,273)[side==1],mantissa-J,sign)
            magnitude=coeff*abs(decode_extended(y))/scale
            expected=(sign^negative)<<79 | encode(magnitude,2,magnitude_rc(sign^negative,rc))
            equivalent=[('fyl2xp1',x)]
            if alternate is not None:
                equivalent.append(('fyl2x',alternate))
            replies=[]
            for name,arg in equivalent:
                req=make_row(name,arg,y,rc)
                obs=observe(reference,req)
                matched=normal_state(obs) and int(obs['result'],16)==expected
                totals['holdout_observations']+=1
                totals['holdout_matches']+=matched
                held.append(dict(req,**obs,predicted=f'{expected:020X}',matches=matched))
                replies.append(obs)
            totals['holdout_equivalent_pairs']+=len(replies)==2
            totals['holdout_equivalent_differences']+=len(replies)==2 and replies[0]!=replies[-1]
        subjects.append(subject)
        if totals['subjects']%12==0:
            print(totals['subjects'],flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-log-signed-holdout-v1',native_capture=False,sources_sha256=hashes,
                linked_image_sha256=reference[1]['derived_image_sha256'],totals=totals,
                subjects=subjects,training=learned,holdout=held)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(totals),flush=True)


if __name__=='__main__':
    main()
