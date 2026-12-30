# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent scout of raw gap14 after the first rotation is qualified."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_d14_vectoring_reference import J,MASK,vector,evaluate
SEED=0x8087F314

def plan():
    rng=Random(SEED);pairs={}
    for _ in range(384):
        a=rng.randrange(J+1,2*J);b=rng.randrange(J,a);pairs[a,b]='i15'
        a=rng.randrange(J,2*J);b=rng.randrange(a,2*J);pairs[a,b]='i14'
    for _ in range(64):
        a=rng.randrange(J,4*J//3);b0=(3*a*(1<<28))//((1<<29)-1)
        for d in range(-5,6):
            if a<=b0+d<2*J:pairs[a,b0+d]='second-rotation-cut'
    for a in (J,J+1,3*J//2,2*J-1):
        for d in range(-8,9):
            if J<=a+d<2*J:pairs[a,a+d]='first-rotation-cut'
        for b in (J,J+1,2*J-2,2*J-1):pairs[a,b]='extreme'
    for i,((a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((14-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-14,b-J);rc=i%4
        _,rotations=vector(a,b)
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=14,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=rotations,predicted=f'{evaluate(x,y)[0]:020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_pc64_d14_vectoring.py','verification/fpatan_pc64_d14_vectoring_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(paths)
    fresh=list(plan());frozen=canonical_json(fresh);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    arch=[r for r in json.loads(a.archive.read_bytes())['results'] if r['gap']==14];assert len(arch)==168
    ref=load_reference(start=0x71800,segment_gap=256);counts=Counter();results=[];fails=[]
    for source,rs in [('archive',arch),('fresh',fresh)]:
        for i,r in enumerate(rs,1):
            x,y=(int(r[k],16) for k in ('x','y'));pred=evaluate(x,y);assert pred
            seen=dict(r,**observe(ref,r)) if source=='fresh' else dict(r)
            rotations=vector(x&MASK,y&MASK)[1];key=source+'/'+','.join(map(str,rotations));good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==pred[0]
            counts[key]+=1;counts[key+'-matches']+=good;row=dict(seen,source=source,rotations=rotations,predicted=f'{pred[0]:020X}');results.append(row)
            if not good:fails.append(row)
            if i%512==0:print(source,i,len(rs),flush=True)
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-fpatan-pc64-d14-scout-v1',passed=not fails,native_capture=False,rtl_enabled=False,sources_sha256=hashes,archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=counts,results=results,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
