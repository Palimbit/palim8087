# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent check of the candidate reduced-PC vectoring profile."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from probe_fpatan_pc64_first_rotation_cuts import operands
from fpatan_reduced_vectoring_reference import J,MASK,vector,candidates,residue,ceil,pack_residue
from fpatan_reduced_vectoring_qualified_reference import evaluate,aligned_residue,PC24_CUT_CELL

SEED=0x8087F323


def plan():
    rng=Random(SEED);pairs={}
    for d,pc in product(range(16),(0,2)):
        for _ in range(32):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==0 else 2*J) if d<15 else rng.randrange(a,2*J)
            pairs[d,a,b,pc]='holdout-random'
    def add(q,pc,family):
        if not 0<=q<1<<66:return False
        p=operands(q,rng)
        if p is None or vector(*p,15)[0]!=q or (15,*p,pc) in pairs:return False
        pairs[15,*p,pc]=family;return True
    cut=PC24_CUT_CELL<<40
    for delta in (-(1<<40),-4096,-128,-8,-2,-1,0,1,2,8,128,4096,1<<40):
        for _ in range(8):add(cut+delta,0,'PC24-activation-cut')
    # Target correction transitions on the full square denominator. Keep
    # only cases that would fail if the denominator were also truncated.
    count=0
    for _ in range(12000):
        k=rng.randrange(1,174763);lo,hi=0,(1<<66)-1
        while lo<hi:
            q=(lo+hi)//2;n,_,_=residue(q)
            if ceil((n>>6)*(q>>11),12*J+n)<=k:lo=q+1
            else:hi=q
        for delta in (-2048,-1,0,1,2048):
            q=lo+delta
            if not 0<=q<1<<66:continue
            w=pack_residue(aligned_residue(q,2),(15,))
            if w==candidates(q,(15,),2)['square53']:continue
            if add(q,2,'PC53-denominator-cut'):count+=1
            if count>=96:break
        if count>=96:break
    assert count>=64
    for i,((d,a,b,pc),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        q,path,_=vector(a,b,d);v=evaluate(x,y,pc)
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',family=family,rotations=path,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--prior',type=Path,nargs='+',required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring_qualified.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_reduced_vectoring_qualified_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x72a00,segment_gap=256);counts=Counter();results=[];fails=[]
    old_hashes={}
    for prior in a.prior:
        raw=prior.read_bytes();old_hashes[str(prior)]=sha256(raw).hexdigest()
        for r in json.loads(raw)['results']:
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y,r['pc'])
            good=v is not None and v[0]==int(r['result'],16) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            counts['replayed']+=1;counts['replayed-match']+=good
            if not good:fails.append(r)
    for index,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['result']==r['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820;family=r['family']
        counts[family]+=1;counts[family+'-match']+=good
        results.append(dict(r,**obs))
        if not good:fails.append(dict(r,**obs))
        if index%512==0:print(index,len(rows),flush=True)
    rng=Random(SEED+1);seeded=[]
    for d,pc in product(range(16),(0,2)):
        r=rng.choice([r for r in results if r['gap']==d and r['pc']==pc]);x,y=(int(r[k],16) for k in ('x','y'))
        for pm,iem,seed in product(range(2),repeat=3):
            req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=pc,rc=r['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=32,expected_c1=0)
            obs=observe_seeded(ref,req);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
            counts['seeded']+=1;counts['seeded-match']+=good;seeded.append(dict(obs,gap=d,rotations=r['rotations']))
            if not good:fails.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-vectoring-qualified-model-v1',passed=not fails,native_capture=False,rtl_enabled=False,source_sha256=hashes,prior_sha256=old_hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,failures=fails,results=results,seeded=seeded)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(fails),flush=True)
    if fails:raise SystemExit(1)
if __name__=='__main__':main()
