# SPDX-License-Identifier: GPL-3.0-or-later
"""Test new square-width inference against a separate set of residue cuts."""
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
from fpatan_reduced_vectoring_coarse_reference import square,aligned_residue,evaluate
from fpatan_reduced_vectoring_qualified_reference import aligned_residue as prior_residue

SEED=0x8087F324


def plan():
    rng=Random(SEED);pairs={};counts=Counter()
    def pred(q):
        return dict(raw=pack_residue(aligned_residue(q,2),(15,)),low11=pack_residue(aligned_residue(q,2,11),(15,)),
                    low33=pack_residue(aligned_residue(q,2,33),(15,)),high35=pack_residue(aligned_residue(q,2,0,35),(15,)),
                    high37=pack_residue(aligned_residue(q,2,0,37),(15,)),full_den=pack_residue(aligned_residue(q,2,full_den=True),(15,)),
                    prior=pack_residue(prior_residue(q,2),(15,)))
    def add(q,family):
        if not 0<=q<1<<66:return False
        vs=pred(q);different=[k for k,v in vs.items() if k!='raw' and v!=vs['raw']]
        if not different or all(counts[k]>=96 for k in different):return False
        p=operands(q,rng)
        if p is None or vector(*p,15)[0]!=q or p in pairs:return False
        pairs[p]=(q,family,vs)
        for k in different:counts[k]+=1
        return True
    for attempt in range(6000):
        k=rng.randrange(1,174763)
        for low,high,full in ((0,36,False),(33,36,False),(0,35,False),(0,37,False),(0,36,True)):
            lo,hi=0,(1<<66)-1
            while lo<hi:
                q=(lo+hi)//2;n=square(q,low,high);den=12*J+(n<<6 if full else n)
                if ceil(n*(q>>11),den)<=k:lo=q+1
                else:hi=q
            for offsets in ((-2048,-1,0,1,2048),(-(1<<33),1<<33) if attempt%4==0 else ()):
                for delta in offsets:add(lo+delta,'PC53-square-cut')
        if all(counts[k]>=96 for k in ('low11','low33','high35','high37','full_den','prior')):break
    print('planned',len(pairs),counts,flush=True)
    assert counts['prior']>=64 and counts['high35']>=64 and counts['high37']>=64 and counts['full_den']>=64
    for i,((a,b),(q,family,vs)) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((-16367,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-15,b-J);rc=i%4
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=2,rc=rc,control=f'{0x2ff|rc<<10:04X}',family=family,raw_q=f'{q:017X}',
                   predictions={k:f'{v:020X}' for k,v in vs.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--prior',type=Path,nargs='+',required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring_coarse.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_reduced_vectoring_qualified_reference.py','verification/fpatan_reduced_vectoring_coarse_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x72c00,segment_gap=256);counts=Counter();results=[];fails=[];old_hashes={}
    for p in a.prior:
        raw=p.read_bytes();old_hashes[str(p)]=sha256(raw).hexdigest()
        for r in json.loads(raw)['results']:
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y,r['pc'])
            good=v is not None and v[0]==int(r['result'],16) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            counts['replayed']+=1;counts['replayed-match']+=good
            if not good:fails.append(r)
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
        counts['cases']+=1;counts['status']+=good
        for k,w in r['predictions'].items():counts[k]+=good and obs['result']==w
        results.append(dict(r,**obs))
        if not good or obs['result']!=r['predictions']['raw']:fails.append(dict(r,**obs))
        if i%256==0:print(i,len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-vectoring-coarse-model-v1',passed=not fails,native_capture=False,rtl_enabled=False,source_sha256=hashes,prior_sha256=old_hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,failures=fails,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(fails),flush=True)
    if fails:raise SystemExit(1)
if __name__=='__main__':main()
