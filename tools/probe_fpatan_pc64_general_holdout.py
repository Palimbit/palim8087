# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent PC64 Padé residue holdout at every raw gap 16..30."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_sub33_thresholds import pair
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_pc64_general_residue_reference import components,evaluate,J,MASK

SEED=0x8087f33c

def plan(seed):
    rng=Random(seed)
    for d in range(16,31):
        pairs={}
        for shift in (0,1):
            # Same number of pairs in each raw-normalization and tail class
            # in eight intervals of the normalized quotient.
            for k in range(8):
                lo=J+k*(J//8);hi=lo+J//8
                for t in range(8):
                    for _ in range(16):
                        p=pair(rng.randrange(lo,hi),t,shift,rng)
                        if p is not None:pairs[p]='stratified';break
                    else:raise AssertionError((d,shift,k,t))
            # Choose square-count changes in the exact candidate formula.
            # A distinct denominator and tail at each neighbor.
            ns=1<<(65-2*(d+shift))
            for i in range(6):
                n=rng.randrange(ns+1,4*ns);t=rng.randrange(8)
                lo=J;hi=2*J-1
                while lo<hi:
                    q=(lo+hi)//2;coarse=q&~((1<<(30+shift))-1)
                    if (8*q+t)*coarse*ns>=n*8*J*J:hi=q
                    else:lo=q+1
                for q in (lo-1,lo,lo+1):
                    if J<=q<2*J:
                        p=pair(q,t,shift,rng)
                        if p is not None:pairs[p]='square-cut'
            for a in (J,5*J//4,2*J-1):
                for b in (a-1,a,a+1,J,2*J-1):
                    if J<=b<2*J and int(b<a)==shift:pairs[a,b]='normalization'
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
            x,y=normal(anchor,a-J),normal(anchor-d,b-J)
            for rc in (range(4) if family=='normalization' else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,
                           control=f'{0x3ff|rc<<10:04X}',family=family)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    raw=a.scout.read_bytes();old=json.loads(raw);assert len(old['results'])==12045 and not old['failures']
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_general_holdout.py','tools/probe_round_c1_boundaries.py','tools/probe_fpatan_pc64_sub33_thresholds.py','verification/fpatan_pc64_general_residue_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True)
    fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x70600,segment_gap=256);counts=defaultdict(Counter);rows=[];fails=[];groups=defaultdict(list)
    for i,r in enumerate(fresh):
        x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y);assert v
        seen=dict(r,**observe(ref,r));aa,bb=x&MASK,y&MASK
        good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==v[0]
        c=counts[r['gap'],int(bb<aa)];c['cases']+=1;c['matches']+=good
        row=dict(seen,predicted=f'{v[0]:020X}');rows.append(row)
        if not good:fails.append(row)
        groups[r['gap'],int(bb<aa),r['rc']].append(row)
        if (i+1)%512==0:print(i+1,flush=True)
    rng=Random(SEED+1);seeded=[]
    if not fails:
        for g,choices in sorted(groups.items()):
            r=rng.choice(choices);x,y=(int(r[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=r['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['predicted'],16),flags=32,expected_c1=0)
                seen=observe_seeded(ref,row);good=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800
                seeded.append(seen)
                if not good:fails.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-general-holdout-v1',passed=not fails,native_capture=False,rtl_changed=False,seed=SEED,scout_sha256=sha256(raw).hexdigest(),sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts={'/'.join(map(str,k)):dict(v) for k,v in sorted(counts.items())},cases=len(rows),seeded_cases=len(seeded),results=rows,seeded=seeded,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print('fresh',len(rows),'seeded',len(seeded),'failures',len(fails),flush=True)
if __name__=='__main__':main()
