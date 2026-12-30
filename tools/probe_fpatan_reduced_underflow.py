# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare reduced-PC FPATAN underflow hypotheses with E8087 1.3."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from fractions import Fraction
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,BITS

SEED=0x8087F341

def scale(n,d,e):
    return Fraction(n<<e,d) if e>=0 else Fraction(n,d<<-e)

def round_units(v,rc,sticky=False,even=False):
    q,r=divmod(v,1)
    if rc==0:return q+int(r>Fraction(1,2) or (r==Fraction(1,2) and (not even or sticky or q&1)))
    if rc==2:return q+int(r!=0 or sticky)
    return q

def variants(a,b,d,pc,rc,um):
    bits=BITS[pc];shift=int(b<a);exp=16383-d-shift
    q,rem=divmod(b<<bits,a);m=q<<(63-bits+shift);inc=int(bool(rem) and rc==2)
    exact_m=scale(b,a,63+shift)
    if exp>0:return {'short-normal':(exp<<64)|m|inc}
    if not um:
        return {'short-wrapped':((exp+24576)<<64)|m|inc,
                'full-wrapped':((exp+24576)<<64)|round_units(exact_m,rc,even=True)}
    exact=scale(b,a,16445-d);coarse=scale(q,1,16445-d-bits);temp=scale(m|inc,1,exp-1)
    return {'full-half-up':round_units(exact,rc),
            'full-even':round_units(exact,rc,even=True),
            'reduced-half-up':round_units(coarse,rc,sticky=bool(rem)),
            'reduced-even':round_units(coarse,rc,sticky=bool(rem),even=True),
            'reduced-chop':round_units(coarse,rc,sticky=False),
            'temp-then-round':round_units(temp,rc),
            'temp-then-chop':int(temp)}

def plan():
    rng=Random(SEED)
    gaps=(16381,16382,16383,16384,16385,16389,16390,16391,16392,16401,16418,16419,16420,16421,16429,16442,16443,16444,16445,16446,16447,20000,32765)
    for d in gaps:
        pairs={(J,J),(J+1,J),(J,J+1),(2*J-1,J),(J,2*J-1),(2*J-1,2*J-1)}
        for _ in range(12):pairs.add((rng.randrange(J,2*J),rng.randrange(J,2*J)))
        for a,b in sorted(pairs):
            anchor=rng.choice((d-16382,16383,rng.randrange(d-16382,16384)));x,y=normal(anchor,a-J),normal(anchor-d,b-J)
            for pc,rc,um in product((0,2),range(4),range(2)):
                v=variants(a,b,d,pc,rc,um)
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,gap=d,rc=rc,um=um,
                           control=f'{(0xef if not um else 0xff)|pc<<8|rc<<10:04X}',predictions={k:f'{w:020X}' for k,w in v.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_underflow.py','verification/fpatan_reduced_short_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73600,segment_gap=256);counts={};results=[];status=Counter()
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);k=f'pc{r["pc"]}/{r["um"]}/'+('normal' if 'short-normal' in r['predictions'] else 'underflow')
        c=counts.setdefault(k,Counter());c['cases']+=1
        for name,w in r['predictions'].items():c[name]+=obs['result']==w
        status[(k,obs['tag'],obs['sw'])]+=1;results.append(dict(r,**obs))
        if i%1024==0:print(i,len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-fpatan-underflow-scout-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,status=[dict(scope=k,tag=t,sw=s,count=n) for (k,t,s),n in sorted(status.items())],results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(json.dumps(counts),flush=True)
if __name__=='__main__':main()
