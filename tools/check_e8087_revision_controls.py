# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the scanned E8087 revisions in the existing bounded 8086 runner."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from audit_e8087_objects import OBJECTS
from build_storage import is_build_output
from link_omf16 import link, modules
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, display80, fp, load_reference, real80, source_hashes, word
from run_e8087_reference import Machine
from f2xm1_reference import PRECISIONS
from f2xm1_reconstruction_words_reference import F, packet, quantize


def checked_object(intake, label):
    entry=next(row for row in intake['objects'] if row['id']==label)
    assert entry['security']=='clean' and intake['security_scan']['exit_code']==0
    assert entry['path']==label+'.obj'
    raw=(ROOT/'private/e8087/originals'/entry['path']).read_bytes()
    pin=next((size,digest) for name,_,size,digest in OBJECTS if label==name)
    assert (len(raw),sha256(raw).hexdigest())==pin
    return raw


def hybrid_reference(intake, start, gap):
    runtime=modules(checked_object(intake,'e8087-1.1'),'runtime-1.1')
    interface=modules(checked_object(intake,'e8087-interface-1.3'),'interface-1.3')
    image,report=link(runtime+[m for m in interface if m['header_name'] in ('EPUB','ENIT')],start,gap)
    stack=next(row for row in runtime[0]['segments'] if row['name']=='STACK')
    address=next(row['address'] for row in report['segment_bases']
                 if row['module']==runtime[0]['uid'] and row['index']==stack['index'])
    assert address%16==0
    report.update(runtime_version='1.1',interface_version='1.3',derived_image_sha256=sha256(image).hexdigest(),
                  source_objects=['e8087-1.1','e8087-interface-1.3'])
    return bytes(image),report,(address//16,stack['length'])


def observe(reference, operation, raw, cw):
    m=Machine(reference)
    m.put(0x100,real80(raw))
    m.put(0x112,real80('3FFEA000000000000000'))
    m.put(0x140,word(cw))
    body=fp(0xd9,0x3e,0x150)+fp(0xd9,0x2e,0x140)
    if operation==0xd8:
        body+=fp(0xdb,0x2e,0x112)
    body+=fp(0xdb,0x2e,0x100)+fp(operation,0xf1 if operation==0xd8 else 0xf0)
    body+=fp(0xdd,0x36,0x180)
    m.run(body)
    saved=m.get(0x180,94)
    env=saved[:14]
    initial=int.from_bytes(m.get(0x150,2),'little')
    active=int.from_bytes(env[:2],'little')
    assert initial&~0x40==0x3bf and active&~0x40==cw&~0x40
    return dict(initial=f'{initial:04X}',cw=f'{active:04X}',result=display80(saved[14:24]),
                status=f'{int.from_bytes(env[2:4],"little"):04X}',
                tags=f'{int.from_bytes(env[4:6],"little"):04X}')


def plan(rows):
    rng=Random(0x8087_1113)
    families={}
    for factor in (False,True):
        words=sorted({row['raw'] for row in rows if row['pc']==2 and bool(row['factors'])==factor
                      and row['raw'] not in ('00000000000000000000','80000000000000000000')})
        families['general-factors' if factor else 'general-no-factors']=rng.sample(words,24)
    families['minimum']=['00018000000000000000','0001B8AA3B295C17EC68',
                         '0001B8AA3B295C17F0BB','0001B8AA3B295C17F0BC']
    for kind,words in families.items():
        for raw,pc,rc in product(words,(0,2,3),range(4)):
            yield dict(case=kind,raw=raw,pc=pc,rc=rc,cw=0xff|pc<<8|rc<<10)


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--general-capture',required=True,type=Path)
    args.add_argument('--output',required=True,type=Path)
    parsed=args.parse_args()
    out=parsed.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        args.error('new build directory required')
    intake_path=ROOT/'private/e8087/intake.json'
    intake=json.loads(intake_path.read_bytes())
    previous=parsed.general_capture.read_bytes()
    corpus=json.loads(previous)
    assert corpus['passed'] and not corpus['native_capture']
    assert source_hashes(corpus['source_git_lf_sha256'])==corpus['source_git_lf_sha256']
    files=(*SOURCE_FILES,'tools/check_e8087_revision_controls.py','tools/audit_e8087_objects.py',
           'tools/link_omf16.py','tools/inspect_omf16.py','verification/f2xm1_reconstruction_words_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan(corpus['results'])))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    versions={}
    for runtime in ('1.1','1.3'):
        if runtime=='1.1':
            versions[runtime]=[hybrid_reference(intake,0x40000,0),hybrid_reference(intake,0x60010,64)]
        else:
            versions[runtime]=[load_reference(),load_reference(start=0x60010,segment_gap=64)]
    controls=[]
    for runtime,refs in versions.items():
        for pc,rc in product((0,2,3),range(4)):
            cw=0xff|pc<<8|rc<<10
            outputs=[observe(ref,0xd8,'3FFFE000000000000000',cw) for ref in refs]
            expected=packet(quantize(F(14,5),PRECISIONS[pc],('nearest','floor','ceil','floor')[rc]))
            assert outputs[0]==outputs[1]
            assert int(outputs[0]['result'],16)==expected and int(outputs[0]['status'],16)&0x383f==0x3020
            controls.append(dict(runtime=runtime,pc=pc,rc=rc,**outputs[0]))
    rows=[]
    counts={}
    for index,request in enumerate(json.loads(frozen)):
        data={}
        for runtime,refs in versions.items():
            result=observe(refs[0],0xd9,request['raw'],request['cw'])
            if index%11==0:
                assert result==observe(refs[1],0xd9,request['raw'],request['cw'])
            assert int(result['status'],16)&0x3800==0x3800
            data[runtime]=result
        tally=counts.setdefault(request['case'],{}).setdefault(str(request['pc']),Counter())
        tally['observed']+=1
        left,right=data['1.1'],data['1.3']
        tally['same_word']+=left['result']==right['result']
        tally['same_word_status_tag']+=all(left[key]==right[key] for key in ('result','status','tags'))
        tally['integer_bit_1.1']+=bool(int(left['result'],16)&(1<<63))
        tally['integer_bit_1.3']+=bool(int(right['result'],16)&(1<<63))
        rows.append(dict(request,software=data))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    proof=dict(schema='palim8087-e8087-revision-controls-v1',passed=True,native_capture=False,
               uses_cross_version_interface_for_1_1=True,controls=controls,cases=len(rows),counts=counts,
               anchor_capture_sha256=sha256(previous).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),
               sources_sha256=hashes,linked_images={k:[r[1]['derived_image_sha256'] for r in v] for k,v in versions.items()},
               results=rows)
    (out/'result.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(rows),controls=len(controls),counts=counts)))


if __name__=='__main__':
    main()
