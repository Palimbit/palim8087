# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare quantized square/cubic and quotient controls at PC64 raw gap 33."""
import argparse,json
from fractions import Fraction as F
from collections import Counter
from hashlib import sha256
from itertools import product
from math import isqrt
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,MASK
from tangent_seed_reference import encode

MODES=tuple(product(('floor','nearest','ceil'),('floor','nearest','ceil'),('exact','floor','nearest'),('none','division','always')))

def quant(v,mode):
    q,t=divmod(v.numerator,v.denominator)
    return q+(bool(t) if mode=='ceil' else int(2*t>v.denominator or (2*t==v.denominator and q&1)) if mode=='nearest' else 0)

def plan(seed):
    rng=Random(seed);pairs={}
    for _ in range(220):
        a=rng.randrange(J,2*J);b=rng.randrange(a,2*J);pairs[a,b]='random'
    for i in range(40):
        a=rng.randrange(J,3*J//2)|1; inv=pow(J,-1,a)
        for t in (-8,-3,-1,0,1,3,8):
            b=(inv*(a//2+t))%a+a
            if b<2*J:pairs[a,b]='nearest-midpoint'
        for target in (isqrt(2*a*a),((0xb504f334*a+(1<<31)-1)>>31),3*a//2):
            for b in range(target-4,target+5):
                if a<=b<2*J:pairs[a,b]='square-neighbor'
        for b in (a,a+1,2*J-1):pairs[a,b]='equal/edge'
    for idx,((a,b),family) in enumerate(sorted(pairs.items())):
        exp=rng.choice((33-16382,16383,0,rng.randrange(-8000,8001))); x,y=normal(exp,a-J),normal(exp-33,b-J)
        modes=range(4) if idx%19==0 else (idx%4,)
        for rc in modes:yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=33,control=f'{0x3ff|rc<<10:04X}',rc=rc,family=family)

def choices(a,b):
    ratio=F(b,a); assert a<=b<2*J; qf=ratio*(1<<66); s=ratio*ratio/2
    nearest=encode(ratio/(1<<33),3,0)
    result={'divide':nearest}
    for qm,cm,sm,sticky_mode in MODES:
        label='/'.join((qm,cm,sm,sticky_mode))
        if s<1:result[label]=nearest;continue
        q=quant(qf,qm); ss=s if sm=='exact' else quant(s,sm); correction=ratio*ss*2/3; v=q-quant(correction,cm)
        sticky=sticky_mode=='always' or (sticky_mode=='division' and qf.denominator!=1)
        magnitude=F(v,1<<99)+(F(1,1<<110) if sticky else 0); result[label]=encode(magnitude,3,0)
    return {k:f'{v:020X}' for k,v in result.items()}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True,type=Path);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_gap33.py','verification/fpatan_reduced_short_reference.py'); hashes=source_hashes(sources);out.mkdir(parents=True);fresh=list(plan(0x8087f364)); frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x6ed00,segment_gap=208);count=Counter();results=[];cache={}
    for i,r in enumerate(fresh):
        a,b=(int(r[k],16)&MASK for k in ('x','y')); key=(a,b)
        if key not in cache:cache[key]=choices(a,b)
        pred=cache[key]; obs=observe(ref,r); assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
        count['cases']+=1;count['C1-set']+=bool(int(obs['sw'],16)&0x200)
        for name,word in pred.items():count[name]+=obs['result']==word
        results.append(dict(r,**obs,predicted=pred))
        if (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(sources)==hashes;report=dict(schema='palim8087-fpatan-pc64-gap33-scout-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=count,results=results);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(count.most_common(12)),flush=True)
if __name__=='__main__':main()
