# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate the lower boundary of the common PC64 small-angle residue model."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_general_residue_reference import J,MASK

SEED=0x8087f33d

def candidate(x,y):
    a,b=x&MASK,y&MASK;d=(x>>64)-(y>>64);shift=int(b<a);e=d+shift
    q8=(b<<(66+shift))//a;q,t=divmod(q8,8);coarse=q&~((1<<(30+shift))-1)
    n=(q8*coarse*(1<<(65-2*e)))//(8*J*J);den=12*J+n
    te=t&~1 if shift else t;off=2*int(bool(t&2)) if shift else t&1
    numerator=((8*q+te)*3-off)*den-3*n*q8;den*=3;exp=16383-e
    if numerator<8*J*den:exp-=1;numerator*=2
    result=(numerator+4*den)//(8*den)
    if exp==16383-e and shift:result=min(q,result)
    if result>=2*J:result>>=1;exp+=1
    return (exp<<64)|result

def plan():
    rng=Random(SEED)
    for d in (14,15,16):
        for shift in (0,1):
            pairs={}
            while len(pairs)<64:
                a,b=rng.randrange(J,2*J),rng.randrange(J,2*J)
                if int(b<a)==shift:pairs[a,b]='random'
            for a in (J,J+1,3*J//2,2*J-1):
                for b in (a-2,a-1,a,a+1,a+2,J,J+1,2*J-2,2*J-1):
                    if J<=b<2*J and int(b<a)==shift:pairs[a,b]='edge'
            for i,((a,b),family) in enumerate(sorted(pairs.items())):
                anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
                x,y=normal(anchor,a-J),normal(anchor-d,b-J)
                for rc in (range(4) if family=='edge' and i%7==0 else (i%4,)):
                    yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_rotation_boundary.py','verification/fpatan_pc64_general_residue_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True);rows=list(plan());frozen=canonical_json(rows);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x70800,segment_gap=256);counts=defaultdict(Counter);results=[]
    for r in rows:
        x,y=(int(r[k],16) for k in ('x','y'));v=candidate(x,y);seen=dict(r,**observe(ref,r));g=(r['gap'],int((y&MASK)<(x&MASK)))
        good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==v
        counts[g]['cases']+=1;counts[g]['matches']+=good;results.append(dict(seen,predicted=f'{v:020X}'))
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-rotation-boundary-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,
                plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts={'/'.join(map(str,g)):dict(c) for g,c in sorted(counts.items())},results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['counts'],flush=True)
if __name__=='__main__':main()
