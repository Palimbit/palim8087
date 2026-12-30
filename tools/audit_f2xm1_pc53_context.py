# SPDX-License-Identifier: GPL-3.0-or-later
"""Distinguish the PC53 E8087 register encoding from a destination-store artifact."""
import argparse
from collections import defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_minimum_exponent import capture
from f2xm1_reference import relative_bounds
from load_reference import decode_extended

J=1<<63


def exact_bounds(raw):
    low,high,bits,_=relative_bounds(raw)
    angle=decode_extended(raw)
    return angle*Fraction(low,1<<bits),angle*Fraction(high,1<<bits)


def analyse(rows):
    grouped=defaultdict(list)
    for row in rows:
        raw=int(row['raw'],16)
        if raw in (0,1<<79):
            continue
        word=int(row['observed'],16)
        low,high=exact_bounds(raw)
        v=decode_extended(word)
        grouped[row['pc'],bool(row['factors']),bool(word&J)].append((v/high,v/low,row))
    summary=[]
    for (pc,factors,integer_bit),group in sorted(grouped.items()):
        min_ratio=min(a for a,b,r in group)
        max_ratio=max(b for a,b,r in group)
        max_error=max(max(abs(r[0]-1),abs(r[1]-1)) for r in group)
        if pc==2 and not factors:
            assert not integer_bit and min_ratio>Fraction(1249,10000) and max_ratio<Fraction(1251,10000)
        summary.append(dict(pc=pc,has_factors=factors,integer_bit=integer_bit,rows=len(group),
                            measured_to_math_lower=float(min_ratio),measured_to_math_upper=float(max_ratio),
                            relative_error_upper=float(max_error)))
    return summary


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw_data=args.capture.read_bytes()
    data=json.loads(raw_data)
    assert data['passed'] and not data['native_capture']
    hashes=source_hashes([*data['source_git_lf_sha256'],'tools/audit_f2xm1_pc53_context.py',
                          'tools/probe_f2xm1_minimum_exponent.py','verification/load_reference.py'])
    rng=Random(0x8087_5353)
    pc53=[x for x in data['results'] if x['pc']==2]
    inputs=[]
    for factor in (False,True):
        words=sorted({r['raw'] for r in pc53 if bool(r['factors'])==factor})
        inputs.extend((x,factor) for x in rng.sample(words,14))
    requested=[dict(raw=x,factors=factor,pc=pc,rc=rc,cw=f'{0xff|pc<<8|rc<<10:04X}')
               for (x,factor),(pc,rc) in product(inputs,product((0,2,3),range(4)))]
    out.mkdir(parents=True)
    plan=canonical_json(requested)
    (out/'plan.json').write_bytes(plan)
    ref=load_reference()
    paired=[]
    for item in requested:
        direct=capture(ref,item)
        context=capture(ref,item,True)
        assert direct==context and int(direct['sw'],16)&0x383f==0x3820 and direct['tag']=='3FFF'
        exponent=int(direct['result'][:4],16)
        sig=int(direct['result'][4:],16)
        normalized=bool(sig&J)
        assert exponent and normalized==(item['pc']!=2 or item['factors'])
        paired.append(dict(item,**direct,normalized=normalized,save_and_store_equal=True))
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==plan
    report=dict(schema='palim8087-f2xm1-pc53-context-v1',passed=True,native_capture=False,
                plan_sha256=sha256(plan).hexdigest(),input_sha256=sha256(raw_data).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=ref[1]['derived_image_sha256'],summary=analyse(data['results']),
                save_store_pairs=len(paired),results=paired)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(report['summary'],report['save_store_pairs'],flush=True)


if __name__=='__main__':
    main()
