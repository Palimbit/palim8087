# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent adjacent square widths and PC53 residual cell cuts."""
import argparse,json
from collections import Counter
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_first_rotation_cuts import operands
from fpatan_reduced_vectoring_reference import J,vector,ceil,pack_residue
from fpatan_reduced_vectoring_coarse_reference import square,aligned_residue as candidate
from fpatan_reduced_vectoring_pc53_width_reference import evaluate,aligned_residue

SEED=0x8087F325


def plan():
    rng=Random(SEED);pairs={};counts=Counter()
    variants=dict(width10=(10,36),width12=(12,36),width0=(0,36),width33=(33,36),high35=(11,35),high37=(11,37))
    def add(q):
        if not 0<=q<1<<66:return
        v=pack_residue(aligned_residue(q,2),(15,));alt={name:pack_residue(candidate(q,2,low,high),(15,)) for name,(low,high) in variants.items()};different=[k for k,w in alt.items() if w!=v]
        if not different or all(counts[k]>=80 for k in different):return
        p=operands(q,rng)
        if p is None or vector(*p,15)[0]!=q or p in pairs:return
        pairs[p]=(q,v,alt)
        for k in different:counts[k]+=1
    for _ in range(18000):
        k=rng.randrange(1,174763)
        for low,high in ((11,36),*variants.values()):
            lo,hi=0,(1<<66)-1
            while lo<hi:
                q=(lo+hi)//2;n=square(q,low,high)
                if ceil(n*(q>>11),12*J+n)<=k:lo=q+1
                else:hi=q
            for delta in (-4096,-2048,-1024,-1,0,1,1024,2048,4096):add(lo+delta)
        if all(counts[k]>=80 for k in variants):break
    print('plan',len(pairs),counts,flush=True)
    assert all(counts[k]>=48 for k in variants)
    for i,((a,b),(q,v,alt)) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((-16367,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-15,b-J);rc=i%4
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=2,rc=rc,control=f'{0x2ff|rc<<10:04X}',family='PC53-adjacent-width',raw_q=f'{q:017X}',
                   predicted=f'{v:020X}',alternatives={k:f'{w:020X}' for k,w in alt.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--prior',type=Path,nargs='+',required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring_pc53_width.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_reduced_vectoring_qualified_reference.py','verification/fpatan_reduced_vectoring_coarse_reference.py','verification/fpatan_reduced_vectoring_pc53_width_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x72e00,segment_gap=256);counts=Counter();results=[];fails=[];old_hashes={}
    for p in a.prior:
        raw=p.read_bytes();old_hashes[str(p)]=sha256(raw).hexdigest()
        for r in json.loads(raw)['results']:
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y,r['pc'])
            good=v is not None and v[0]==int(r['result'],16) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            counts['replayed']+=1;counts['replayed-match']+=good
            if not good:fails.append(r)
    for r in rows:
        obs=observe(ref,r);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==r['predicted']
        counts['cases']+=1;counts['matches']+=good
        for k,w in r['alternatives'].items():counts[k]+=obs['result']==w
        results.append(dict(r,**obs))
        if not good:fails.append(dict(r,**obs))
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-vectoring-pc53-width-model-v1',passed=not fails,native_capture=False,rtl_enabled=False,source_sha256=hashes,prior_sha256=old_hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,failures=fails,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(fails),flush=True)
    if fails:raise SystemExit(1)
if __name__=='__main__':main()
