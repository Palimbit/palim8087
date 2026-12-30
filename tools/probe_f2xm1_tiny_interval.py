# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh validation of unique results and deliberate ambiguity rejection."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny_interval_reference import evaluate,LOWER,UPPER
from f2xm1_reference import rank


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    prior=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_tiny_interval_reference.py','tools/probe_f2xm1_tiny_interval.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    angles={0,1<<79};rng=random.Random(0xF2E8087)
    for _ in range(256):angles.add((rng.randrange(2,16319)<<64)|rng.randrange(1<<63,1<<64))
    boundary=(1<<135)//UPPER
    for delta in range(-4,5):angles.add((2<<64)|(boundary+delta))
    inverse=pow(UPPER,-1,1<<72);targeted=[]
    for k in range(30001,60000):
        sig=(k*inverse)%(1<<72)
        if not 1<<63<=sig<1<<64:continue
        raw=(16318<<64)|sig
        if any(evaluate(raw,rc)['ambiguous'] for rc in range(4)):
            targeted.append(f'{raw:020X}');angles.add(raw)
            if len(targeted)==24:break
    assert len(targeted)==24
    for exponent in [2,3,127,8192,16317,16318]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:angles.add((exponent<<64)|sig)
    cases=[(raw,0x3ff|(rc<<10)) for raw in sorted(angles) for rc in range(4)]
    plan=[dict(angle=f'{raw:020X}',cw=f'{cw:04X}',prediction=evaluate(raw,(cw>>10)&3)) for raw,cw in cases]
    reference=load_reference();rows=[];checks=0
    for index,(raw,cw) in enumerate(cases):
        m=ExponentialMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=int(display80(m.get(0x110,10)),16);pred=plan[index]['prediction']
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert int.from_bytes(env[2:4],'little')&0x383f==(0x3800 if raw in [0,1<<79] else 0x3820);checks+=1
        assert not m.events;checks+=1
        matched=actual==pred['data'] if not pred['unsupported'] else None
        contained=rank(pred['lower'])<=rank(actual)<=rank(pred['upper']) if 'lower' in pred else actual==pred['data']
        rows.append(dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=3,rc=(cw>>10)&3,result=f'{actual:020X}',
            prediction=pred,matches_admitted=matched,contained=contained,sw=f'{int.from_bytes(env[2:4],"little"):04X}',
            tag=f'{int.from_bytes(env[4:6],"little"):04X}',**run))
        if (index+1)%300==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    receipt=dict(schema='palim8087-f2xm1-tiny-envelope-followup-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        coefficients=dict(lower=f'{LOWER:018X}',upper=f'{UPPER:018X}'),frozen_before_capture=True,
        plan_sha256=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest(),targeted_ambiguity_inputs=targeted,
        admitted=sum(not r['prediction']['unsupported'] for r in rows),ambiguous=sum(r['prediction']['ambiguous'] for r in rows),
        admitted_mismatches=sum(r['matches_admitted'] is False for r in rows),outside_envelope=sum(not r['contained'] for r in rows),
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        limitation='Coefficient envelope fitted from prior software failures, frozen before this campaign. Not a native constant/range proof, instruction, flags or timing profile.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:receipt[k] for k in ['cases','checks','admitted','ambiguous','admitted_mismatches','outside_envelope']}))


if __name__=='__main__':main()
