# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent challenge of a frozen reciprocal seed, with old inputs excluded."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_seed_envelope_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    inputs=['evidence/f2xm1-reference.json','evidence/f2xm1-precision-domain.json','evidence/f2xm1-reconstruction-observations.json']
    used={r['angle'] for f in inputs for r in json.loads((ROOT/f).read_text())['results']}
    prior=json.loads((ROOT/inputs[0]).read_text());sources=list(prior['source_git_lf_sha256'])+[
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_envelope_reference.py','tools/probe_f2xm1_seed.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    rng=random.Random(0xf2c6703);angles=set()
    for e in range(16320,16367):
        # Low-bit ladders stress the linear denominator term and its borrow.
        values=[(1<<63)+(1<<bit)+delta for bit in [1,17,31,47,61] for delta in [-1,0,1]]
        values+=[rng.randrange(1<<63,1<<64) for _ in range(3)]
        for sig in values:
            raw=(e<<64)|sig
            if f'{raw:020X}' not in used:angles.add(raw)
    plan=[dict(angle=f'{raw:020X}',cw=f'{0x3ff|(rc<<10):04X}',rc=rc,prediction=evaluate(raw)) for raw in sorted(angles) for rc in range(4)]
    a.output.parent.mkdir(parents=True,exist_ok=True);plan_path=a.output.with_suffix('.plan.json');assert not plan_path.exists()
    encoded=json.dumps(plan,separators=(',',':')).encode();plan_path.write_bytes(encoded);plan_sha=hashlib.sha256(encoded).hexdigest()
    reference=load_reference();rows=[];checks=0
    for index,entry in enumerate(plan):
        raw=int(entry['angle'],16);cw=int(entry['cw'],16);pred=entry['prediction'];m=ExponentialMachine(reference)
        m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=int(display80(m.get(0x110,10)),16)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert int.from_bytes(env[2:4],'little')&0x383f==0x3820;checks+=1
        assert not m.events;checks+=1
        rows.append(dict(**entry,pc=3,result=f'{actual:020X}',matches_admitted=actual==pred['data'] if not pred['unsupported'] else None,
            contained=pred['lower']<=actual<=pred['upper'],sw=f'{int.from_bytes(env[2:4],"little"):04X}',tag=f'{int.from_bytes(env[4:6],"little"):04X}',**run))
        if (index+1)%600==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,h in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h;checks+=1
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest()==plan_sha;checks+=1
    receipt=dict(schema='palim8087-f2xm1-seed-followup-v1',capture_checks_passed=True,cases=len(rows),checks=checks,angles=len(angles),results=rows,
        frozen_before_capture=True,plan_sha256=plan_sha,prior_inputs_excluded=True,admitted_mismatches=sum(r['matches_admitted'] is False for r in rows),
        outside_envelope=sum(not r['contained'] for r in rows),ambiguous=sum(r['prediction']['ambiguous'] for r in rows),
        source_git_lf_sha256=frozen,software_reference_only=True,native_capture=False,original_controls_qualified=False,linker=reference[1],
        limitation='PC3 normal-output seed range -63..-17, all masks/IEM set. Two quadratic coefficient aliases retained; no native constants/rounding-width/timing/IRQ qualification or general reconstruction.')
    a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:receipt[k] for k in ['cases','angles','admitted_mismatches','outside_envelope','ambiguous']}))


if __name__=='__main__':main()
