# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe whether adjacent residual bits predict nonmonotone FBSTP midpoint decisions."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
from fractions import Fraction as F
from pathlib import Path
from random import Random
from itertools import product
import json

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,source_hashes
from fbstp_fractional_reference import magnitude
from load_reference import encode_normal
from probe_fbstp_midpoints import CANONICALIZE,capture,load_reference

D=10**18
M=5**18
Q=1<<79

def select():
    rng=Random(0x8087_BC32D)
    for e in (52,54,56,58,59):
        p=e-46
        span=1<<p
        extra=6
        total=span<<extra
        inv=pow(2,p+extra-61,M)
        base=span>>6
        bins={0,base,max(0,base-1),base+1,base*3//2,max(0,2*base-9),max(0,2*base-2),2*base-1}
        for k,phase,prefix in product(sorted(bins),(F(3,16),F(11,16)),range(1<<extra)):
            residue=int(((prefix<<p)+k+phase)*M/total)
            first=residue*inv%M
            lo=-(-((1<<e)-first)//M)
            hi=(min(1<<(e+1),D)-1-first)//M
            if lo>hi:
                continue
            n=first+rng.randint(lo,hi)*M
            q=(n*Q)//D
            assert (q%total)==(prefix<<p)+k
            yield e,k,str(phase),prefix,n

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    sources=source_hashes([*CANONICALIZE,'tools/probe_fbstp_adjacent_bits.py','verification/fbstp_fractional_reference.py'])
    plan=list(select())
    frozen=canonical_json(plan)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    rows=[]
    stats=defaultdict(Counter)
    print(len(plan),flush=True)
    for i,(e,k,phase,prefix,n) in enumerate(plan,1):
        word=encode_normal(F(2*n-1,2))
        assert word>>64==16383+e
        args=dict(angle=f'{word:020X}',control='03FF')
        r=capture(ref,args)
        assert int(r['sw'],16)&63==0
        outcome=r['magnitude']!=magnitude(word)
        assert not outcome or (k<(1<<(e-51)) and r['magnitude']==magnitude(word)+1)
        rows.append(dict(e=e,k=k,phase=phase,prefix=prefix,n=n,bump=outcome))
        stats[e,k,phase][outcome]+=1
        if i%1000==0:
            print(i,flush=True)
    effects=[]
    for (e,k,phase),counts in sorted(stats.items()):
        if counts[False] and counts[True]:
            vals=[r for r in rows if (r['e'],r['k'],r['phase'])==(e,k,phase)]
            patterns={}
            for bits in range(1,7):
                groups=defaultdict(set)
                for v in vals:
                    groups[v['prefix']&((1<<bits)-1)].add(v['bump'])
                patterns[bits]=sum(len(s)==2 for s in groups.values())
            effects.append(dict(exp=e,q_low=k,phase=phase,counts=dict(counts),mixed_by_prefix_bits=patterns))
    assert source_hashes(sources)==sources and (out/'plan.json').read_bytes()==frozen
    data=dict(schema='palim8087-fbstp-adjacent-residue-v1',native_capture=False,
              plan_sha256=sha256(frozen).hexdigest(),sources_sha256=sources,
              linked_image_sha256=ref[1]['derived_image_sha256'],rows=rows,effects=effects)
    (out/'result.json').write_text(json.dumps(data,indent=2)+'\n',encoding='ascii',newline='\n')
    print(len(rows),len(effects),sum(r['bump'] for r in rows),flush=True)

if __name__=='__main__':
    main()
