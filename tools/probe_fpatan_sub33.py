# SPDX-License-Identifier: GPL-3.0-or-later
"""Scout E8087 1.3 PC24 and PC64 FPATAN below the raw gap-33 guard."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from math import isqrt
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,MASK

CUT=0xb504f334
CELL=0x5555555
SEED=0x8087f332

def pc24(a,b,d):
    q=(b<<26)//a
    # The square path is enabled at the normalized exponent threshold.
    active=(b<<(31+33-d))>=CUT*a
    w=q-int(active)
    if w>CELL:w&=~1
    return ((16383-d-int(b<a))<<64)|(w<<(37+int(b<a)))

def pc64_normalized33(a,b,d):
    shift=b<a
    assert d+shift==33
    q,t=divmod(b<<(63+shift),a)
    active=(b<<(31+shift))>=CUT*a
    inc=4*t>=3*a if active else 2*t>a or (2*t==a and q&1)
    return ((16383-d-shift)<<64)|(q+int(inc))

def pc24_pairs(rng,d):
    p={}
    for _ in range(96):p[rng.randrange(J,2*J),rng.randrange(J,2*J)]='random'
    for a in (J,J+1,5*J//4,3*J//2,2*J-1):
        for b in (a-2,a-1,a,a+1,a+2,J,J+1,2*J-2,2*J-1):
            if J<=b<2*J:p[a,b]='normalization/edge'
        for q in (CELL-2,CELL-1,CELL,CELL+1,CELL+2,1<<26,
                  ((CUT>>5)>>(33-d))):
            b0=(q*a+(1<<26)-1)>>26
            for b in (b0-1,b0,b0+1):
                if J<=b<2*J:p[a,b]='quotient-edge'
        for b0 in [((CUT*a+(1<<(31+33-d))-1)>>(31+33-d)),isqrt(2*a*a)>>(33-d)]:
            for b in range(b0-3,b0+4):
                if J<=b<2*J:p[a,b]='square-edge'
    return p

def pc64_pairs(rng,shift):
    p={}
    # 64 normalized ratio bins, each populated across parity and all eight GRS octants.
    for lo in range(64,128):
        hi=lo+1
        bins=defaultdict(list)
        for _ in range(10000):
            if len(bins)==16:break
            if shift:
                amin=max(J,(128*J+lo-1)//lo)
                if amin>=2*J:amin=max(J,(128*J+hi-1)//hi)
                a=rng.randrange(amin,2*J)
            else:a=rng.randrange(J,min(2*J,128*J//lo+1))
            scale=64<<shift
            low=max(J,(lo*a+scale-1)//scale);high=min(2*J-1,((hi*a-1)//scale))
            if low>high:continue
            b=rng.randrange(low,high+1)
            if (b<a)!=shift:continue
            tail=(b<<(66+shift))//a&15
            if not bins[tail]:bins[tail].append((a,b));p[a,b]=f'bin-{lo}-tail-{tail}'
        assert len(bins)==16,(lo,shift,sorted(bins))
    for a in (J,J+1,5*J//4,3*J//2,2*J-2,2*J-1):
        for b in (a-2,a-1,a,a+1,a+2,J,J+1,2*J-2,2*J-1):
            if J<=b<2*J and (b<a)==shift:p[a,b]='normalization/edge'
    return p

def plan(seed):
    rng=Random(seed)
    groups=[(d,0,pc24_pairs(rng,d)) for d in range(24,33)]
    groups+=[(d,3,pc64_pairs(rng,shift)) for d in (31,32) for shift in (0,1)]
    for d,pc,pairs in groups:
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            bias=rng.choice((d+1,32766,16383,rng.randrange(d+1,32767)))
            x,y=normal(bias-16383,a-J),normal(bias-d-16383,b-J)
            for rc in (range(4) if i%37==0 or family=='normalization/edge' else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',family=family)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('vectoring','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_sub33.py','verification/fpatan_reduced_short_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True)
    fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen)
    reference=load_reference(start=0x6f800,segment_gap=256);results=[];counts=defaultdict(Counter)
    archives=[r for r in json.loads(a.vectoring.read_bytes())['results'] if (24<=r['gap']<=32 and r['pc']==0) or (r['gap'] in (31,32) and r['pc']==3)]
    for label,rows in [('archive',archives),('fresh',fresh)]:
        for i,r in enumerate(rows):
            seen=r if label=='archive' else dict(r,**observe(reference,r))
            x,y=(int(r[k],16) for k in ('x','y'));aa,bb=x&MASK,y&MASK;d=r['gap'];pc=r['pc']
            c=counts[(label,d,pc,int(bb<aa))];c['cases']+=1;valid=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820;c['valid']+=valid
            pred=pc24(aa,bb,d) if pc==0 else pc64_normalized33(aa,bb,d) if d==32 and bb<aa else None
            if pred is not None:c['model']+=valid and int(seen['result'],16)==pred
            results.append(dict(seen,source=label,model=f'{pred:020X}' if pred is not None else None))
            if label=='fresh' and (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-sub33-scout-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),archive_sha256=sha256(a.vectoring.read_bytes()).hexdigest(),linked_image_sha256=reference[1]['derived_image_sha256'],counts={'/'.join(map(str,k)):dict(v) for k,v in sorted(counts.items())},results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['counts'],flush=True)
if __name__=='__main__':main()
