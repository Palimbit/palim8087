# SPDX-License-Identifier: GPL-3.0-or-later
"""FYL2XP1 software comparison for masked results below half a full subnormal."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J=1 << 63


def near_zero(sign,pc,rc):
    directed=rc in (1,2)
    outward=directed and rc==(1 if sign else 2)
    lsb={0:1 << 40,2:1 << 11,3:1}[pc]
    return (sign << 79) | (lsb if outward else 0), (2 if outward else 1), (32 if directed else 48)


def plan():
    rng=Random(0x8087_F950)
    for exponent_sum in (-16449,-16450,-16451,-16512,-20000,-32000,-32764):
        for xe in sorted({-16382,exponent_sum+16382,exponent_sum//2}):
            ye=exponent_sum-xe
            for sx,sy,pc,rc,edge in product(range(2),range(2),(0,2,3),range(4),range(3)):
                x=normal(xe,(0,J-1,rng.randrange(J))[edge],sx)
                y=normal(ye,(0,J-1,rng.randrange(J))[edge],sy)
                value,tag,flags=near_zero(sx^sy,pc,rc)
                yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc,
                           exponent_sum=exponent_sum,control=f'{0xff|pc<<8|rc<<10:04X}',
                           expected=f'{value:020X}',expected_tag=f'{0x3fff|(tag<<14):04X}',expected_flags=flags)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=[*SOURCE_FILES,'tools/probe_fyl2xp1_masked_near_zero.py']
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    counts=Counter()
    rows=[]
    for row in json.loads(frozen):
        actual=observe(ref,row)
        assert actual['result']==row['expected'] and actual['tag']==row['expected_tag'],(row,actual)
        assert int(actual['sw'],16)&0x383f==0x3800|row['expected_flags'],(row,actual)
        counts[row['exponent_sum']]+=1
        rows.append(dict(row,**actual))
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fyl2xp1-masked-near-zero-v1',passed=True,native_capture=False,
                counts=counts,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(rows),flush=True)


if __name__=='__main__':
    main()
