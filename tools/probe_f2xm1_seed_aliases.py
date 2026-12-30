# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture planned coefficient-alias discriminators without choosing an alias."""
import argparse,hashlib,json,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_seed_envelope_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inputs',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    source=json.loads(a.inputs.read_text());assert len(source['results'])==2
    old=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text());sources=list(old['source_git_lf_sha256'])+[
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_envelope_reference.py',
        'verification/f2xm1_seed_alias_inputs.py','tools/probe_f2xm1_seed_aliases.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    plan=[dict(angle=r['angle'],cw=f'{0x3ff|(rc<<10):04X}',pc=3,rc=rc,prediction=evaluate(int(r['angle'],16))) for r in source['results'] for rc in range(4)]
    assert all(r['prediction']['ambiguous'] for r in plan)
    reference=load_reference();rows=[]
    for entry in plan:
        cw=int(entry['cw'],16);m=ExponentialMachine(reference);m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=int(display80(m.get(0x110,10)),16);pred=entry['prediction']
        assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(env[2:4],'little')&0x383f==0x3820 and not m.events
        rows.append(dict(**entry,result=f'{actual:020X}',contained=pred['lower']<=actual<=pred['upper'],sw=f'{int.from_bytes(env[2:4],"little"):04X}',**run))
    for f,h in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    result=dict(schema='palim8087-f2xm1-seed-alias-capture-v1',capture_checks_passed=True,results=rows,cases=len(rows),
        frozen_before_capture=True,plan_sha256=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest(),
        inputs_sha256=hashlib.sha256(a.inputs.read_bytes()).hexdigest(),source_git_lf_sha256=frozen,
        outside_envelope=sum(not r['contained'] for r in rows),software_reference_only=True,native_capture=False,
        limitation='Independent alias-boundary observations; the frozen envelope still rejects these inputs. No selection of native constants or original controls.')
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(cases=len(rows),outside_envelope=result['outside_envelope'],results=[r['result'] for r in rows])))


if __name__=='__main__':main()
