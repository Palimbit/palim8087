# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe both signed zeros with clear flags and a returning guest handler."""
import argparse,hashlib,json
from pathlib import Path
from probe_fptan_precision import PrecisionMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build output required')
    old=json.loads((ROOT/'evidence/fptan-precision-observations.json').read_text())
    sources=list(old['source_git_lf_sha256'])+['tools/probe_fptan_zero.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    cases=[(sign<<79,0x5e|im|(pc<<8)|(rc<<10)|(pm<<5)|(iem<<7))
        for sign in [0,1] for pc in [0,2,3] for rc in range(4) for im in [0,1] for pm in [0,1] for iem in [0,1]]
    reference=load_reference();rows=[];checks=0
    for raw,cw in cases:
        m=PrecisionMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf2)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)+fp(0xdb,0x3e,0x120)
        run=m.run(body);env=m.get(0x160,14)
        row=dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=(cw>>8)&3,rc=(cw>>10)&3,im=cw&1,pm=(cw>>5)&1,iem=(cw>>7)&1,
            x=display80(m.get(0x110,10)),y=display80(m.get(0x120,10)),sw=f'{int.from_bytes(env[2:4],"little"):04X}',
            tag=f'{int.from_bytes(env[4:6],"little"):04X}',handler_events=m.events,**run)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert (row['x'],row['y'])==('3FFF8000000000000000',row['angle']);checks+=1
        assert int(row['sw'],16)&0x383f==0x3000;checks+=1
        assert row['tag']=='4FFF';checks+=1
        assert not m.events;checks+=1
        rows.append(row)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    result=dict(schema='palim8087-fptan-zero-observations-v1',checks_passed=True,cases=len(rows),checks=checks,results=rows,
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        limitation='Canonical signed zero, free push destination, fresh flags. Software state only; no native signed-zero controls, physical IRQ, stack faults, stale flags or timing qualification.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,handler_calls=0)))


if __name__=='__main__':main()
