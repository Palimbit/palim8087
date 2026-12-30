# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze an independent general-vectoring holdout and first-overflow traces."""
import argparse,json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,fp,word,real80,display80
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,evaluate,vector,old_rounding,C_OBS
from unicorn import UC_HOOK_MEM_WRITE

SEED=0x8087F3131
X_FIELD=0x75241  # numeric transfer field, start=0x71400, gap256


def plan():
    rng=Random(SEED);pairs={}
    for d in range(14):
        for _ in range(128):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==0 else 2*J);pairs[d,a,b]='random'
        # Force the first X overflow with both initial orders, without
        # requiring a division result derived from E8087.
        traces=0;distinguished=0
        for _ in range(24000):
            below=not d or rng.randrange(2);i=d+int(below)
            bound=max(1,2*J>>(2*i+1));a=2*J-1-rng.randrange(bound)
            b=rng.randrange(J,a) if below else rng.randrange(a,2*J)
            q,path,first=vector(a,b,d)
            if first is None or first[1]==first[2]:continue
            if traces<6:
                pairs[d,a,b]='overrun-trace';traces+=1
            anchor=0;x,y=normal(anchor,a-J),normal(anchor-d,b-J)
            if d<2 and evaluate(x,y)[0]!=old_rounding(a,b,d) and distinguished<96:
                if (d,a,b) not in pairs:pairs[d,a,b]='old-grid-witness';distinguished+=1
            if traces==6 and (d>=2 or distinguished==96):break
        assert traces==6 and (d>=2 or distinguished==96),(d,traces,distinguished)
    for i,((d,a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        q,path,first=vector(a,b,d);v=evaluate(x,y);assert v
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=path,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}',prior_rounding=f'{old_rounding(a,b,d):020X}',first_overflow=first)


def trace(ref,row):
    _,new,old=row['first_overflow'];assert new!=old
    m=ExponentialMachine(ref);seen=set()
    def hook(uc,access,address,size,value,user):
        if m.phase!='f2xm1' or not X_FIELD<=address<X_FIELD+8:return
        data=bytearray(uc.mem_read(X_FIELD,8))
        for i,v in enumerate(value.to_bytes(size,'little')):
            o=address+i-X_FIELD
            if 0<=o<8:data[o]=v
        v=int.from_bytes(data,'little')
        if v in (new,old):seen.add(v)
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(row['x']));m.put(0x120,real80(row['y']));m.put(0x140,word(int(row['control'],16)))
    body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110);m.run(body);env=m.get(0x160,14)
    return dict(result=display80(m.get(0x110,10)),sw=f'{int.from_bytes(env[2:4],"little"):04X}',tag=f'{int.from_bytes(env[4:6],"little"):04X}',trace_matches=seen=={new},trace_values=[f'{v:016X}' for v in sorted(seen)])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--comparison',type=Path,required=True);p.add_argument('--constants',type=Path,required=True);p.add_argument('--prior',type=Path,action='append',default=[]);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_pc64_fixed_vector_holdout.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(paths)
    const=json.loads(a.constants.read_bytes());assert {int(k):int(v,16) for k,v in const['observed_table'].items()}==C_OBS
    replay=Counter();failures=[];replayed=[]
    for file in [a.comparison,*a.prior]:
        cap=json.loads(file.read_bytes());count=0;matches=0
        for row in cap['results']:
            x,y=(int(row[k],16) for k in ('x','y'));v=evaluate(x,y)
            if v is None:continue
            count+=1;matches+=v[0]==int(row['result'],16)
            if v[0]!=int(row['result'],16):failures.append(row)
        assert count==matches,(file,count,matches);replayed.append(dict(path=str(file),sha256=sha256(file.read_bytes()).hexdigest(),cases=count,matches=matches))
    rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256);counts=Counter();results=[]
    for i,row in enumerate(rows,1):
        obs=trace(ref,row) if row['family']=='overrun-trace' else observe(ref,row);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==row['predicted'];key=str(row['gap']);counts[key]+=1;counts[key+'-matches']+=good
        if row['family']=='overrun-trace':counts['trace']+=1;counts['trace-matches']+=obs['trace_matches'];good &= obs['trace_matches']
        if row['family']=='old-grid-witness':counts['witness']+=1;counts['witness-new']+=obs['result']==row['predicted'];counts['witness-old']+=obs['result']==row['prior_rounding']
        seen=dict(row,**obs);results.append(seen)
        if not good:failures.append(seen)
        if i%512==0:print(i,len(rows),flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-pc64-fixed-vector-holdout-v1',passed=not failures,native_capture=False,rtl_enabled=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=counts,prior_replayed=replayed,results=results,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(failures),failures[:3],flush=True)
if __name__=='__main__':main()
