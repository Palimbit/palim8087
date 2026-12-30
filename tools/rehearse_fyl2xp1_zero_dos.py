# SPDX-License-Identifier: GPL-3.0-or-later
"""Rehearse the actual FYL2XP1 DOS opcodes in guarded E8087."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from analyze_numeric_campaign import compare_log_zero
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, fp, load_reference, real80, source_hashes, word
from probe_f2xm1_reference import ExponentialMachine
from rehearse_f2xm1_dos_controls import recipe


def run_case(ref, case):
    x,y=case['stack80']
    machine=ExponentialMachine(ref)
    for address,value in ((0x100,x),(0x110,y)):
        machine.put(address,real80(value))
    machine.put(0x120,word(int(case['cw'],16))+word(0x3ff))
    body=(b'\xcd\xf6'+fp(0xdb,0x2e,0x110)+fp(0xdb,0x2e,0x100)+fp(0xd9,0x2e,0x120)
          +recipe(case)+fp(0xd9,0x36,0x180)+fp(0xdb,0xe2)+fp(0xd9,0x2e,0x122)
          +fp(0xdd,0x36,0x200))
    machine.run(body)
    assert not machine.events
    env, state = machine.get(0x180,14), machine.get(0x200,94)
    row=dict(status='00',env_le=env.hex().upper(),save_le=state.hex().upper(),poll_sw='FFFF')
    found=compare_log_zero(case,row)
    assert found['comparison']=='matches-selected-profile',(case,found)
    return found,row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    metadata=args.manifest.read_bytes()
    manifest=json.loads(metadata)
    cases=[row for mod in manifest['modules'] for row in mod.get('cases',[]) if row['group']=='LGX']
    assert len(cases)==384 and all(row['compiled_code_le']=='d9f9'.upper() for row in cases)
    files=(*SOURCE_FILES,'tools/rehearse_fyl2xp1_zero_dos.py','tools/rehearse_f2xm1_dos_controls.py',
           'verification/fyl2xp1_zero_reference.py','tools/analyze_numeric_campaign.py')
    hashes=source_hashes(files)
    ref=load_reference()
    results=[]
    faults={}
    for case in cases:
        found,row=run_case(ref,case)
        results.append(found)
        if not faults:
            for name,key,offset,bit in (
                    ('lost-sign','save_le',23,128),('spurious-P','env_le',2,32),
                    ('missing-pop','save_le',3,8),('lost-tag','env_le',5,64)):
                raw=bytearray.fromhex(row[key])
                raw[offset]^=bit
                changed=compare_log_zero(case,dict(row,**{key:raw.hex().upper()}))
                assert changed['comparison']=='mismatch',name
                faults[name]=[item['field'] for item in changed['differences']]
    assert source_hashes(files)==hashes and args.manifest.read_bytes()==metadata
    receipt=dict(schema='palim8087-fyl2xp1-zero-dos-rehearsal-v1',passed=True,native_capture=False,
                 suite_id=manifest['suite_id'],cases=len(results),faults=faults,
                 manifest_sha256=sha256(metadata).hexdigest(),source_git_lf_sha256=hashes,
                 linked_image_sha256=ref[1]['derived_image_sha256'],results=results)
    out.write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),faults=faults)))


if __name__=='__main__':
    main()
