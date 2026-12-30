# SPDX-License-Identifier: GPL-3.0-or-later
"""Check whether F2XM1 C1 replaces both incoming values and inspect promotion."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, display80, fp, load_reference, real80, source_hashes
from context_reference import pack_environment
from probe_f2xm1_reference import ExponentialMachine
from f2xm1_nearest_underflow_reference import MATH_SPAN
from f2xm1_reference import PRECISIONS
from f2xm1_tiny_interval_reference import LOWER, UPPER

EXAMINE_MASK = 0x4700
COMPARE_MASK = 0x4100


def expected_c1(row):
    raw, pc = int(row['raw'],16), row['pc']
    sig = raw & (MATH_SPAN-1)
    quantum = 1 << (136 - PRECISIONS[pc])
    lower = sig * LOWER // quantum
    upper = (sig * UPPER + MATH_SPAN) // quantum
    if not row['admitted'] or lower!=upper:
        return None
    units = int(row['result'],16) >> (64-PRECISIONS[pc])
    direction = units - lower
    assert direction in (0,1)
    return direction


def plan(rows):
    rng = Random(0x8087_F241)
    for pc in (0,2):
        group = [r for r in rows if r['pc']==pc]
        selected = [r for r in group if r['classification']=='normal-boundary'
                    or r['admitted'] and expected_c1(r) is None]
        for direction in (0,1):
            selected += rng.sample([r for r in group if expected_c1(r)==direction],64)
        for row in selected:
            yield dict(raw=row['raw'], pc=pc, expected=row['result'], expected_c1=expected_c1(row),
                       promotion=row['classification']=='normal-boundary')


def observe(reference, row, initial, save):
    machine = ExponentialMachine(reference)
    cw = 0xff | (row['pc'] << 8)
    machine.put(0x100,real80(row['raw']))
    machine.put(0x110,real80('00018000000000000000'))
    machine.put(0x140,pack_environment(cw,0x3000|(initial<<9),0x0fff,0x11234,0x100,0x55678))
    code = (b'\xcd\xf6' + fp(0xdb,0x2e,0x110) + fp(0xdb,0x2e,0x100) + fp(0xd9,0x26,0x140)
            + fp(0xd9,0x36,0x180) + b'\xcd\xf2' + fp(0xd9,0xf0) + b'\xcd\xf3' + fp(0xd9,0x36,0x1a0))
    if save:
        code += fp(0xdd,0x36,0x2a0)
    else:
        code += (fp(0xd9,0xe5) + fp(0xd9,0x36,0x1c0) + fp(0xd8,0xd1)
                 + fp(0xd9,0x36,0x1e0) + fp(0xdb,0x3e,0x220))
    machine.run(code)
    assert not machine.events

    def read_status(address):
        env = machine.get(address,14)
        assert int.from_bytes(env[:2],'little')==cw
        return int.from_bytes(env[2:4],'little'),int.from_bytes(env[4:6],'little')

    before,before_tags = read_status(0x180)
    assert before==0x3000|(initial<<9) and before_tags==0x0fff
    after,tags = read_status(0x1a0)
    assert after&0x383f==0x3030 and tags==0x2fff
    payload=display80(machine.get(0x2ae if save else 0x220,10))
    assert payload==row['expected']
    result=dict(status=f'{after:04X}',tag=f'{tags:04X}',result=payload)
    if save:
        assert read_status(0x2a0)==(after,tags)
    else:
        exam, exam_tags = read_status(0x1c0)
        comparison, comparison_tags = read_status(0x1e0)
        assert exam_tags==comparison_tags==tags and exam&EXAMINE_MASK==0x4400
        assert comparison&COMPARE_MASK==(0x4000 if row['promotion'] else 0x0100)
        assert comparison&63==0x32
        result.update(examine_status=f'{exam:04X}',compare_to_minimum_status=f'{comparison:04X}')
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--capture',type=Path,required=True)
    cli.add_argument('--output',type=Path,required=True)
    args=cli.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new output below build required')
    asset=args.capture.read_bytes()
    receipt=json.loads(asset)
    assert receipt['passed'] and not receipt['native_capture']
    assert source_hashes(receipt['sources_sha256'])==receipt['sources_sha256']
    hashes=source_hashes([*receipt['sources_sha256'],'tools/audit_f2xm1_nearest_conditions.py',
                          'verification/context_reference.py'])
    observed=Counter()
    data=[]
    frozen=canonical_json(list(plan(receipt['results'])))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    for row in json.loads(frozen):
        before0=observe(reference,row,0,False)
        before1=observe(reference,row,1,False)
        assert before0==before1
        after=int(before0['status'],16)>>9&1
        if row['expected_c1'] is not None:
            assert after==row['expected_c1']
            observed['stable_c1']+=1
        elif row['promotion']:
            assert after==1
            saved=observe(reference,row,0,True)
            assert saved=={k: before0[k] for k in saved}
            observed['promotion_fsave_equal']+=1
        else:
            observed['uncertain_c1']+=1
        data.append(dict(row,**before0,incoming_c1_values=[0,1],outgoing_c1=after))
    assert source_hashes(hashes)==hashes
    result=dict(schema='palim8087-f2xm1-nearest-conditions-v1',passed=True,native_capture=False,
        capture_sha256=sha256(asset).hexdigest(),sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
        linked_image_sha256=reference[1]['derived_image_sha256'],counts=observed,results=data)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(observed))


if __name__=='__main__':
    main()
