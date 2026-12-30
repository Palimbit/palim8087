# SPDX-License-Identifier: GPL-3.0-or-later
"""Characterize E8087 stack discrepancies, never qualify physical 8087 behavior."""
import argparse,hashlib,json,sys
from pathlib import Path
from probe_fptan_precision import PrecisionMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from fptan_software_candidate_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build output required')
    prior=json.loads((ROOT/'evidence/fptan-precision-observations.json').read_text())
    sources=list(prior['source_git_lf_sha256'])+['tools/probe_fptan_stack.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    reference=load_reference();rows=[];checks=0
    def require(condition):
        nonlocal checks
        assert condition;checks+=1
    for empty in [0,1]:
        for full in [0,1]:
            for top in range(8):
                for pc in [0,2,3]:
                    for rc in range(4):
                        for im in [0,1]:
                            for iem in [0,1]:
                                cw=0x7e|im|(iem<<7)|(pc<<8)|(rc<<10)
                                m=PrecisionMachine(reference);m.put(0x180,word(cw));body=b'\xcd\xf6'
                                physical=[0x3ffe8000000000000000+(7-j)*4096 for j in range(8)]
                                for j in range(8):
                                    m.put(0x100+j*10,real80(f'{physical[7-j]:020X}'));body+=fp(0xdb,0x2e,0x100+j*10)
                                body+=fp(0xd9,0xf7)*top
                                if empty:body+=fp(0xdd,0xc0)
                                if not full:body+=fp(0xdd,0xc7)
                                # FNSTENV masks exceptions; reload the exact CW before FPTAN.
                                body+=fp(0xd9,0x2e,0x180)+fp(0xd9,0x36,0x200)+fp(0xd9,0x2e,0x180)
                                body+=b'\xcd\xf2'+fp(0xd9,0xf2)+b'\xcd\xf3'+fp(0xdd,0x36,0x300)
                                run=m.run(body);before=m.get(0x200,14);after=m.get(0x300,94)
                                bt=int.from_bytes(before[4:6],'little');sw=int.from_bytes(after[2:4],'little');at=int.from_bytes(after[4:6],'little')
                                oldtop=(int.from_bytes(before[2:4],'little')>>11)&7;newtop=(sw>>11)&7
                                payloads=[0]*8
                                for j in range(8):payloads[(newtop+j)%8]=int(display80(after[14+10*j:24+10*j]),16)
                                destination=(top-1)%8;expected_tags=(3<<(2*top) if empty else 0)|(0 if full else 3<<(2*destination))
                                require(oldtop==top and bt==expected_tags)
                                require(int.from_bytes(before[:2],'little')==cw and int.from_bytes(after[:2],'little')==cw)
                                expected=list(physical)
                                if full:
                                    expected_flags=0;require(newtop==top and at==bt)
                                elif empty:
                                    expected_flags=33;expected[top]=0xffffc000000000000000;expected[destination]=0x3fff8000000000000000
                                    require(newtop==destination and at==2<<(2*top))
                                else:
                                    expected_flags=32;prediction=evaluate(physical[top]);expected[top]=int(prediction['y'],16);expected[destination]=int(prediction['x'],16)
                                    require(newtop==destination and at==0)
                                require(sw&63==expected_flags)
                                require(payloads==expected)
                                require(m.events==(['fptan'] if empty and not full and not im and not iem else []))
                                rows.append(dict(empty=empty,destination_full=full,top=top,pc=pc,rc=rc,im=im,iem=iem,cw=f'{cw:04X}',
                                    before_environment=before.hex(),after_environment=after[:14].hex(),physical_payloads=[f'{v:020X}' for v in payloads],handler_events=m.events,**run))
    for f,d in frozen.items():require(hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d)
    result=dict(schema='palim8087-fptan-stack-software-discrepancies-v1',checks_passed=True,cases=len(rows),checks=checks,
        results=rows,source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        stack_gold_for_RTL=False,RTL_policy_changed=False,
        limitations=['Full destination produces no I and no push in this software, unlike the documented native stack-overflow rule.',
            'Empty/free completes X=1,Y=indefinite with I|P even when I is unmasked; returning handler does not validate native before-I semantics.',
            'Only canonical normal sentinel payloads under empty tags; not a claim about arbitrary raw empty payloads.',
            'No native IR/BUSY, condition bits, physical timing or original-chip numeric special domains qualified.'])
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(rows),checks=checks,software_only=True,stack_gold=False)))


if __name__=='__main__':main()
