# SPDX-License-Identifier: GPL-3.0-or-later
"""Repair the extreme oracle boolean conversion and freeze a second extreme holdout."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_special_scout import observe,J
from fpatan_pc64_u_c1_reference import evaluate as u64
from fpatan_signed_normal_reference import partner
MASK=(1<<64)-1

def extreme(r):
    x,y=(int(r[k],16) for k in ('x','y'));a,b=x&MASK,y&MASK;d=r['gap'];pc=r['pc'];rc,sign=partner(d,r['x_sign'],r['y_sign'],r['rc']);norm=int(b<a)
    if not r['um']:
        bits=63+norm if pc==3 else 26 if pc==0 else 55;q,t=divmod(b<<bits,a)
        if pc==3:inc=int(bool((rc==2 and t!=0) or (rc==0 and (2*t>a or (2*t==a and q&1)))));v=q+inc
        else:inc=int(rc==2 and bool(t));v=(q<<(63-bits+norm))|inc
        v|=(40959-d-norm)<<64;flags=48;tag='3FFF'
    elif pc==3:v,flags,tag,inc,_=u64(x,y,rc)
    else:
        p=24 if pc==0 else 53;v=int(rc==2)<<(64-p);inc=int(v!=0);flags=48 if v else 32;tag='BFFF' if v else '7FFF'
    return dict(result=f'{v|sign<<79:020X}',sw=f'{0x3800|flags|inc<<9:04X}',tag=tag,top=7,events=[])

def plan():
    rng=Random(0x8087F35D)
    for xe,ye in ((32766,0),(32767,1),(32767,0)):
        d=xe-ye;a,b=J+rng.randrange(J),J+rng.randrange(J)
        for pc,rc,sx,sy,um in product((0,2,3),range(4),range(2),range(2),range(2)):
            x=xe<<64|sx<<79|a;y=ye<<64|sy<<79|b;cw=0xef|um<<4|pc<<8|rc<<10
            yield dict(gap=d,pc=pc,rc=rc,um=um,x_sign=sx,y_sign=sy,x=f'{x:020X}',y=f'{y:020X}',x_tag=2 if xe==32767 else 0,y_tag=2 if ye==0 else 0,cw=f'{cw:04X}')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('output','prior'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_raw_normalized_v2.py','tools/probe_fpatan_special_scout.py','verification/fpatan_pc64_u_c1_reference.py','verification/fpatan_signed_normal_reference.py','tools/probe_round_c1_boundaries.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);prior=a.prior.read_bytes();old=json.loads(prior);counts=Counter();bad=[];results=[];replayed=[];ref=load_reference(start=0x75000,segment_gap=256)
    for scope,data in [('replayed',old['results']),('fresh',rows)]:
        for r in data:
            obs=observe(ref,r) if scope=='fresh' else r;pred=extreme(r) if r['gap']>32765 else r['prediction'];good=obs['before_exact'] and all(obs[k]==v for k,v in pred.items());counts[scope]+=1;counts[scope+'-match']+=good;v=dict(r,**{k:obs[k] for k in ('result','sw','tag','top','events','before_exact')},prediction=pred,matched=good)
            (results if scope=='fresh' else replayed).append(v)
            if not good:bad.append(v)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-raw-normalized-v2',passed=not bad,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),previous_sha256=sha256(prior).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,replayed=replayed,results=results,failures=bad);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print(bad[:2],flush=True);raise SystemExit(1)
if __name__=='__main__':main()
