# SPDX-License-Identifier: GPL-3.0-or-later
"""Check whether normalized raw significands share the positive FPATAN data path at exponent 0/7fff."""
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

def plan():
    rng=Random(0x8087F35B)
    for d in (0,1,15,16,33,63,64,16381,16382,16383,16405,32765,32766,32767):
        for edge in (0,1):
            if d==32767 and edge==1:continue
            xe,ye=(d,0) if edge==0 else (32767,32767-d)
            a,b=J+rng.randrange(J),J+rng.randrange(J)
            if d==0:a,b=max(a,b),min(a,b)
            for pc,rc,(sx,sy),um in product((0,2,3),range(4),((0,0),(0,1),(1,0),(1,1)),(1,) if d<16382 else (0,1)):
                x=xe<<64|a|sx<<79;y=ye<<64|b|sy<<79;cw=0xef|um<<4|pc<<8|rc<<10
                yield dict(gap=d,edge=edge,pc=pc,rc=rc,um=um,x_sign=sx,y_sign=sy,x=f'{x:020X}',y=f'{y:020X}',x_tag=2 if xe in (0,32767) else 0,y_tag=2 if ye in (0,32767) else 0,cw=f'{cw:04X}')

def extreme(r):
    x,y=(int(r[k],16) for k in ('x','y'));a,b=x&MASK,y&MASK;d=r['gap'];pc=r['pc'];rc,sign=partner(d,r['x_sign'],r['y_sign'],r['rc']);norm=int(b<a)
    if not r['um']:
        bits=63+norm if pc==3 else 26 if pc==0 else 55;q,t=divmod(b<<bits,a)
        if pc==3:inc=int((rc==2 and t) or (rc==0 and (2*t>a or (2*t==a and q&1))));v=q+inc
        else:inc=int(rc==2 and bool(t));v=(q<<(63-bits+norm))|inc
        v|=(40959-d-norm)<<64;flags=48;tag='3FFF'
    elif pc==3:v,flags,tag,inc,_=u64(x,y,rc)
    else:
        p=24 if pc==0 else 53;v=int(rc==2)<<(64-p);inc=int(v!=0);flags=48 if v else 32;tag='BFFF' if v else '7FFF'
    return dict(result=f'{v|sign<<79:020X}',sw=f'{0x3800|flags|inc<<9:04X}',tag=tag,top=7,events=[])

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_special_scout.py','tools/probe_fpatan_raw_normalized.py','verification/fpatan_pc64_u_c1_reference.py','verification/fpatan_signed_normal_reference.py','tools/probe_round_c1_boundaries.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x74c00,segment_gap=256);results=[];bad=[];counts=Counter()
    for i,r in enumerate(rows):
        if r['gap']<=32765:
            x,y=(int(r[k],16) for k in ('x','y'));d=r['gap'];normal=dict(r,x=f'{(d+1)<<64|(x&MASK)|r["x_sign"]<<79:020X}',y=f'{1<<64|(y&MASK)|r["y_sign"]<<79:020X}',x_tag=0,y_tag=0);v=observe(ref,normal);assert v['before_exact'];pred={k:v[k] for k in ('result','sw','tag','top','events')}
        else:pred=extreme(r)
        obs=observe(ref,r);good=obs['before_exact'] and all(obs[k]==v for k,v in pred.items());counts['total']+=1;counts['matched']+=good;k=f'd{r["gap"]}/e{r["edge"]}';counts[k]+=1;counts[k+'-match']+=good;res=dict(r,**obs,prediction=pred,matched=good);results.append(res)
        if not good:bad.append(res)
        if (i+1)%384==0:print(i+1,'/',len(rows),'bad',len(bad),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-raw-normalized-v1',passed=not bad,rtl_enabled=False,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print('total',len(rows),'matched',counts['matched'],'fail',len(bad),flush=True)
    if bad:print([(v['gap'],v['edge'],v['pc'],v['rc'],v['um'],v['result'],v['prediction']['result'],v['sw'],v['prediction']['sw']) for v in bad[:8]],flush=True)
if __name__=='__main__':main()
