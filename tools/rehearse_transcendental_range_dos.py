# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare assembled range-probe recipes with direct E8087 observations."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, display80, fp, real80, word
from rehearse_f2xm1_dos_controls import recipe

GROUPS = {'ATG':'fpatan','LOR':'fyl2x','LTU':'fyl2xp1','APC':'fpatan','LPC':'fyl2xp1','LNP':'fyl2x'}


def word_at(data,offset):
    return int.from_bytes(data[offset:offset+2],'little')


def rehearsal(ref, case):
    x,y=case['stack80']
    control=case['cw']
    m=ExponentialMachine(ref)
    m.put(0x100,real80(x))
    m.put(0x110,real80(y))
    m.put(0x120,word(int(control,16))+word(0x3ff))
    code=(b'\xcd\xf6'+fp(0xdb,0x2e,0x110)+fp(0xdb,0x2e,0x100)+fp(0xd9,0x2e,0x120)
          +recipe(case)+fp(0xd9,0x36,0x180)+fp(0xdb,0xe2)+fp(0xd9,0x2e,0x122)
          +fp(0xdd,0x36,0x200))
    m.run(code)
    assert not m.events
    env,state=m.get(0x180,14),m.get(0x200,94)
    return dict(operation=GROUPS[case['group']],x=x,y=y,control=control,
                result=display80(state[14:24]),sw=f'{word_at(env,2):04X}',tag=f'{word_at(env,4):04X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--precision',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    data=args.manifest.read_bytes()
    suite=json.loads(data)
    expected={'APC':456,'LPC':96,'LNP':384} if args.precision else {'ATG':48,'LOR':240,'LTU':192}
    cases=[case for module in suite['modules'] for case in module.get('cases',[])
           if case['group'] in expected]
    assert Counter(case['group'] for case in cases)==expected
    paths=[*SOURCE_FILES,'tools/rehearse_transcendental_range_dos.py','tools/rehearse_f2xm1_dos_controls.py']
    hashes=source_hashes(paths)
    ref=load_reference(start=0x60010,segment_gap=64)
    results=[]
    for case in cases:
        readback=rehearsal(ref,case)
        observed=observe(ref,readback)
        for name in ('result','sw','tag'):
            assert readback[name]==observed[name],(case,readback,observed)
        results.append(dict(id=case['id'],group=case['group'],**readback))
    assert source_hashes(paths)==hashes and args.manifest.read_bytes()==data
    receipt=dict(schema='palim8087-transcendental-range-dos-rehearsal-v1',passed=True,native_capture=False,
                 suite_id=suite['suite_id'],cases=len(results),manifest_sha256=sha256(data).hexdigest(),
                 linked_image_sha256=ref[1]['derived_image_sha256'],sources_sha256=hashes,results=results)
    out.write_bytes(canonical_json(receipt)+b'\n')
    print(len(results),flush=True)


if __name__=='__main__':
    main()
