# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate the additional PC24 FPATAN loss of one quotient cell at raw gap 33."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from math import isqrt
from pathlib import Path
from random import Random
from itertools import product
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_reduced_short_reference import J,MASK

SCALE=1<<26
CUT=4*SCALE//3
SQUARE_CELL=isqrt(2*SCALE*SCALE)
assert SQUARE_CELL==0x5a82799 and SQUARE_CELL&1
SEED=0x8087f333

def variants(a,b):
    q,tail=divmod(b*SCALE,a); shift=b<a
    def pack(v):
        return ((16383-33-shift)<<64)|(v<<(37+shift))
    def trim(v):return v&~1 if v>CUT else v
    return {'previous':pack(trim(q)),
            'square_math':pack(trim(q-int(b*b>=2*a*a))),
            'square_cell':pack(trim(q-int(q>SQUARE_CELL))),
            'square32':pack(trim(q-int((b<<31)//a>=0xb504f334))),
            'residue_only':pack(trim(q-int(b*b>=2*a*a and 8*tail<a))),
            'always_even_borrow':pack(trim(q)-2*int(b*b>=2*a*a))}

def plan(seed):
    rng=Random(seed); pairs={}
    for a,b in ((J,J),(J+1,J),(J,J+1),(2*J-1,2*J-2),(3*J//2,9*J//8),(J,3*J//2)):
        pairs[a,b]='exact/normalization'
    for _ in range(128):pairs[rng.randrange(J,2*J),rng.randrange(J,2*J)]='random'
    for index in range(16):
        a=(J,J+1,J+J//4,3*J//2-1)[index] if index<4 else rng.randrange(J,3*J//2)
        for target in (CUT,SQUARE_CELL):
            for q in range(target-5,target+6):
                # Interior of each fixed quotient cell as well as its two edges.
                for tail in (0,1,7):
                    b0=((8*q+tail)*a+8*SCALE-1)//(8*SCALE)
                    for b in (b0-1,b0,b0+1) if tail==0 else (b0,):
                        if J<=b<2*J:pairs[a,b]='cell-neighbor'
        center=isqrt(2*a*a)
        for b in range(center-3,center+5):
            if J<=b<2*J:pairs[a,b]='square-neighbor'
    for idx,((a,b),family) in enumerate(sorted(pairs.items())):
        bias=(34,32766,rng.randrange(34,32767))[idx%3]; x,y=normal(bias-16383,a-J),normal(bias-33-16383,b-J)
        choices=variants(a,b); assert choices['square_cell']==choices['square_math']
        # All four RC sampled for random/boundary cases; reduce repeated cases around cuts.
        modes=range(4) if family in ('random','exact/normalization') or idx%5==0 else (idx%4,)
        for rc in modes:yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|rc<<10:04X}',gap=33,pc=0,rc=rc,family=family,predicted={k:f'{v:020X}' for k,v in choices.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--vectoring',required=True,type=Path);p.add_argument('--scout',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc24_gap33.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources);out.mkdir(parents=True)
    fresh=list(plan(SEED)); frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x6e800,segment_gap=192); results=[]; counts=defaultdict(Counter); failures=[]; groups=defaultdict(list)
    archives=[]
    for file in (a.vectoring,a.scout):
        for r in json.loads(file.read_bytes())['results']:
            if r['gap']!=33 or int(r['control'],16)>>8&3:continue
            x,y=(int(r[k],16) for k in ('x','y')); archives.append(dict(r,predicted={k:f'{v:020X}' for k,v in variants(x&MASK,y&MASK).items()}))
    for label,rows in [('archive',archives),('fresh',fresh)]:
        for i,r in enumerate(rows):
            seen=r if label=='archive' else dict(r,**observe(ref,r)); c=counts[label];c['cases']+=1; valid=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
            for name,word in r['predicted'].items():c[name]+=valid and seen['result']==word
            if not valid or seen['result']!=r['predicted']['square_cell']:failures.append(dict(seen,source=label))
            if label=='fresh':
                x,y=(int(r[k],16) for k in ('x','y'));q=((y&MASK)*SCALE)//(x&MASK);groups[r['rc'],q<SCALE,q>CUT,q>SQUARE_CELL,q&1].append(r)
            results.append(dict(seen,source=label))
            if label=='fresh' and (i+1)%512==0:print(i+1,flush=True)
    rng=Random(SEED+1); seeded=[]
    if not failures:
        for group in sorted(groups):
            row=rng.choice(groups[group]);x,y=(int(row[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                r=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=0,rc=row['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(row['predicted']['square_cell'],16),flags=32,expected_c1=0); seen=observe_seeded(ref,r);ok=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800
                counts['seeded']['cases']+=1;counts['seeded']['matches']+=ok;seeded.append(seen)
                if not ok:failures.append(seen)
    assert source_hashes(sources)==hashes;report=dict(schema='palim8087-fpatan-pc24-gap33-v1',passed=not failures,original_chip_tested=False,sources_sha256=hashes,inputs_sha256={'vectoring':sha256(a.vectoring.read_bytes()).hexdigest(),'scout':sha256(a.scout.read_bytes()).hexdigest()},plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],seed=SEED,counts=counts,failures=failures,results=results,seeded=seeded);(out/'result.json').write_bytes(canonical_json(report)+b'\n'); print({k:dict(v) for k,v in counts.items()},len(failures),failures[:3],flush=True)
if __name__=='__main__':main()
