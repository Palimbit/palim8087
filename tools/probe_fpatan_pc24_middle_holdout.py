# SPDX-License-Identifier: GPL-3.0-or-later
"""Hold out fresh positive PC24 middle-ratio words and seeded exceptions."""
import argparse,json
from collections import Counter,defaultdict
from itertools import product
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_reduced_short_reference import J,MASK

CUT=4*(1<<26)//3
SEED=0x8087a42d

def evaluate(x,y):
    a,b=x&MASK,y&MASK; gap=(x>>64)-(y>>64); shift=b<a; q=(b<<26)//a
    if q>CUT:q&=~1
    return ((16383-gap-shift)<<64)|(q<<(37+shift))


def plan():
    rng=Random(SEED)
    for gap in range(34,64):
        pairs=set()
        for _ in range(10):pairs.add((rng.randrange(J,2*J),rng.randrange(J,2*J)))
        for _ in range(6):
            a=rng.randrange(J,3*J//2); q=rng.choice((CUT-3,CUT-1,CUT,CUT+1,CUT+2,CUT+3,CUT+4,(1<<26)|rng.randrange(1<<26)))
            b0=(q*a+(1<<26)-1)>>26
            for b in (b0-1,b0,b0+1):
                if J<=b<2*J:pairs.add((a,b))
        pairs.update(((J,J),(J+1,J),(J,J+1),(3*J//2,9*J//8),(5*J//4,7*J//4)))
        for i,(a,b) in enumerate(sorted(pairs)):
            bias=(gap+1,32766,rng.randrange(gap+1,32767))[i%3]; x,y=normal(bias-16383,a-J),normal(bias-gap-16383,b-J)
            expected=evaluate(x,y)
            for rc in range(4):yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|rc<<10:04X}',gap=gap,rc=rc,predicted=f'{expected:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output',required=True,type=Path); a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc24_middle_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_short_reference.py'); hashes=source_hashes(sources); out.mkdir(parents=True); fresh=list(plan()); frozen=canonical_json(fresh); (out/'plan.json').write_bytes(frozen); ref=load_reference(start=0x6e000,segment_gap=176); counts=Counter(); failures=[]; results=[]; groups=defaultdict(list)
    for i,r in enumerate(fresh):
        seen=dict(r,**observe(ref,r)); ok=seen['result']==r['predicted'] and seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
        if not ok:failures.append(seen)
        counts['fresh']+=1; counts['fresh-matches']+=ok; results.append(seen)
        x,y=(int(r[k],16) for k in ('x','y')); q=((y&MASK)<<26)//(x&MASK); groups[r['rc'],q<(1<<26),q>CUT,q&1].append(r)
        if (i+1)%512==0:print(i+1,flush=True)
    rng=Random(SEED+1); seeds=[]
    for g in sorted(groups):
        r=rng.choice(groups[g]); x,y=(int(r[k],16) for k in ('x','y'))
        for pm,iem,seed in product(range(2),repeat=3):
            row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=0,rc=r['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=evaluate(x,y),flags=32,expected_c1=0)
            seen=observe_seeded(ref,row); ok=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800
            if not ok:failures.append(seen)
            counts['seeded']+=1;counts['seeded-matches']+=ok;seeds.append(seen)
    assert source_hashes(sources)==hashes; report=dict(schema='palim8087-fpatan-pc24-middle-holdout-v1',passed=not failures,native_capture=False,rtl_changed=False,sources_sha256=hashes,seed=SEED,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,failures=failures,results=results,seeded=seeds); (out/'result.json').write_bytes(canonical_json(report)+b'\n'); print(dict(counts),len(failures),failures[:3],flush=True); assert not failures
if __name__=='__main__':main()
