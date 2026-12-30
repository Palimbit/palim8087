# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze and verify a fresh E8087 FBSTP bank including quotient-lattice neighbors."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_fbstp_midpoints import CANONICALIZE, capture
from probe_fbstp_bias import rank, raw_at
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fbstp_fractional_reference import DECIMAL_MODULUS,boundary,packed_bcd
from tangent_seed_reference import encode

J=1<<63


def input_plan():
    rng=Random(0x8087_BC79)
    numbers={1,2,3,4,5,11,12,13,17,99,100,101,DECIMAL_MODULUS}
    numbers.update((1<<e)+d for e,d in product(range(2,60),(-1,0,1))
                   if (1<<e)+d<DECIMAL_MODULUS)
    numbers.update(rng.randrange(1,DECIMAL_MODULUS) for _ in range(128))
    values={}
    for number in sorted(numbers):
        center=rank(encode(boundary(number),3,0))
        for d in range(-2,3):
            values[raw_at(center+d)]='decimal threshold'
    for exponent in (-16382,-1024,-128,-64,-17,-4,-3,-2,-1,0,1,15,31,47,58,59,60,120):
        for index in range(12):
            word=((exponent+16383)<<64)|J|rng.getrandbits(63)
            values.setdefault(word,'random magnitude')
    for i,(raw,group) in enumerate(sorted(values.items())):
        for sign in (0,1):
            word=raw|(sign<<79)
            expected=packed_bcd(word)
            pc=(0,2,3)[i%3]
            for rc in range(4) if i%123==0 else (i%4,):
                yield dict(angle=f'{word:020X}',control=f'{0xff|(pc<<8)|(rc<<10):04X}',
                           group=group,predicted=f'{expected:020X}' if expected is not None else None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*CANONICALIZE,'tools/probe_fbstp_bias.py',
        'tools/probe_fbstp_fractional_profile.py','verification/fbstp_fractional_reference.py'])
    selection=list(input_plan())
    plan=canonical_json(selection)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(plan)
    reference=load_reference()
    results=[]
    counts=Counter()
    for i,row in enumerate(selection,start=1):
        actual=capture(reference,row)
        flags=int(actual['sw'],16)&63
        ok=(flags==1 and actual['magnitude'] is None if row['predicted'] is None
            else flags==0 and actual['bcd']==row['predicted'])
        counts[row['group'],ok]+=1
        results.append(dict(row,**actual))
        if i%480==0:
            print(f'{i}/{len(selection)}',flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==plan
    summary=[dict(group=group,matches=ok,rows=n) for (group,ok),n in sorted(counts.items())]
    report=dict(schema='palim8087-fbstp-fractional-software-v1',
        passed=all(row['matches'] for row in summary),native_capture=False,
        plan_sha256=sha256(plan).hexdigest(),sources_sha256=hashes,
        linked_image_sha256=reference[1]['derived_image_sha256'],summary=summary,results=results)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
