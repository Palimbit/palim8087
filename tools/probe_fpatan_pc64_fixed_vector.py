# SPDX-License-Identifier: GPL-3.0-or-later
"""Explore the remaining PC64 vectoring bands with a single fixed-grid model."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_fixed_vector_reference import J,MASK,vector,evaluate
from fpatan_pc64_d14_vectoring_reference import evaluate as d14
SEED=0x8087F3130


def tangent(indices):
    t=Fraction(0)
    for i in indices:
        s=Fraction(1,1<<i);t=(t+s)/(1-t*s)
    return t


def plan():
    rng=Random(SEED)
    for d in range(14):
        pairs={}
        for _ in range(128):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==0 else 2*J);pairs[a,b]='random'
        for a in (J,J+1,3*J//2,2*J-1):
            for b in (J,J+1,a-1,a,a+1,2*J-2,2*J-1):
                if J<=b<2*J and (d or b<a):pairs[a,b]='edge'
        for i0 in {max(1,d),d+1}:
            for indices in ((i0,), (i0,min(15,i0+1)), (i0,15), (i0,min(14,i0+1),15)):
                if len(set(indices))!=len(indices):continue
                t=tangent(indices)*2**d
                if not (Fraction(1,2)<=t<2 and (d or t<1)):continue
                for _ in range(3):
                    lo=max(J,(J*t.denominator+t.numerator-1)//t.numerator);hi=min(2*J-1,((2*J-1)*t.denominator)//t.numerator)
                    if lo>hi:continue
                    a=rng.randrange(lo,hi+1);b0=(t.numerator*a)//t.denominator
                    for delta in (-2,-1,0,1,2):
                        b=b0+delta
                        if J<=b<2*J and (d or b<a):pairs[a,b]='rotation-cut'
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
            q,steps=vector(a,b,d);v=evaluate(x,y);assert v
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=steps,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--d14-capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_fixed_vector.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_d14_vectoring_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(sources)
    previous=json.loads(a.d14_capture.read_bytes())['results'];assert all(evaluate(int(r['x'],16),int(r['y'],16))==d14(int(r['x'],16),int(r['y'],16)) for r in previous)
    old=[r for r in json.loads(a.archive.read_bytes())['results'] if r['pc']==3 and r['gap']<14];fresh=list(plan());frozen=canonical_json(fresh);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71c00,segment_gap=256);counts=Counter();results=[];fails=[]
    for source,items in [('archive',old),('fresh',fresh)]:
        for i,r in enumerate(items,1):
            x,y=(int(r[k],16) for k in ('x','y'));p=evaluate(x,y)
            if p is None:continue
            obs=dict(r,**observe(ref,r)) if source=='fresh' else dict(r);key=f'{source}/{r["gap"]}';good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and int(obs['result'],16)==p[0]
            counts[key]+=1;counts[key+'-matches']+=good;obs.update(source=source,predicted=f'{p[0]:020X}',rotations=vector(x&MASK,y&MASK,r['gap'])[1]);results.append(obs)
            if not good:fails.append(obs)
            if i%512==0:print(source,i,len(items),flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-pc64-fixed-vector-scout-v1',passed=not fails,native_capture=False,rtl_enabled=False,sources_sha256=hashes,d14_equivalences=len(previous),archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),seed=SEED,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
