# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh fixed campaign to challenge a frozen floor67 linear hypothesis."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny_reference import evaluate,COEFFICIENT


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    prior=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_tiny_reference.py','tools/probe_f2xm1_tiny.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    training=[r for r in prior['results'] if r['pc']==3 and 2<=int(r['angle'],16)>>64<=16318]
    assert len(training)==48
    training_errors={str(d):sum(evaluate(int(r['angle'],16),r['rc'],offset=d)!=int(r['result'],16) for r in training) for d in [-1,0,1]}
    assert training_errors['0']==0 and training_errors['1']==0
    angles={0,1<<79}
    for exponent in [2,3,127,8192,16317,16318]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:angles.add((exponent<<64)|sig)
    boundary=(1<<130)//COEFFICIENT
    for delta in range(-3,4):angles.add((2<<64)|(boundary+delta))
    rng=random.Random(0xF28087)
    for _ in range(128):angles.add((rng.randrange(2,16319)<<64)|rng.randrange(1<<63,1<<64))
    discriminators=[]
    for _ in range(4096):
        sig=rng.randrange(1<<63,1<<64);raw=(16318<<64)|sig
        if any(evaluate(raw,rc)!=evaluate(raw,rc,offset=1) for rc in range(4)):
            angles.add(raw);discriminators.append(f'{raw:020X}')
            if len(discriminators)==24:break
    assert len(discriminators)==24
    cases=[(raw,0x3ff|(rc<<10)) for raw in sorted(angles) for rc in range(4)]
    # Freeze all inputs and predicted words before calling the reference.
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
        if (index+1)%200==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    mismatches={str(d):sum(evaluate(int(r['angle'],16),r['rc'],offset=d)!=int(r['result'],16) for r in rows) for d in [-1,0,1]}
    old_keys={(r['angle'],r['cw']) for r in training}
    receipt=dict(schema='palim8087-f2xm1-tiny-followup-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        training_cases=len(training),training_mismatches=training_errors,coefficient=f'{COEFFICIENT:017X}',candidate_frozen_before_capture=True,
        plan_sha256=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest(),alias_discriminating_inputs=discriminators,
        repeated_training_cases=sum((r['angle'],r['cw']) in old_keys for r in rows),mismatches=mismatches,
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,numeric_RTL_enabled=False,
        limitation='Only PC3 tiny positive normals biased2..16318 and signed zero, masks/IEM set. This is an exact-software-fit hypothesis test, not native constant, threshold, flag, underflow or timing qualification.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,mismatches=mismatches)))


if __name__=='__main__':main()
