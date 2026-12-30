# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe canonical tiny normals, retaining the distinction from hardware."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_fptan_precision import PrecisionMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build output required')
    old=json.loads((ROOT/'evidence/fptan-precision-observations.json').read_text())
    sources=list(old['source_git_lf_sha256'])+['tools/probe_fptan_tiny.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    # Freeze the campaign before asking the reference; no adaptation to answers.
    exponents=[1,2,3,127,128,255,256,8191,8192,16299,16300]
    cases=[]
    for exponent in exponents:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:
            for pc in [0,2,3]:
                for rc in range(4):
                    for pm in [0,1]:
                        for iem in [0,1]:cases.append(((exponent<<64)|sig,0x5f|(pc<<8)|(rc<<10)|(pm<<5)|(iem<<7)))
    rng=random.Random(8087)
    for _ in range(64):cases.append(((rng.randrange(1,16301)<<64)|rng.randrange(1<<63,1<<64),0x3ff))
    reference=load_reference();rows=[];checks=0
    for index,(raw,cw) in enumerate(cases):
        m=PrecisionMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf2)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)+fp(0xdb,0x3e,0x120)
        run=m.run(body);env=m.get(0x160,14)
        row=dict(angle=f'{raw:020X}',exponent=raw>>64,cw=f'{cw:04X}',pc=(cw>>8)&3,rc=(cw>>10)&3,pm=(cw>>5)&1,iem=(cw>>7)&1,
            x=display80(m.get(0x110,10)),y=display80(m.get(0x120,10)),sw=f'{int.from_bytes(env[2:4],"little"):04X}',
            tag=f'{int.from_bytes(env[4:6],"little"):04X}',handler_events=m.events,**run)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert (row['x'],row['y'])==('3FFF8000000000000000',row['angle']);checks+=1
        assert int(row['sw'],16)&0x383f==0x3020;checks+=1
        assert row['tag']=='0FFF';checks+=1
        assert m.events==(['fptan'] if not row['pm'] and not row['iem'] else []);checks+=1
        rows.append(row)
        if (index+1)%400==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    result=dict(schema='palim8087-fptan-tiny-observations-v1',checks_passed=True,cases=len(rows),checks=checks,results=rows,
        fixed_campaign_sha256=hashlib.sha256(json.dumps(cases,separators=(',',':')).encode()).hexdigest(),
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        limits='Selected canonical positive normals, biased exponents 1..16300. No native tiny threshold, every significand, special-domain, physical exception/IRQ/timing or universal PC/RC qualification.')
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,handler_calls=sum(len(r['handler_events']) for r in rows))))


if __name__=='__main__':main()
