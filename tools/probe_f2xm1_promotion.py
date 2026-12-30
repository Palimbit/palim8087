# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit the entire modeled PC53 promotion interval and the PC24 endpoints."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_minimum_exponent import capture
from f2xm1_reference import PRECISIONS
from f2xm1_nearest_underflow_reference import MATH_SPAN,NORMAL_PRODUCT,limits,mathematical_bounds
from f2xm1_tiny_interval_reference import LOWER,UPPER


def ceildiv(value,denominator):
    return -(-value//denominator)


def plan():
    rng=Random(0x8087_F2EA)
    for pc in (0,2):
        half=1<<(135-PRECISIONS[pc])
        start=ceildiv(NORMAL_PRODUCT-half,LOWER)
        last=ceildiv(NORMAL_PRODUCT-MATH_SPAN,UPPER)-1
        software_normal=ceildiv(NORMAL_PRODUCT,UPPER)
        assert software_normal==ceildiv(NORMAL_PRODUCT,LOWER) and last+1==software_normal
        if pc==2:
            interior=set(range(start,last+1))
        else:
            interior=set(rng.sample(range(start+32,last-31),1024))
            interior.update(range(start,start+32))
            interior.update(range(last-31,last+1))
        for kind,words in (('before-promotion',range(start-8,start)),
                           ('promotion',sorted(interior)),
                           ('normal',range(last+1,last+9))):
            for index,significand in enumerate(words):
                cw=0xff|(pc<<8)
                raw=MATH_SPAN|significand
                yield dict(raw=f'{raw:020X}',cw=f'{cw:04X}',pc=pc,kind=kind,
                    repeat=index%97==0,interval_first=f'{MATH_SPAN|start:020X}',
                    interval_last=f'{MATH_SPAN|last:020X}',interval_length=last-start+1)


def verify(reference,row):
    raw,pc=int(row['raw'],16),row['pc']
    observed=capture(reference,row)
    word=int(observed['result'],16)
    flags=int(observed['sw'],16)&63
    kind=row['kind']
    if kind=='promotion':
        assert limits(raw,pc)==mathematical_bounds(raw,pc)==(1<<63,1<<63)
        assert word==1<<63 and observed['tag']=='BFFF' and flags==48
        assert (int(observed['sw'],16)>>9)&1
    elif kind=='before-promotion':
        assert 0<word<1<<63 and observed['tag']=='BFFF' and flags==48
    else:
        assert word>>64==1 and word&(1<<63) and observed['tag']=='3FFF' and flags==32
    if row['repeat']:
        assert capture(reference,row,True)==observed
        check=capture(reference,dict(row,cw=f'{int(row["cw"],16)&~16:04X}'))
        check_word=int(check['result'],16)
        assert check['tag']=='3FFF'
        assert check_word>>64==(1 if kind=='normal' else 0x6000)
        assert int(check['sw'],16)&63==(32 if kind=='normal' else 48)
    return dict(row,**observed)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',type=Path,required=True)
    args=cli.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new output below build required')
    hashes=source_hashes(['tools/probe_f2xm1_promotion.py','tools/probe_f2xm1_minimum_exponent.py',
        'tools/probe_f2xm1_neighborhood.py','tools/probe_f2xm1_reference.py','tools/run_e8087_reference.py',
        'verification/f2xm1_nearest_underflow_reference.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py'])
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    results=[verify(ref,row) for row in json.loads(frozen)]
    counts={}
    for pc in (0,2):
        selected=[r for r in results if r['pc']==pc]
        counts[str(pc)]=dict(by_class=dict(Counter(r['kind'] for r in selected)),
            interval={key:selected[0][key] for key in ('interval_first','interval_last','interval_length')},
            repeated=sum(r['repeat'] for r in selected))
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-f2xm1-promotion-v1',passed=True,native_capture=False,counts=counts,
        plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,
        linked_image_sha256=ref[1]['derived_image_sha256'],results=results)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(counts))


if __name__=='__main__':
    main()
