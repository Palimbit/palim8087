# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate zero FPATAN exponent and sign transitions."""
import argparse,json
from collections import Counter
from itertools import product
from random import Random
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_zero_reference import J,evaluate

SEED=0x8087F353

def plan():
    rng=Random(SEED);biases=(1,2,3,13,14,15,16,17,18,19,20,31,32,33,63,64,65,0x050f,16379,16380,16381,16382,16383,16384,32765,32766)
    pairs=[(e,s) for e in biases for s in (J,2*J-1)];pairs += [(rng.randrange(1,32767),rng.randrange(J,2*J)) for _ in range(24)]
    for (e,s),pc,rc,sign in product(pairs,(0,2,3),range(4),range(2)):
        x=normal(e-16383,s-J);y=sign<<79;v,flags,tag,c1=evaluate(x,y)
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc,sign_zero=sign,x_bias=e,control=f'{0xff|pc<<8|rc<<10:04X}',predicted=f'{v:020X}',flags=flags,tag_expected=tag,c1=c1)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scout',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_zero_holdout.py','verification/fpatan_zero_reference.py','verification/fpatan_reduced_short_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73c00,segment_gap=256);counts=Counter();results=[];failures=[]
    def check(r,obs,what):
        x,y=int(r['x'],16),int(r['y'],16);v,flags,tag,c1=evaluate(x,y);good=obs['result']==f'{v:020X}' and obs['tag']==tag and int(obs['sw'],16)&0x3a3f==0x3800|flags|c1<<9
        counts[what]+=1;counts[what+'-match']+=good
        if not good:failures.append(dict(r,**obs,model=f'{v:020X}'))
        for threshold in (15,16,17,18):
            w,_,_,_=evaluate(x,y,threshold);counts[f'threshold-{threshold}']+=obs['result']==f'{w:020X}'
    raw=a.scout.read_bytes()
    for r in json.loads(raw)['results']:check(r,r,'replayed')
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);check(r,obs,'fresh');results.append(dict(r,**obs))
        if i%512==0:print(i,len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-zero-holdout-v1',passed=not failures,native_capture=False,rtl_enabled=False,source_sha256=hashes,scout_sha256=sha256(raw).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(failures),flush=True)
if __name__=='__main__':main()
