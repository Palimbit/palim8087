# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen holdout of the first PC64 FPATAN rotation; vary the rounding ties."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_first_rotation_reference import J, MASK, evaluate, coordinates, raw_quotient, residue, result_from_q
from probe_round_c1_boundaries import observe as observe_seeded
SEED=0x8087F319


def plan():
    rng=Random(SEED);pairs={}
    for _ in range(1024):
        a=rng.randrange(J,2*J);b=rng.randrange(a,2*J)
        pairs[a,b]='independent-random'
    for _ in range(256):
        b=rng.randrange(J,2*J)&~((1<<30)-1)
        b+=1<<29
        a=rng.randrange(J,b+1)&~1
        for d,e in product((-1,0,1),range(2)):
            if a+e<=b+d<2*J:pairs[a+e,b+d]='x-tie'
    for b in (2*J-1,2*J-(1<<29),2*J-(1<<30),2*J-(1<<31)):
        for off in range(-8,9):
            a=2*J-(b>>30)+off
            if J<=a<=b:pairs[a,b]='x-carry'
    # Positive residual near fixed-angle carry, random scale and denominator.
    for _ in range(256):
        a=rng.randrange(J,2*J);b=a+(a//(3*(1<<30)))+rng.randrange(-8,9)
        if a<=b<2*J:pairs[a,b]='angle-carry'
    for i,((a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((15-16382,16383,0,rng.randrange(-15000,15001)))
        x,y=normal(anchor,a-J),normal(anchor-15,b-J)
        rc=i%4
        pred=evaluate(x,y);assert pred
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=3,rc=rc,
                   control=f'{0x3ff|rc<<10:04X}',family=family,predicted=f'{pred[0]:020X}',
                   pred_even=f'{evaluate(x,y,True)[0]:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_first_rotation_holdout.py',
             'tools/probe_round_c1_boundaries.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256);counts=Counter();results=[];failures=[]
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);seen=dict(r,**obs);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
        counts[r['family']]+=1;counts['half-up']+=good and obs['result']==r['predicted'];counts['even']+=good and obs['result']==r['pred_even']
        if r['predicted']!=r['pred_even']:
            counts['discriminating-ties']+=1;counts['discriminating-half-up']+=obs['result']==r['predicted'];counts['discriminating-even']+=obs['result']==r['pred_even']
        if not good or obs['result']!=r['predicted']:failures.append(seen)
        results.append(seen)
        if i%512==0:print(i,len(rows),flush=True)
    # Seed incoming C1; verify both masks and the handler contract. Do not
    # make the rounded result depend on architecture RC in this domain.
    rng=Random(SEED+1);seeded=[]
    for rc in range(4):
        choices=[r for r in results if r['rc']==rc and r['result']==r['predicted']]
        for r in rng.sample(choices,8):
            x,y=(int(r[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=rc,
                         prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=32,expected_c1=0)
                obs=observe_seeded(ref,req);ok=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
                counts['seeded']+=1;counts['seeded-matches']+=ok
                if not ok:failures.append(obs)
                seeded.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc64-first-rotation-holdout-v1',passed=not failures,native_capture=False,
                sources_sha256=hashes,seed=SEED,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],
                counts=counts,results=results,seeded=seeded,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(failures),failures[:2],flush=True)

if __name__=='__main__':main()
