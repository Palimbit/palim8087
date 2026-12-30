# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate normalized versus raw-even square multiplicand for B<A."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_sub33_thresholds import pair
from fpatan_pc64_general_residue_reference import J,MASK

SEED=0x8087f341

def model(x,y,even):
    a,b=x&MASK,y&MASK;d=(x>>64)-(y>>64);assert b<a
    q8=(b<<67)//a;q,t=divmod(q8,8);coarse=q&~((1<<31)-1);ns=1<<(63-2*d)
    n=((q8&~1 if even else q8)*coarse*ns)//(8*J*J)
    den=12*J+n;te=t&~1;off=2*int(bool(t&2))
    num=((8*q+te)*3-off)*den-3*n*q8;den*=3;exp=16382-d
    if num<8*J*den:exp-=1;num*=2
    v=(num+4*den)//(8*den)
    if exp==16382-d:v=min(q,v)
    if v>=2*J:v>>=1;exp+=1
    return exp<<64|v

def plan():
    rng=Random(SEED)
    for d in range(15,32):
        ns=1<<(63-2*d);m=8*J*J;found={};attempts=0
        # Random targets plus endpoint cells, or exhaustive n for small scales.
        targets=list(range(ns+1,4*ns)) if ns<=512 else list(dict.fromkeys(
            [*range(ns+1,ns+80),*range(4*ns-80,4*ns),*[rng.randrange(ns+1,4*ns) for _ in range(2500)]]))
        rng.shuffle(targets)
        for n in targets:
            for t in (1,3,5,7):
                lo=J;hi=2*J-1
                while lo<hi:
                    q=(lo+hi)//2;coarse=q&~((1<<31)-1)
                    if (8*q+t)*coarse*ns>=n*m:hi=q
                    else:lo=q+1
                q=lo;coarse=q&~((1<<31)-1)
                if not (8*q+t-1)*coarse*ns<n*m<=(8*q+t)*coarse*ns:continue
                attempts+=1
                operands=pair(q,t,1,rng)
                if operands is None:continue
                a,b=operands;anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
                x,y=normal(anchor,a-J),normal(anchor-d,b-J);v,w=model(x,y,False),model(x,y,True)
                if v!=w:found[a,b]=(x,y,t,n,v,w)
                if len(found)>=20:break
            if len(found)>=20:break
        if d==15:
            a,b=2*J-1,2*J-1-(1<<30);x,y=normal(0,a-J),normal(-15,b-J)
            found[a,b]=(x,y,7,None,model(x,y,False),model(x,y,True))
        for i,(x,y,t,n,v,w) in enumerate(found.values()):
            for rc in (range(4) if i==0 else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,
                    control=f'{0x3ff|rc<<10:04X}',tail=t,square_cut=n,full=f'{v:020X}',raw_even=f'{w:020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_shift_square.py','tools/probe_fpatan_pc64_sub33_thresholds.py','verification/fpatan_pc64_general_residue_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True);rows=list(plan());frozen=canonical_json(rows);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x70c00,segment_gap=256)
    counts=defaultdict(Counter);results=[]
    for r in rows:
        seen=dict(r,**observe(ref,r));c=counts[r['gap']];c['cases']+=1
        valid=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
        for name in ('full','raw_even'):c[name]+=valid and seen['result']==seen[name]
        results.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-shift-square-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts={str(k):dict(v) for k,v in sorted(counts.items())},results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['counts'],flush=True)
if __name__=='__main__':main()
