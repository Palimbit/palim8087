# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast mathematically guaranteed masked FYL2X overflow for nonpower X."""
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
from fyl2x_general_overflow_reference import J, evaluate_with_general_overflow


def plan():
    rng=Random(0x8087_91FB)
    for distance,less_than_one,fraction_case,sy,pc,rc in product(
            range(1,14),range(2),range(3),range(2),(0,2,3),range(4)):
        integer_bound=(1 << distance)+fraction_case
        x_exp=-(integer_bound+1) if less_than_one else integer_bound
        x=normal(x_exp,(1,rng.randrange(1,J),J-1)[fraction_case])
        y=normal(16384-distance,(0,rng.randrange(J),J-1)[fraction_case],sy)
        expected,tag,flags,unsupported=evaluate_with_general_overflow(x,y,pc,rc)
        _,_,_,unmasked_unsupported=evaluate_with_general_overflow(x,y,pc,rc,False)
        assert not unsupported and unmasked_unsupported
        yield dict(operation='fyl2x',x=f'{x:020X}',y=f'{y:020X}',distance=distance,
                   control=f'{0xff | pc << 8 | rc << 10:04X}',
                   expected=f'{expected:020X}',expected_tag=f'{0x3fff | tag << 14:04X}',expected_flags=flags)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=[*SOURCE_FILES,'tools/probe_fyl2x_general_overflow.py',
           'verification/fyl2x_general_overflow_reference.py','verification/fyl2x_power_two_reference.py']
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    rows=[]
    counts=Counter()
    for r in json.loads(frozen):
        measured=observe(ref,r)
        assert measured['result']==r['expected'] and measured['tag']==r['expected_tag'],(r,measured)
        assert int(measured['sw'],16)&0x383f==0x3800|r['expected_flags'],(r,measured)
        counts[r['distance']]+=1
        rows.append(dict(r,**measured))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-fyl2x-general-masked-overflow-v1',passed=True,native_capture=False,
                 counts=counts,sources_sha256=hashes,results=rows,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=ref[1]['derived_image_sha256'])
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(len(rows),flush=True)


if __name__=='__main__':
    main()
