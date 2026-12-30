# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen new PC/rounding-boundary challenges and unmodeled domain survey."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny_precision_reference import evaluate
from f2xm1_tiny_interval_reference import UPPER
from f2xm1_reference import PRECISIONS,compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    a.output.parent.mkdir(parents=True,exist_ok=True)
    prior=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_tiny_interval_reference.py',
        'verification/f2xm1_tiny_precision_reference.py','tools/probe_f2xm1_precision_domain.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    rng=random.Random(0xF2C031);angles={0,1<<79};targeted=set()
    for _ in range(96):angles.add((rng.randrange(2,16320)<<64)|rng.randrange(1<<63,1<<64))
    for e in [2,3,8192,16318,16319]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:angles.add((e<<64)|sig)
    # Independent integer-quotient thresholds of the proposed fixed-window cut.
    for pc in [0,2]:
        cut=136-(PRECISIONS[pc]+3);unit=1<<cut
        for _ in range(12):
            k=rng.randrange(((1<<63)*UPPER)//unit+1,(((1<<64)-1)*UPPER)//unit)
            sig=(k*unit+UPPER-1)//UPPER
            for delta in range(-2,3):
                raw=(16319<<64)|(sig+delta);angles.add(raw);targeted.add(raw)
    norm=(1<<135)//UPPER
    for e in [2,16319]:
        for delta in range(-4,5):angles.add((e<<64)|(norm+delta))
    survey=set()
    for e in [16320,16321,16350,16351,16365,16381]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:survey.add((e<<64)|sig)
    survey.add(0x3ffe8000000000000000)
    for _ in range(16):survey.add((rng.randrange(16320,16382)<<64)|rng.randrange(1<<63,1<<64))
    plan=[dict(angle=f'{raw:020X}',cw=f'{0xff|(pc<<8)|(rc<<10):04X}',pc=pc,rc=rc,
        modeled=raw in angles,targeted=raw in targeted,prediction=evaluate(raw,rc,pc) if raw in angles else None)
        for raw in sorted(angles|survey) for pc in [0,2,3] for rc in range(4)]
    encoded=json.dumps(plan,separators=(',',':')).encode();plan_sha=hashlib.sha256(encoded).hexdigest()
    plan_path=a.output.with_suffix('.plan.json');assert not plan_path.exists();plan_path.write_bytes(encoded)
    reference=load_reference();rows=[];checks=0
    for index,entry in enumerate(plan):
        raw=int(entry['angle'],16);cw=int(entry['cw'],16)
        m=ExponentialMachine(reference);m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=int(display80(m.get(0x110,10)),16)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert int.from_bytes(env[2:4],'little')&0x383f==(0x3800 if raw in [0,1<<79] else 0x3820);checks+=1
        assert not m.events;checks+=1
        pred=entry['prediction'];matched=actual==pred['data'] if pred and not pred['unsupported'] else None
        contained=(pred['lower']<=actual<=pred['upper'] if 'lower' in pred else actual==pred['data']) if pred else None
        analysis=compare(raw,actual) if not entry['modeled'] else None
        rows.append(dict(**entry,result=f'{actual:020X}',matches_admitted=matched,contained=contained,
            mathematical_comparison=analysis,sw=f'{int.from_bytes(env[2:4],"little"):04X}',
            tag=f'{int.from_bytes(env[4:6],"little"):04X}',**run))
        if (index+1)%400==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest()==plan_sha;checks+=1
    receipt=dict(schema='palim8087-f2xm1-precision-domain-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        frozen_before_capture=True,plan_sha256=plan_sha,source_git_lf_sha256=frozen,linker=reference[1],
        modeled=sum(r['modeled'] for r in rows),survey=sum(not r['modeled'] for r in rows),
        admitted_mismatches=sum(r['matches_admitted'] is False for r in rows),outside_envelope=sum(r['contained'] is False for r in rows),
        ambiguous=sum(bool(r['prediction'] and r['prediction']['ambiguous']) for r in rows),
        software_reference_only=True,native_capture=False,original_controls_qualified=False,
        limitation='PC cut and widened tiny threshold are software hypotheses frozen before capture. General-domain survey is unmodeled. No silicon PC behavior, exception-entry state, native timing or U qualification; all masks/IEM set.')
    a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:receipt[k] for k in ['cases','modeled','survey','admitted_mismatches','outside_envelope','ambiguous']}))


if __name__=='__main__':main()
