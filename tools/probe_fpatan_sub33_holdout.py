# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent holdout for PC24 d24..32 and normalized PC64 d33."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from probe_fpatan_sub33 import pc64_pairs
from fpatan_sub33_reference import evaluate,J,MASK,MIDDLE_CUT,SQUARE_CELL32,SQUARE_PREFIX

SEED=0x8087f334

def plan(seed):
    rng=Random(seed);groups=[]
    for d in range(24,33):
        pairs={}
        for _ in range(100):pairs[rng.randrange(J,2*J),rng.randrange(J,2*J)]='random'
        for i in range(8):
            a=rng.randrange(J,2*J)
            for cell in (1<<25,1<<26,MIDDLE_CUT-1,MIDDLE_CUT,MIDDLE_CUT+1,SQUARE_CELL32,SQUARE_CELL32+1):
                first=(cell*a+(1<<26)-1)>>26
                for b in (first-1,first,first+1):
                    if J<=b<2*J:pairs[a,b]='cell-edge'
        groups.append((d,0,pairs))
    pairs=pc64_pairs(rng,1)
    for i in range(20):
        a=rng.randrange(3*J//2,2*J)
        center=(SQUARE_PREFIX*a+(1<<32)-1)>>32
        for b in range(center-8,center+9):
            if J<=b<a:pairs[a,b]='square-edge'
    groups.append((32,3,pairs))
    for d,pc,pairs in groups:
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            bias=rng.choice((d+1,32766,16383,rng.randrange(d+1,32767)))
            x,y=normal(bias-16383,a-J),normal(bias-d-16383,b-J)
            for rc in (range(4) if i%37==0 else (i%4,)):
                v=evaluate(x,y,pc);assert v
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',family=family,predicted=f'{v[0]:020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_sub33.py','tools/probe_fpatan_sub33_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_sub33_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True)
    fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x6fa20,segment_gap=240);results=[];counts=defaultdict(Counter);failures=[];groups=defaultdict(list)
    scout=json.loads(a.scout.read_bytes())
    archive=[r for r in scout['results'] if evaluate(int(r['x'],16),int(r['y'],16),r['pc']) is not None]
    for source,rows in [('scout',archive),('fresh',fresh)]:
        for i,r in enumerate(rows):
            x,y=(int(r[k],16) for k in ('x','y'));pc=r['pc'];d=r['gap'];aa,bb=x&MASK,y&MASK;v=evaluate(x,y,pc);assert v
            seen=r if source=='scout' else dict(r,**observe(ref,r))
            good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==v[0]
            group=(source,pc,d);c=counts[group];c['cases']+=1;c['matches']+=good
            result=dict(seen,source=source,predicted=f'{v[0]:020X}')
            results.append(result)
            if not good:failures.append(result)
            if source=='fresh':
                if pc==0:
                    q=(bb<<26)//aa;kind=(bb<aa,q>MIDDLE_CUT,q&1,q==1<<25 or q==1<<26)
                    groups[(pc,d in (24,32),r['rc'],kind)].append(result)
                else:
                    groups[(pc,True,r['rc'],((bb<<32)>=SQUARE_PREFIX*aa,((bb<<67)//aa)&7))].append(result)
                if (i+1)%512==0:print(i+1,flush=True)
    seeded=[];rng=Random(SEED+1)
    if not failures:
        # One row in each PC/RC/branch group, including cell normalization.
        for k in sorted(groups):
            r=rng.choice(groups[k]);x,y=(int(r[n],16) for n in ('x','y'));pc=r['pc'];rc=r['rc']
            for pm,iem,seed in product(range(2),repeat=3):
                row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=pc,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['predicted'],16),flags=32,expected_c1=0)
                seen=observe_seeded(ref,row);ok=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800
                c=counts['seeded',pc,r['gap']];c['cases']+=1;c['matches']+=ok;seeded.append(seen)
                if not ok:failures.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-sub33-holdout-v1',passed=not failures,native_capture=False,sources_sha256=hashes,scout_sha256=sha256(a.scout.read_bytes()).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts={'/'.join(map(str,k)):dict(v) for k,v in sorted(counts.items())},results=results,seeded=seeded,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['counts'],len(failures),failures[:3],flush=True)
if __name__=='__main__':main()
