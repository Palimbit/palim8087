# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the masked-zero FPATAN boundary with fresh E8087 observations."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fpatan_underflow import masked_reference

J = 1 << 63
HALF_UNIT = Fraction(1, 1 << 16446)


def plan():
    rng = Random(0x8087_A700)
    for gap in (16444, 16445, 16446, 16447, 16448, 22000, 32762, 32763, 32764):
        operands = {(J, J), (2*J-1, 2*J-1), (J, 2*J-1), (2*J-1, J)}
        for _ in range(12):
            a = rng.randrange(J+8, 2*J-8)
            operands.update((a, a+delta) for delta in (-8, -2, -1, 0, 1, 2, 8))
            operands.add((a,rng.randrange(J,2*J)))
        for a, b in sorted(operands):
            power = rng.randint(gap-16382, 16383)
            x,y = normal(power,a-J),normal(power-gap,b-J)
            ratio = Fraction(b,a << gap)
            for rc in range(4):
                expected = masked_reference(ratio,rc)
                if expected and (rc != 0 or ratio != HALF_UNIT):
                    continue
                yield dict(operation='fpatan', x=f'{x:020X}', y=f'{y:020X}', gap=gap, rc=rc, um=1,
                           control=f'{0x3ff | rc<<10:04X}', underflow=True,
                           scope='half' if rc==0 and ratio==HALF_UNIT else 'zero',
                           expected=f'{expected:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    frozen=canonical_json(list(plan()))
    paths=[*SOURCE_FILES,'tools/probe_fpatan_underflow.py','tools/probe_fpatan_masked_zero.py']
    hashes=source_hashes(paths)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference(start=0x60010,segment_gap=64)
    results=[]
    counts=Counter()
    for row in json.loads(frozen):
        actual=observe(reference,row)
        if row['scope']=='zero':
            expected=(0,'7FFF',32)
        else:
            expected=(1,'BFFF',48)
        triple=int(actual['result'],16),actual['tag'],int(actual['sw'],16)&63
        counts[row['scope'],triple==expected]+=1
        results.append(dict(row,**actual))
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    summary={f'{region}-{"agree" if agreement else "different"}': count
             for (region,agreement),count in sorted(counts.items())}
    receipt=dict(schema='palim8087-fpatan-masked-zero-v1',passed=all(match for _,match in counts),
                 native_capture=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=reference[1]['derived_image_sha256'],summary=summary,results=results)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
