# SPDX-License-Identifier: GPL-3.0-or-later
"""Directed first-overflow control for the already selected d14/d15 domains."""
import argparse,json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_fixed_vector_holdout import trace
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,vector,evaluate,old_rounding
from probe_round_c1_boundaries import observe as observe_seeded
SEED=0x8087F3144

def plan():
    rng=Random(SEED);pairs={};groups=Counter()
    for d,below in ((14,True),(14,False),(15,False)):
        i=d+int(below);bound=2*J>>(2*i+1)
        for _ in range(20000):
            a=2*J-1-rng.randrange(bound);b=rng.randrange(J,a) if below else rng.randrange(a,2*J)
            q,path,first=vector(a,b,d)
            if first is None or first[1]==first[2]:continue
            if groups[d,below,'trace']<16:
                pairs[d,a,b]='overrun-trace';groups[d,below,'trace']+=1
            elif d==14 and below and groups[d,below,'witness']<192:
                x,y=normal(0,a-J),normal(-d,b-J)
                if evaluate(x,y)[0]!=old_rounding(a,b,d):pairs[d,a,b]='old-grid-witness';groups[d,below,'witness']+=1
            if groups[d,below,'trace']==16 and (not below or groups[d,below,'witness']==192):break
        assert groups[d,below,'trace']==16 and (not below or groups[d,below,'witness']==192),groups
    for i,((d,a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        q,path,first=vector(a,b,d);v=evaluate(x,y);assert v
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=path,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}',prior_rounding=f'{old_rounding(a,b,d):020X}',first_overflow=first)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_rotation_overflow.py','tools/probe_fpatan_pc64_fixed_vector_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(sources)
    rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256);counts=Counter();results=[];fails=[]
    for row in rows:
        obs=trace(ref,row) if row['family']=='overrun-trace' else observe(ref,row);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==row['predicted'];k=f'{row["gap"]}/{row["family"]}'
        counts[k]+=1;counts[k+'-matches']+=good
        if row['family']=='overrun-trace':counts['trace-matches']+=obs['trace_matches'];good&=obs['trace_matches']
        if row['family']=='old-grid-witness':counts['witness-new']+=obs['result']==row['predicted'];counts['witness-old']+=obs['result']==row['prior_rounding']
        seen=dict(row,**obs);results.append(seen)
        if not good:fails.append(seen)
    rng=Random(SEED+1);seeded=[]
    for rc in range(4):
        choices=[r for r in results if r['family']=='old-grid-witness' and r['rc']==rc and r['result']==r['predicted']]
        for r in rng.sample(choices,4):
            x,y=(int(r[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=32,expected_c1=0)
                obs=observe_seeded(ref,req);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
                counts['seeded']+=1;counts['seeded-matches']+=good;seeded.append(dict(obs,rotations=r['rotations']))
                if not good:fails.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-pc64-rotation-first-overflow-v1',passed=not fails,native_capture=False,sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=counts,results=results,seeded=seeded,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:3],flush=True)
if __name__=='__main__':main()
