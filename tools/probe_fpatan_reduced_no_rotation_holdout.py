# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent holdout and replay of all earlier PC53 correction bands."""
import argparse,json
from collections import Counter
from pathlib import Path
from random import Random
from itertools import product
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_reduced_no_rotation_extended_reference import J,evaluate
SEED=0x8087F331

def plan():
    rng=Random(SEED)
    for pc in (0,2):
        gaps=range(15,25) if pc==0 else range(15,64)
        for d in gaps:
            for i in range(32 if d<=30 else 12):
                a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==15 else 2*J)
                anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
                v=evaluate(x,y,pc);assert v
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,gap=d,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',predicted=f'{v[0]:020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scout',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_no_rotation_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_no_rotation_reference.py','verification/fpatan_reduced_no_rotation_extended_reference.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73200,segment_gap=256);counts=Counter();results=[];failures=[];seeded=[];inputs={}
    def replay(name,rs,pc=None):
        for r in rs:
            x,y=int(r['x'],16),int(r['y'],16);v=evaluate(x,y,r['pc'] if pc is None else pc);assert v
            obs=r.get('observations',{}).get('1.3',r)
            good=obs['result']==f'{v[0]:020X}' and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
            counts[name]+=1;counts[name+'-match']+=good
            if not good:failures.append(dict(r,model=f'{v[0]:020X}'))
    raw=a.scout.read_bytes();d=json.loads(raw);assert d['passed'];inputs['scout']=sha256(raw).hexdigest();replay('scout',d['results'])
    for name,keys in [('fpatan-bands-log-sign-20261119.json',('fpatan_transitions','fpatan_holdout','archived_holdout','archived_cells','archived_theoretical')),
                      ('fpatan-residual-log-rounding-20261119.json',('quotient_cells','residue_holdout'))]:
        evidence=json.loads((ROOT/'evidence'/name).read_bytes())['evidence']
        for k in keys:
            entry=evidence[k];raw=Path(entry['path']).read_bytes();assert sha256(raw).hexdigest()==entry['sha256'];inputs[k]=entry['sha256'];replay(k,json.loads(raw)['results'],2)
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['result']==r['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
        key=f'pc{r["pc"]}-fresh';counts[key]+=1;counts[key+'-match']+=good;results.append(dict(r,**obs))
        if not good:failures.append(dict(r,**obs))
        if i%512==0:print(i,len(rows),flush=True)
    rng=Random(SEED+1)
    for pc,gaps in ((0,range(15,25)),(2,(15,16,17,18,20,23,24,25,26,29,30,31,32,63))):
        for d in gaps:
            r=rng.choice([r for r in results if r['pc']==pc and r['gap']==d]);x,y=int(r['x'],16),int(r['y'],16)
            for pm,iem,seed in product(range(2),repeat=3):
                req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=pc,rc=r['rc'],prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=32,expected_c1=0)
                obs=observe_seeded(ref,req);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
                counts['seeded']+=1;counts['seeded-match']+=good;seeded.append(dict(obs,gap=d))
                if not good:failures.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-no-rotation-extended-model-v1',passed=not failures,native_capture=False,rtl_enabled=False,source_sha256=hashes,inputs_sha256=inputs,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,failures=failures,results=results,seeded=seeded)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(failures),flush=True)
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
