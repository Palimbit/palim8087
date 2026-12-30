# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate the final product's raw-low-bit behavior for B<A."""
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

SEED=0x8087f342

def n_at(q,t,ns):
    return ((8*q+t-1)*(q&~((1<<31)-1))*ns)//(8*J*J)

def loss(q,t,n,even):
    den=12*J+n;te=t&~1;off=2*int(bool(t&2));p=8*q+t-int(even)
    num=3*n*p+(off-3*te-12)*den
    return max(0,-((-num)//(24*den)))

def first_n(n,t,ns):
    lo=J;hi=2*J
    while lo<hi:
        q=(lo+hi)//2
        if q<2*J and n_at(q,t,ns)<n:lo=q+1
        else:hi=q
    return lo

def plan():
    rng=Random(SEED)
    for d in range(15,32):
        ns=1<<(63-2*d);found={}
        targets=list(range(ns,4*ns)) if ns<=512 else list(dict.fromkeys(
            [*range(ns,ns+80),*range(4*ns-80,4*ns),*[rng.randrange(ns,4*ns) for _ in range(3000)]]))
        rng.shuffle(targets)
        for n in targets:
            for t in (1,3,5,7):
                lo=first_n(n,t,ns);hi=first_n(n+1,t,ns)-1
                if lo>hi or lo>=2*J:continue
                l0=loss(lo,t,n,False);l1=loss(hi,t,n,False)
                for k in range(l0+1,l1+1):
                    den=12*J+n;te=t&~1;off=2*int(bool(t&2))
                    q=((24*(k-1)-off+3*te+12)*den-3*n*t)//(24*n)+1
                    if not lo<=q<=hi or loss(q,t,n,True)==loss(q,t,n,False):continue
                    if q-loss(q,t,n,False)<J:continue
                    operands=pair(q,t,1,rng)
                    if operands is None:continue
                    a,b=operands;anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J)
                    exp=16382-d;v=exp<<64|q-loss(q,t,n,False);w=exp<<64|q-loss(q,t,n,True)
                    found[a,b]=(x,y,t,n,v,w)
                    if len(found)>=16:break
                if len(found)>=16:break
            if len(found)>=16:break
        for i,(x,y,t,n,v,w) in enumerate(found.values()):
            for rc in (range(4) if i==0 else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,
                    control=f'{0x3ff|rc<<10:04X}',tail=t,square_count=n,full=f'{v:020X}',raw_even=f'{w:020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_shift_product.py','tools/probe_fpatan_pc64_sub33_thresholds.py','verification/fpatan_pc64_general_residue_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True);rows=list(plan());frozen=canonical_json(rows);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x70e00,segment_gap=256)
    counts=defaultdict(Counter);results=[]
    for r in rows:
        seen=dict(r,**observe(ref,r));c=counts[r['gap']];c['cases']+=1
        valid=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
        for name in ('full','raw_even'):c[name]+=valid and seen['result']==seen[name]
        results.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-shift-product-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts={str(k):dict(v) for k,v in sorted(counts.items())},results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['counts'],flush=True)
if __name__=='__main__':main()
