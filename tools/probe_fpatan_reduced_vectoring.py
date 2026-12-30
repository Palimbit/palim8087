# SPDX-License-Identifier: GPL-3.0-or-later
"""Explore reduced precision FPATAN using the qualified PC64 vector coordinates."""
import argparse,json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_first_rotation_cuts import operands
from probe_fpatan_pc64_d14_holdout import pair_for_q
from fpatan_reduced_vectoring_reference import J,MASK,vector,candidates,evaluate
SEED=0x8087F320


def croot(n):
    lo,hi=0,1<<66
    while lo<hi:
        m=(lo+hi+1)//2
        if m**3<=n:lo=m
        else:hi=m-1
    return lo


def plan():
    rng=Random(SEED);pairs={}
    for d in range(16):
        for _ in range(48):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==0 else 2*J) if d<15 else rng.randrange(a,2*J)
            for pc in (0,2):pairs[d,a,b,pc]='random'
    for a in (J,J+1,3*J//2,2*J-1):
        for d in (14,15):
            for delta in (0,1,2,3,7,8,16,63,128,1<<10,1<<24,1<<36,1<<39,1<<40):
                for b in (a+delta,a-delta):
                    if J<=b<2*J and (d<15 or b>=a):
                        for pc in (0,2):pairs[d,a,b,pc]='zero-residue-neighbor'
    # Focus the reduced quotient cells on d15 so the final angle grid
    # does not mask a residual change. Inversion is checked afterward.
    for i in range(96):
        q=(rng.randrange(1,1<<26)<<40)+rng.choice((-2,-1,0,1,2));p=operands(q,rng)
        if p is not None and vector(*p,15)[0]==q:pairs[15,*p,0]='PC24-cell-cut'
    found=0
    for _ in range(24000):
        k=rng.randrange(1,174763);q0=croot(3*k*(1<<179))
        for q in (q0-1,q0,q0+1,q0+2):
            v=candidates(q,(15,),2)
            if len(set(v.values()))==1:continue
            p=operands(q,rng)
            if p is not None and vector(*p,15)[0]==q and (15,*p,2) not in pairs:
                pairs[15,*p,2]='PC53-correction-cut';found+=1
                if found>=128:break
        if found>=128:break
    assert found>=64,found
    for i,((d,a,b,pc),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        q,path,_=vector(a,b,d);v=evaluate(x,y,pc);assert v
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',family=family,rotations=path,raw_q=f'{q:017X}',predictions={k:f'{w:020X}' for k,w in v.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_fixed_vector_reference.py');hashes=source_hashes(sources);fresh=list(plan());frozen=canonical_json(fresh);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    arch=[r for r in json.loads(a.archive.read_bytes())['results'] if r['pc'] in (0,2) and evaluate(int(r['x'],16),int(r['y'],16),r['pc']) is not None]
    ref=load_reference(start=0x72400,segment_gap=256);counts={};results=[]
    for source,items in [('archive',arch),('fresh',fresh)]:
        for i,r in enumerate(items,1):
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y,r['pc']);q,path,_=vector(x&MASK,y&MASK,r['gap']);obs=dict(r,**observe(ref,r)) if source=='fresh' else dict(r);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
            key=f'{source}/pc{r["pc"]}/{r.get("family","archive")}';c=counts.setdefault(key,Counter());c['cases']+=1;c['status']+=good
            for k,w in v.items():c[k]+=good and int(obs['result'],16)==w
            results.append(dict(obs,source=source,raw_q=f'{q:017X}',rotations=path,predictions={k:f'{w:020X}' for k,w in v.items()}))
            if i%512==0:print(source,i,len(items),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-reduced-vectoring-scout-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(json.dumps(counts),flush=True)
if __name__=='__main__':main()
