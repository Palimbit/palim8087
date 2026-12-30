# SPDX-License-Identifier: GPL-3.0-or-later
"""Check fixed-scale FPATAN in saved contexts and both E8087 runtimes."""
import argparse
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from probe_binary_transcendentals import SOURCE_FILES, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, display80, fp, load_reference, real80, source_hashes, word
from probe_f2xm1_reference import ExponentialMachine


def saved(reference,row):
    machine=ExponentialMachine(reference)
    cw=int(row['control'],16)
    machine.put(0x100,real80(row['x']))
    machine.put(0x120,real80(row['y']))
    machine.put(0x140,word(cw))
    code=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)
          +b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x160))
    machine.run(code)
    image=machine.get(0x160,94)
    assert int.from_bytes(image[:2],'little')==cw and not machine.events
    return dict(result=display80(image[14:24]),sw=f'{int.from_bytes(image[2:4],"little"):04X}',
                tag=f'{int.from_bytes(image[4:6],"little"):04X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    data=args.capture.read_bytes()
    capture=json.loads(data)
    assert capture['full_range'] and source_hashes(capture['sources_sha256'])==capture['sources_sha256']
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    rng=Random(0x8087_1153)
    selected=[]
    for gap,rc in product((30,31,32,33,34,40,55,63,64),range(4)):
        pool=[r for r in capture['results'] if r['gap']==gap and r['rc']==rc]
        for below_equal in (False,True):
            sample=[r for r in pool if r['below_equal']==below_equal]
            selected.extend(rng.sample(sample,2))
    refs={'1.1':hybrid_reference(intake,0x60010,64),'1.3':load_reference(start=0x50000,segment_gap=32)}
    sources=(*SOURCE_FILES,'tools/check_e8087_revision_controls.py','tools/probe_fpatan_pc53_context.py')
    hashes=source_hashes(sources)
    observations=[]
    for r in selected:
        pairs={}
        for runtime,reference in refs.items():
            a,b=observe(reference,r),saved(reference,r)
            assert a==b,(runtime,r,a,b)
            pairs[runtime]=a
        assert pairs['1.3']=={key:r[key] for key in ('result','sw','tag')}
        observations.append(dict(r,runtimes=pairs))
    assert source_hashes(sources)==hashes
    result=dict(schema='palim8087-fpatan-pc53-saved-context-v1',native_capture=False,
                capture_sha256=sha256(data).hexdigest(),sources_sha256=hashes,
                linked_image_sha256={k:v[1]['derived_image_sha256'] for k,v in refs.items()},
                cases=len(observations),matching_runtimes=sum(r['runtimes']['1.1']==r['runtimes']['1.3'] for r in observations),
                fixed_window_matches=sum(r['runtimes']['1.1']==r['runtimes']['1.3'] for r in observations if 31<=r['gap']<=63),
                fixed_window_cases=sum(31<=r['gap']<=63 for r in observations), results=observations)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(result)+b'\n')
    print(result['cases'],result['matching_runtimes'],result['fixed_window_cases'],result['fixed_window_matches'])


if __name__=='__main__':
    main()
