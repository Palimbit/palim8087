# SPDX-License-Identifier: GPL-3.0-or-later
"""Precision/IEM observations with a real guest IRET handler at vector 16.

Only numeric software state and handler events; not native IRQ/IR timing.
"""
import argparse,hashlib,json,sys
from pathlib import Path
from run_e8087_reference import Machine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_software_candidate_reference import evaluate


class PrecisionMachine(Machine):
    def __init__(self,reference):
        super().__init__(reference);self.phase='initialize';self.events=[]
    def interrupt(self,uc,number,user):
        if number==246:
            uc.mem_write(0x40,word(0)+word(0x1800))
            uc.mem_write(0x18000,b'\xCD\xF5\xCF')  # Own event marker; real IRET.
            self.phase='load';return
        if number in [242,243,244]:
            self.phase={242:'fptan',243:'capture',244:'extract'}[number];return
        if number==245:
            self.events.append(self.phase)
            if len(self.events)>8:raise RuntimeError('precision handler event watchdog')
            return
        return super().interrupt(uc,number,user)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    reference=load_reference();rows=[];checks=0
    sources=['tools/probe_fptan_precision.py','tools/run_e8087_reference.py','tools/link_omf16.py','tools/inspect_omf16.py','tools/audit_e8087_objects.py',
        'verification/fptan_software_candidate_reference.py','verification/fptan_constant_isolation_reference.py','verification/fptan_reconstruction_reference.py',
        'verification/tangent_seed_reference.py','verification/cordic_reduce_reference.py','verification/constant_reference.py','verification/tangent_reference.py','verification/rounding_reference.py','verification/load_reference.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    angles=[0,0x3FAD8000000000000000,0x3FBF8000000000000000,0x3FC08000000000000000,0x3FE18000000000000000,
        0x3FEF8000000000000000,0x3FFE8000000000000000,0x3FFEC90FDAA22168C234]
    for raw in angles:
        for pc in [0,2,3]:
            for rc in range(4):
                for pm in [0,1]:
                    for iem in [0,1]:
                        cw=0x5F|(pc<<8)|(rc<<10)|(pm<<5)|(iem<<7);machine=PrecisionMachine(reference)
                        machine.put(0x100,real80(f'{raw:020X}'));machine.put(0x140,word(cw))
                        body=b'\xCD\xF6'+fp(0xD9,0x2E,0x140)+fp(0xDB,0x2E,0x100)+b'\xCD\xF2'+fp(0xD9,0xF2)+b'\xCD\xF3'+fp(0xD9,0x36,0x160)+b'\xCD\xF4'+fp(0xDB,0x3E,0x110)+fp(0xDB,0x3E,0x120)
                        run=machine.run(body);env=machine.get(0x160,14);prediction=evaluate(raw)
                        row=dict(angle=f'{raw:020X}',cw=f'{cw:04X}',pc=pc,rc=rc,pm=pm,iem=iem,
                            cw_observed=f'{int.from_bytes(env[:2],"little"):04X}',sw=f'{int.from_bytes(env[2:4],"little"):04X}',
                            tag=f'{int.from_bytes(env[4:6],"little"):04X}',x=display80(machine.get(0x110,10)),y=display80(machine.get(0x120,10)),handler_events=machine.events,**run)
                        assert row['cw_observed']==row['cw'];checks+=1
                        assert (row['x'],row['y'])==(prediction['x'],prediction['y']);checks+=1
                        assert int(row['sw'],16)&0x383F==0x3000+(32 if raw else 0);checks+=1
                        assert row['tag']==('0FFF' if raw else '4FFF');checks+=1
                        assert row['handler_events']==(['fptan'] if raw and not pm and not iem else []);checks+=1
                        rows.append(row)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    result=dict(schema='palim8087-fptan-precision-observations-v1',checks_passed=True,checks=checks,cases=len(rows),results=rows,
        source_git_lf_sha256=frozen,linker=reference[1],handler='Own guest CD F5 marker followed by real IRET, installed at vector 16 after INIT87; no masks/flags/register recovery changes.',
        software_reference_only=True,native_capture=False,physical_irq_timing_qualified=False,architectural_numeric_FPTAN_enabled_by_default=False,
        limitations=['Positive normal supported numeric domain plus +0; other exceptions remain masked.',
            'Empty returning handler, not proof of every recovery protocol. Phase markers distinguish FPTAN from later captures.',
            'Software SW IR/BUSY and handler calls do not qualify native IRQ/IR timing; generic hardware after-exception rule comes from Intel documentation.'])
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,handler_calls=sum(len(row['handler_events']) for row in rows))))


if __name__=='__main__':main()
