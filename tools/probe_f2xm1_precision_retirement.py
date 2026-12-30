# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe returned tiny F2XM1 state, including full stack and unmasked P."""
import argparse,hashlib,json,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_tiny_precision_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    prior=json.loads((ROOT/'evidence/f2xm1-tiny-envelope-followup.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_tiny_precision_reference.py','tools/probe_f2xm1_precision_retirement.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    angles=[0,1<<79,0x00028000000000000000,0x00028000000000000001,0x3f7f8000000000000000,
        0x3fbf8000000000000000,0x3fbfffffffffffffffff,0x0343a65e2e69777944ab]
    assert all(not evaluate(raw,rc,pc)['unsupported'] for raw in angles for rc in range(4) for pc in [0,2])
    cases=[(raw,0x5f|(pc<<8)|(rc<<10)|(pm<<5)|(iem<<7),full) for raw in angles for pc in [0,2] for rc in range(4) for pm in [0,1] for iem in [0,1] for full in [0,1]]
    reference=load_reference();rows=[];checks=0
    for raw,cw,full in cases:
        m=ExponentialMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw));body=b'\xcd\xf6'
        if full:
            for j in range(7):
                m.put(0x200+j*10,real80(f'{0x3fff8000000000000000+j*4096:020X}'));body+=fp(0xdb,0x2e,0x200+j*10)
        body+=fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);sw=int.from_bytes(env[2:4],'little');tag=int.from_bytes(env[4:6],'little')
        pred=evaluate(raw,(cw>>10)&3,(cw>>8)&3);zero=raw in [0,1<<79]
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        result=display80(m.get(0x110,10));assert int(result,16)==pred['data'];checks+=1
        assert sw&0x383f==((0 if full else 0x3800)|(0 if zero else 32));checks+=1
        assert tag==((1 if zero else 0) if full else (0x7fff if zero else 0x3fff));checks+=1
        assert m.events==(['f2xm1'] if not zero and not cw&32 and not cw&128 else []);checks+=1
        rows.append(dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=(cw>>8)&3,rc=(cw>>10)&3,pm=(cw>>5)&1,iem=(cw>>7)&1,full_stack=full,
            result=result,sw=f'{sw:04X}',tag=f'{tag:04X}',handler_events=m.events,**run))
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    result=dict(schema='palim8087-f2xm1-precision-retirement-observations-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        limitation='Canonical admitted tiny data, fresh flags, PC0/2. Returning guest handler snapshots do not observe exception-entry state or native IRQ/IR/timing; generic P-after-result policy remains separately sourced.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,handler_calls=sum(len(r['handler_events']) for r in rows))))


if __name__=='__main__':main()
