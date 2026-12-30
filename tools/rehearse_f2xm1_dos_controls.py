# SPDX-License-Identifier: GPL-3.0-or-later
"""Rehearse the assembled F2XM1 boundary controls with guarded E8087."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, fp, load_reference, real80, source_hashes, word
from probe_f2xm1_reference import ExponentialMachine
from analyze_f2xm1_campaign import BOUNDARY_CONTROLS, compare_boundary_control, paired_division
from probe_suite_cases import ANCHORS, f2xm1_boundary_cases, f2xm1_condition_cases

BUFFERS = {'mem_in':0x1000, 'mem_out':0x1200}


def recipe(case):
    compiled=bytes.fromhex(case['compiled_code_le'])
    tokens=iter(case['code'])
    cursor=0
    relocated=bytearray()
    original_buffers={}
    for token in tokens:
        opcode=bytes.fromhex(token)
        assert opcode==compiled[cursor:cursor+len(opcode)]
        cursor+=len(opcode)
        if opcode==b'\x9b':
            continue
        assert len(opcode)==2 and 0xd8<=opcode[0]<=0xdf
        escape,modrm=opcode
        address=None
        if modrm<0xc0:
            assert modrm&0xc7==6
            name, offset_token=next(tokens)[1:].split('+')
            offset=int(offset_token)
            recorded=int.from_bytes(compiled[cursor:cursor+2],'little')
            cursor+=2
            assert recorded and name in BUFFERS and offset<128
            base=original_buffers.setdefault(name,recorded-offset)
            assert base+offset==recorded
            address=BUFFERS[name]+offset
        relocated.extend(fp(escape,modrm,address))
    assert cursor==len(compiled)<=32
    assert len(set(original_buffers.values()))==len(original_buffers)
    return bytes(relocated)


def observe(reference, case, scheduled):
    machine=ExponentialMachine(reference)
    machine.put(BUFFERS['mem_in'],bytes.fromhex(case['memory_le']))
    machine.put(BUFFERS['mem_out'],bytes.fromhex('5AA5')*64)
    machine.put(0x100,word(int(case['cw'],16))+word(0x3ff))
    body=bytearray(b'\xcd\xf6')
    for index, value in enumerate(ANCHORS):
        address=0x200+10*index
        machine.put(address,real80(f'{value:020X}'))
        body.extend(fp(0xdb,0x2e,address))
    body.extend(fp(0xdb,0xe3))
    for index,value in enumerate(reversed(case['stack80'])):
        address=0x300+10*index
        machine.put(address,real80(value))
        body.extend(fp(0xdb,0x2e,address))
    body.extend(fp(0xd9,0x2e,0x100))
    body.extend(recipe(case))
    body.extend(fp(0xd9,0x36,0x2000)+fp(0xdb,0xe2)+fp(0xd9,0x2e,0x102)+fp(0xdd,0x36,0x2100))
    machine.run(bytes(body))
    assert not machine.events
    row=dict(status='00',env_le=machine.get(0x2000,14).hex().upper(),
             save_le=machine.get(0x2100,94).hex().upper(),
             memory_le=machine.get(BUFFERS['mem_out'],case['capture']).hex().upper() if case['capture'] else '')
    result=compare_boundary_control(case,row,scheduled)
    assert result['comparison']=='boundary-control-observation'
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output file under build required')
    blob=args.manifest.read_bytes()
    manifest=json.loads(blob)
    selected=[case for group in manifest['modules'] for case in group.get('cases',[])
              if case['group'] in BOUNDARY_CONTROLS]
    planned=[*f2xm1_boundary_cases()]
    condition_groups={row['group'] for row in selected} & {'F2S','F2V','F2W'}
    planned.extend(row for row in f2xm1_condition_cases() if row.group in condition_groups)
    scheduled={c.name:c.metadata() for c in planned}
    assert {case['name'] for case in selected}==scheduled.keys()
    files=(*SOURCE_FILES,'tools/rehearse_f2xm1_dos_controls.py','tools/analyze_f2xm1_campaign.py',
           'verification/probe_suite_cases.py','verification/f2xm1_nearest_divisor_reference.py',
           'verification/f2xm1_division_exact_reference.py','verification/f2xm1_short_guard_reference.py',
           'verification/f2xm1_full_narrow_reference.py')
    hashes=source_hashes(files)
    ref=load_reference()
    results=[observe(ref,case,scheduled) for case in selected]
    counts=dict(Counter(row['group'] for row in results))
    conditions=[row for row in results if row['group']=='F2S']
    if conditions:
        assert len(conditions)==34
        assert all(row['seeded_c1_observed'] and row['top']==7 and row['tags']=='BFFF'
                   and row['flags']==(48 if row['rc'] in (0,3) else 32) for row in conditions)
        assert all(row['c1_matches_bounded_profile'] for row in conditions if row['rc'] in (1,3))
        for rc in (0,2):
            assert {row['c1'] for row in conditions if row['rc']==rc}=={0,1}
    for group, count in (('F2V', 72), ('F2W', 108)):
        narrow=[row for row in results if row['group']==group]
        if narrow:
            assert len(narrow)==count
            assert all(row['seeded_c1_observed'] and row['top']==7 and row['tags']=='BFFF'
                       and row['flags']==(48 if row['rc'] in (0,3) else 32) for row in narrow)
            assert {row.get('bounded_profile_word_matches') for row in narrow}=={None,True}
            assert all(row.get('c1_matches_bounded_profile',True) for row in narrow)
    pairs=paired_division(results)
    assert all(row['observed']==counts['F2D']//10 for row in pairs.values())
    exact=paired_division(results,'F2E')
    upward=paired_division(results,'F2R')
    expected_exact=counts['F2E']//4
    assert all(row['observed']==expected_exact for row in exact.values())
    assert sum(exact['direct-'+side]['precision_flag_agrees'] for side in ('floor','ceiling'))==expected_exact
    assert all(row['observed']==counts['F2R']//10 for row in upward.values())
    assert source_hashes(files)==hashes and args.manifest.read_bytes()==blob
    receipt=dict(schema='palim8087-f2xm1-dos-controls-rehearsal-v1',passed=True,native_capture=False,
                 compiled_recipes=True,suite_id=manifest['suite_id'],cases=len(results),by_group=counts,
                 manifest_sha256=sha256(blob).hexdigest(),source_git_lf_sha256=hashes,
                 linked_image_sha256=ref[1]['derived_image_sha256'],pairs=pairs,exact=exact,upward=upward,
                 results=results)
    out.write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),by_group=counts,pairs=pairs,exact=exact,upward=upward)))


if __name__=='__main__':
    main()
