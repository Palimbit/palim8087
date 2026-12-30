# SPDX-License-Identifier: GPL-3.0-or-later
"""Independently challenge a frozen 72-bit mathematical-coefficient proxy."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny72_reference import evaluate,COEFFICIENT


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--fit-observations',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    fit=json.loads(a.fit_observations.read_text());assert fit['capture_checks_passed']
    assert all(evaluate(int(r['angle'],16),r['rc'])==int(r['result'],16) for r in fit['results'])
    prior=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_tiny72_reference.py','tools/probe_f2xm1_tiny72.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    angles={0,1<<79};targets=[];rng=random.Random(0x728087)
    for _ in range(256):angles.add((rng.randrange(2,16319)<<64)|rng.randrange(1<<63,1<<64))
    boundary=(1<<135)//COEFFICIENT
    for delta in range(-3,4):angles.add((2<<64)|(boundary+delta))
    # Modular inverses force products very near integer and half-integer
    # rounding boundaries. This is stronger than another random sample.
    for shift in [71,72]:
        modulus=1<<shift;inverse=pow(COEFFICIENT,-1,modulus)
        for label,center,needed in [('integer',0,12),('half',modulus//2,8)]:
            selected=[]
            for distance in range(1,30000):
                for direction in [-1,1]:
                    remainder=(center+direction*distance)%modulus;sig=(remainder*inverse)%modulus
                    if not 1<<63<=sig<1<<64 or (sig*COEFFICIENT).bit_length()-64!=shift:continue
                    raw=((2 if shift==71 else 16318)<<64)|sig
                    if raw not in selected:selected.append(raw)
                    if len(selected)==needed:break
                if len(selected)==needed:break
            assert len(selected)==needed
            angles.update(selected);targets.extend(dict(kind=label,shift=shift,angle=f'{raw:020X}') for raw in selected)
    cases=[(raw,0x3ff|(rc<<10)) for raw in sorted(angles) for rc in range(4)]
    plan=[dict(angle=f'{raw:020X}',cw=f'{cw:04X}',predicted=f'{evaluate(raw,(cw>>10)&3):020X}') for raw,cw in cases]
    reference=load_reference();rows=[];checks=0
    for index,(raw,cw) in enumerate(cases):
        m=ExponentialMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);result=display80(m.get(0x110,10))
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert int.from_bytes(env[2:4],'little')&0x383f==(0x3800 if raw in [0,1<<79] else 0x3820);checks+=1
        assert int.from_bytes(env[4:6],'little')==(0x7fff if raw in [0,1<<79] else 0x3fff);checks+=1
        assert not m.events;checks+=1
        rows.append(dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=3,rc=(cw>>10)&3,result=result,
            predicted=plan[index]['predicted'],matches_candidate=result==plan[index]['predicted'],
            sw=f'{int.from_bytes(env[2:4],"little"):04X}',tag=f'{int.from_bytes(env[4:6],"little"):04X}',**run))
        if (index+1)%300==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    mismatches={str(d):sum(evaluate(int(r['angle'],16),r['rc'],offset=d)!=int(r['result'],16) for r in rows) for d in [-1,0,1]}
    fitted={(r['angle'],r['cw']) for r in fit['results']}
    receipt=dict(schema='palim8087-f2xm1-tiny72-followup-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        coefficient=f'{COEFFICIENT:018X}',fit_observations_sha256=hashlib.sha256(a.fit_observations.read_bytes()).hexdigest(),fit_cases=fit['cases'],
        repeated_fit_cases=sum((r['angle'],r['cw']) in fitted for r in rows),candidate_frozen_before_capture=True,
        plan_sha256=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest(),targeted_boundaries=targets,mismatches=mismatches,
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,numeric_RTL_enabled=False,
        limitation='PC3 tiny positive normals with normal outputs, masks/IEM set and signed zeros. The72-bit coefficient is a tested numerical proxy, not recovered native control/ROM, width or timing.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,mismatches=mismatches)))


if __name__=='__main__':main()
