# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast the precision-specific subnormal bounds of masked FYL2XP1."""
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
from probe_fyl2xp1_masked_near_zero import J, near_zero

NEAREST_SUM_LIMIT={0:-16409,2:-16438,3:-16449}


def plan():
    rng=Random(0x8087_1F950)
    for pc,rc in product(NEAREST_SUM_LIMIT, range(4)):
        limit=NEAREST_SUM_LIMIT[pc]+int(rc!=0)
        for e_sum in (limit-7,limit-1,limit):
            exponents=(-16382,e_sum+16382,e_sum//2,rng.randint(-16382,e_sum+16382))
            for ex,sx,sy,pattern in product(sorted(set(exponents)),range(2),range(2),range(3)):
                ey=e_sum-ex
                x=normal(ex,(0,J-1,rng.randrange(J))[pattern],sx)
                y=normal(ey,(0,J-1,rng.randrange(J))[pattern],sy)
                value,tag,flags=near_zero(sx^sy,pc,rc)
                yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc,
                           exponent_sum=e_sum,control=f'{0xff | pc<<8 | rc<<10:04X}',
                           expected=f'{value:020X}',expected_tag=f'{0x3fff|(tag<<14):04X}',expected_flags=flags)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=[*SOURCE_FILES,'tools/probe_fyl2xp1_pc_underflow.py','tools/probe_fyl2xp1_masked_near_zero.py']
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    counts=Counter()
    rows=[]
    for request in json.loads(frozen):
        actual=observe(ref,request)
        assert actual['result']==request['expected'] and actual['tag']==request['expected_tag'],(request,actual)
        assert int(actual['sw'],16)&0x383f==0x3800|request['expected_flags'],(request,actual)
        counts[f'{request["pc"]}/{request["rc"]}']+=1
        rows.append(dict(request,**actual))
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-fyl2xp1-masked-precision-boundary-v1',passed=True,native_capture=False,
                 counts=counts,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=ref[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(len(rows),flush=True)


if __name__=='__main__':
    main()
