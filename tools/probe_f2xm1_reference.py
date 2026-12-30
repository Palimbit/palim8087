# SPDX-License-Identifier: GPL-3.0-or-later
"""Characterize F2XM1 software before choosing an experimental RTL profile."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_fptan_precision import PrecisionMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_reference import compare,PRECISIONS


class ExponentialMachine(PrecisionMachine):
    def interrupt(self,uc,number,user):
        if number==242:self.phase='f2xm1';return
        return super().interrupt(uc,number,user)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    prior=json.loads((ROOT/'evidence/fptan-precision-observations.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_reference.py','tools/probe_f2xm1_reference.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    angles={0,1<<79,0x3ffe8000000000000000}
    for e in [-2,-3,-4,-8,-16,-17,-32,-63,-64,-65,-128,-1024,-16381,-16382]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:angles.add(((e+16383)<<64)|sig)
    rng=random.Random(0x80872)
    for _ in range(64):angles.add((rng.randrange(16319,16382)<<64)|rng.randrange(1<<63,1<<64))
    cases={(angle,0xff|(pc<<8)|(rc<<10)) for angle in angles for pc in [0,2,3] for rc in range(4)}
    for angle in [0,1<<79,0x3ffe8000000000000000,0x3fbf8000000000000000,0x00018000000000000000]:
        for pc in [0,2,3]:
            for rc in range(4):
                for pm in [0,1]:
                    for iem in [0,1]:cases.add((angle,0x5f|(pc<<8)|(rc<<10)|(pm<<5)|(iem<<7)))
    cases=sorted(cases);reference=load_reference();rows=[];checks=0
    for index,(raw,cw) in enumerate(cases):
        m=ExponentialMachine(reference);m.put(0x100,real80(f'{raw:020X}'));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);output=int(display80(m.get(0x110,10)),16)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        sw=int.from_bytes(env[2:4],'little');assert sw&0x3800==0x3800;checks+=1
        assert all(phase=='f2xm1' for phase in m.events);checks+=1
        analysis=compare(raw,output);checks+=1
        precision=PRECISIONS[(cw>>8)&3]
        rows.append(dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=(cw>>8)&3,rc=(cw>>10)&3,pm=(cw>>5)&1,iem=(cw>>7)&1,
            result=f'{output:020X}',sw=f'{sw:04X}',tag=f'{int.from_bytes(env[4:6],"little"):04X}',
            handler_events=m.events,off_reduced_precision_grid=precision<64 and bool(output&((1<<(64-precision))-1)),
            mathematical_comparison=analysis,**run))
        if (index+1)%300==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    result=dict(schema='palim8087-f2xm1-reference-v1',capture_checks_passed=True,cases=len(rows),checks=checks,results=rows,
        source_git_lf_sha256=frozen,linker=reference[1],campaign_sha256=hashlib.sha256(json.dumps(cases,separators=(',',':')).encode()).hexdigest(),
        software_reference_only=True,native_capture=False,numeric_RTL_enabled=False,original_rounding_profile_qualified=False,
        limitations=['UM remains masked; no unmasked-underflow or original scaled exception-result qualification.',
            'Handler phase label reuses own PrecisionMachine marker machinery; results snapshot after return, never at handler entry.',
            'Mathematical error/nearest output is independent analysis, not asserted equality or native flags/PC/RC gold.',
            'Canonical normal inputs in [0,0.5] plus signed zeros; no stack-fault/special-operand qualification.'])
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,RTL_enabled=False)))


if __name__=='__main__':main()
