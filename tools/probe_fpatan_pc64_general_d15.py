# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the raw gap15 B<A boundary before the first rotation."""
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
from fpatan_pc64_general_extended_reference import evaluate,J,MASK

SEED=0x8087f340

def plan():
    rng=Random(SEED);pairs={}
    for i in range(64):
        lo=J+i*(J//64);hi=lo+J//64
        for t in range(8):
            for _ in range(16):
                p=pair(rng.randrange(lo,hi),t,1,rng)
                if p is not None:pairs[p]='stratified';break
            else:raise AssertionError((i,t))
    for a in (J+1,5*J//4,3*J//2,2*J-1):
        for k in (1,2,3,4,8,16,32,128,512,2048,8192,1<<30,1<<35,1<<40):
            for b in (a-k,J+k,J,J+1):
                if J<=b<a:pairs[a,b]='rotation/normalization-edge'
    for i,((a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((15-16382,16383,0,rng.randrange(-15000,15001)))
        x,y=normal(anchor,a-J),normal(anchor-15,b-J)
        for rc in (range(4) if family.endswith('edge') and i%11==0 else (i%4,)):
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=3,rc=rc,
                       control=f'{0x3ff|rc<<10:04X}',family=family)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--boundary',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    prev=json.loads((ROOT/'evidence/fpatan-pc64-gap31-20261206.json').read_bytes());raw=a.boundary.read_bytes()
    assert sha256(raw).hexdigest()==prev['evidence']['rotation-boundary/result.json']['sha256']
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_general_d15.py','tools/probe_round_c1_boundaries.py','tools/probe_fpatan_pc64_sub33_thresholds.py','verification/fpatan_pc64_general_extended_reference.py','verification/fpatan_pc64_general_residue_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True);fresh=list(plan());frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen)
    old=[r for r in json.loads(raw)['results'] if r['gap']==15 and (int(r['y'],16)&MASK)<(int(r['x'],16)&MASK)]
    assert len(old)==82
    ref=load_reference(start=0x70a00,segment_gap=256);counts=Counter();rows=[];fails=[];groups=defaultdict(list)
    for source,items in [('archive',old),('fresh',fresh)]:
        for r in items:
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y);assert v
            seen=r if source=='archive' else dict(r,**observe(ref,r))
            good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==v[0]
            counts[source]+=1;counts[source+'-matches']+=good
            row=dict(seen,source=source,predicted=f'{v[0]:020X}');rows.append(row)
            if not good:fails.append(row)
            if source=='fresh':groups[((int(y)&MASK)<<67)//(int(x)&MASK)&7,r['rc']].append(row)
    seeded=[];rng=Random(SEED+1)
    if not fails:
        for g,choices in sorted(groups.items()):
            r=rng.choice(choices);x,y=(int(r[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=r['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['predicted'],16),flags=32,expected_c1=0)
                obs=observe_seeded(ref,row);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
                seeded.append(obs);counts['seeded']+=1;counts['seeded-matches']+=good
                if not good:fails.append(obs)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-d15-boundary-v1',passed=not fails,native_capture=False,sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],prior_sha256=sha256(raw).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),counts=counts,results=rows,seeded=seeded,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
