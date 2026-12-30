# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze mathematical predictions before observing the remaining transcendentals."""
import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, fp, word, real80, display80

from binary_transcendental_reference import prediction

J = 1 << 63
OPCODES = dict(fpatan=0xf3, fyl2x=0xf1, fyl2xp1=0xf9)
SOURCE_FILES = (
    'tools/build_storage.py','tools/probe_binary_transcendentals.py',
    'tools/probe_f2xm1_neighborhood.py','tools/probe_f2xm1_reference.py',
    'tools/probe_fptan_precision.py','tools/run_e8087_reference.py',
    'tools/link_omf16.py','tools/audit_e8087_objects.py',
    'verification/binary_transcendental_reference.py','verification/f2xm1_reference.py',
    'verification/f2xm1_reconstruction_reference.py','verification/constant_reference.py',
    'verification/load_reference.py','verification/tangent_seed_reference.py','verification/rounding_reference.py',
)


def normal(exp, fraction, sign=0):
    return (sign<<79) | ((exp+16383)<<64) | (J|fraction)


def request_plan():
    rng=Random(0x8787_2A7)
    requests=set()
    for e, distance in product((-800,-31,-1,0,1,31,800),(0,1,2,7,16,32,63,64,128,800)):
        y=normal(e-distance,rng.getrandbits(62))
        x=normal(e,(1<<62)|rng.getrandbits(62))
        requests.add(('fpatan',x,y,'defined'))
    for _ in range(224):
        e=rng.randrange(-512,513)
        distance=0 if _%2 else rng.randrange(1,64)
        x=normal(e,rng.getrandbits(63))
        y=normal(e-distance,rng.getrandbits(63))
        if x==y:
            continue
        requests.add(('fpatan',max(x,y),min(y,x),'defined'))
    for e, sign, ys in product((-16381,-1024,-63,-16,-2,-1,0,1,2,16,63,1024,16380),
                                (0,1),(0,1,J-1)):
        requests.add(('fyl2x',normal(e,0),normal(rng.choice((-512,-16,0,16,512)),ys,sign),'power-of-two'))
    for e, sign in product((-63,-16,-2,-1,0,1,2,16,63),(0,1)):
        for fraction in (1,2,J-2,J-1):
            requests.add(('fyl2x',normal(e,fraction),normal(0,rng.getrandbits(63),sign),'defined'))
    for _ in range(224):
        x=normal(rng.randrange(-4096,4097),rng.getrandbits(63))
        y=normal(rng.randrange(-2048,2049),rng.getrandbits(63),rng.randrange(2))
        requests.add(('fyl2x',x,y,'defined'))
    for e, sign_x, sign_y in product((-1024,-128,-65,-64,-63,-32,-16,-8,-3),range(2),range(2)):
        for f in (0,1,J-1):
            x=normal(e,f,sign_x)
            y=normal(rng.randrange(-512,513),rng.getrandbits(63),sign_y)
            requests.add(('fyl2xp1',x,y,'defined'))
    for _ in range(224):
        x=normal(rng.randrange(-64,-2),rng.getrandbits(63),rng.randrange(2))
        y=normal(rng.randrange(-2048,2049),rng.getrandbits(63),rng.randrange(2))
        requests.add(('fyl2xp1',x,y,'defined'))
    for op,x,y in [('fpatan',normal(0,0),0),('fpatan',normal(0,0),normal(0,0)),
                    ('fpatan',normal(0,0),normal(1,0)),
                    ('fyl2xp1',0,normal(0,0)),('fyl2xp1',1<<79,normal(0,0))]:
        requests.add((op,x,y,'boundary-only'))
    plan=[]
    for index,(op,x,y,group) in enumerate(sorted(requests)):
        if group == 'boundary-only':
            oracle,exact = None,None
        else:
            value,exact=prediction(op,x,y)
            oracle=f'{value:020X}'
        controls=(0x03FF,)
        if index%19==0 or group in ('power-of-two','boundary-only'):
            controls=tuple(0xff|(pc<<8)|(rc<<10) for pc,rc in product((0,2,3),range(4)))
        for cw in controls:
            plan.append(dict(operation=op,x=f'{x:020X}',y=f'{y:020X}',
                             control=f'{cw:04X}',group=group,mathematical_rne64=oracle,
                             mathematically_exact=exact))
    return plan


def observe(reference,row):
    device=ExponentialMachine(reference)
    cw=int(row['control'],16)
    device.put(0x100,real80(row['x']))
    device.put(0x120,real80(row['y']))
    device.put(0x140,word(cw))
    body=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)
          +b'\xcd\xf2'+fp(0xd9,OPCODES[row['operation']])+b'\xcd\xf3'+fp(0xd9,0x36,0x160)
          +b'\xcd\xf4'+fp(0xdb,0x3e,0x110))
    device.run(body)
    env=device.get(0x160,14)
    assert int.from_bytes(env[:2],'little')==cw and not device.events
    return dict(result=display80(device.get(0x110,10)), sw=f'{int.from_bytes(env[2:4],"little"):04X}',
                tag=f'{int.from_bytes(env[4:6],"little"):04X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    folder=args.output.resolve()
    if not is_build_output(folder,ROOT) or folder.exists():
        parser.error('new output below build required')
    plan=request_plan()
    hashes=source_hashes(SOURCE_FILES)
    folder.mkdir(parents=True)
    encoded=canonical_json(plan)
    (folder/'plan.json').write_bytes(encoded)
    print(f'{len(plan)} requests frozen',flush=True)
    ref=load_reference()
    results=[]
    summary=Counter()
    for i,row in enumerate(plan,start=1):
        obs=observe(ref,row)
        if row['mathematical_rne64'] is not None:
            assert int(obs['sw'],16)&0x3800==0x3800, row
        pc=(int(row['control'],16)>>8)&3
        summary[row['operation'],row['group'],pc,obs['result']==row['mathematical_rne64']]+=1
        results.append(dict(row,**obs))
        if i%500==0:
            print(f'{i}/{len(plan)}',flush=True)
    assert source_hashes(hashes)==hashes and (folder/'plan.json').read_bytes()==encoded
    result=dict(schema='palim8087-binary-transcendentals-reference-v1',passed=True,
                native_capture=False,rtl_implemented=False,plan_sha256=hashlib.sha256(encoded).hexdigest(),
                sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],
                summary=[dict(operation=op,group=group,pc=pc,nearest_agrees=equal,cases=count)
                         for (op,group,pc,equal),count in sorted(summary.items())],
                results=results)
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(result['summary']),flush=True)


if __name__=='__main__':
    main()
