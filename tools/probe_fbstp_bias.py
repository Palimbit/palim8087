# SPDX-License-Identifier: GPL-3.0-or-later
"""Bound any constant FBSTP bias compatible with thresholds measured in E8087."""
import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fbstp_midpoints import CANONICALIZE, J, MAXIMUM, capture, input_grid

from f2xm1_reference import rank
from load_reference import decode_extended, encode_normal


def raw_at(position):
    exponent, remainder = divmod(position,J)
    return (exponent<<64) | (J+remainder)


def threshold(reference, whole, sign):
    # The upper endpoint can be the first out-of-range rounded integer.
    low = rank(encode_normal(F(4*whole+1,4)))
    high = rank(encode_normal(F(4*whole+3,4)))

    def raised(position):
        word = raw_at(position)
        observed = capture(reference, dict(angle=f'{word|(sign<<79):020X}',control='03FF'))
        if not int(observed['sw'],16)&1:
            assert observed['magnitude'] in (whole,whole+1), observed
            return observed['magnitude'] == whole+1
        assert whole == MAXIMUM, observed
        return True

    assert not raised(low) and raised(high)
    checks=2
    while high-low>1:
        middle=(low+high)//2
        if raised(middle):
            high=middle
        else:
            low=middle
        checks+=1
    assert not raised(low) and raised(high)
    return raw_at(low),raw_at(high),checks+2


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    folder=args.output.resolve()
    if not is_build_output(folder,ROOT) or folder.exists():
        parser.error('new output directory under build required')
    folder.mkdir(parents=True)
    values=sorted({row['center_integer'] for row in input_grid().values()})
    plan=canonical_json(dict(centers=values,signs=[0,1],cw='03FF'))
    hashes=source_hashes([*CANONICALIZE,'tools/probe_fbstp_bias.py'])
    (folder/'plan.json').write_bytes(plan)
    reference=load_reference()
    rows=[]
    for n in values:
        for sign in (0,1):
            low,high,checks=threshold(reference,n,sign)
            low_value,high_value=decode_extended(low),decode_extended(high)
            rows.append(dict(whole=n,sign=sign,low=f'{low:020X}',high=f'{high:020X}',checks=checks,
                             lower_bias=str(n+1-high_value),upper_bias_exclusive=str(n+1-low_value)))
        if len(rows)%12==0:
            print(f'{len(rows)}/{2*len(values)} thresholds',flush=True)
    low=max(F(row['lower_bias']) for row in rows)
    high=min(F(row['upper_bias_exclusive']) for row in rows)
    small_dyadic=None
    if low<high:
        for n in range(1,81):
            scale=1<<n
            numerator=-((-low*scale)//1)
            candidate=F(numerator,scale)
            if low<=candidate<high:
                small_dyadic=str(candidate)
                break
    assert source_hashes(hashes)==hashes and (folder/'plan.json').read_bytes()==plan
    result=dict(schema='palim8087-fbstp-software-bias-v1',passed=True,
                plan_sha256=hashlib.sha256(plan).hexdigest(),
                sources_sha256=hashes,linked_image_sha256=reference[1]['derived_image_sha256'],
                native_capture=False,original_bias_qualified=False,rtl_changed=False,
                fixed_bias_interval=[str(low),str(high)],empty_interval=low>=high,
                first_small_dyadic=small_dyadic, thresholds=rows)
    (folder/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps({k:v for k,v in result.items() if k in
                      ('fixed_bias_interval','empty_interval','first_small_dyadic')}),flush=True)


if __name__ == '__main__':
    main()
