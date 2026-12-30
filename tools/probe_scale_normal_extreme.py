# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe unmasked FSCALE exponent exits with normal finite operands."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from load_reference import encode_normal
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from probe_scale_denormal_finite import J, SIGN, observe, row
from probe_scale_denormal_range import RANGE_SOURCES
from scale_reference import scale

EDGES = (-32767,-32766,-30000,-24578,-24577,-24576,-24575,-24574,
         0,1,32766,32767,57341,57342,57343,57344,57345,61440,65532,65533)


def limits(total):
    return max(1,total-32767),min(32766,total+32768)


def request(family,total,exponent,sign,sig,cw,i,tail=0):
    if exponent==total:
        exponent += 1 if exponent<32766 else -1
    n = total - exponent
    if tail:
        assert n!=-32768
    factor = Fraction(n) + (-tail if n<0 else tail)
    return dict(row(family,(exponent<<64)|sig|sign,encode_normal(factor),[0,0],cw,i%8,(i//3)%16),
                exponent_sum=total,factor=str(factor))


def plan():
    rng = Random(0x60008087)
    for low,high,label in ((-32767,-24576,'U-extreme'),(57343,65533,'O-extreme')):
        for i,total in enumerate(range(low,high+1,16)):
            pc = (0,2,3)[i%3]
            cw = (0xc7 | pc<<8 | (i>>1&3)<<10 | (i>>3&1)<<5 | (i>>4&1)<<12)
            yield request(label,total,rng.randint(*limits(total)),SIGN if i&1 else 0,
                          rng.randrange(J,2*J),cw,i)
    for i,(total,sign,pc,rc) in enumerate(product(EDGES,(0,SIGN),(0,2,3),range(4))):
        cw = 0xc7 | (i>>3&1)<<5 | pc<<8 | rc<<10
        for exponent,sig in sorted(set(zip(limits(total),(J,2*J-1)))):
            yield request('boundary',total,exponent,sign,sig,cw,i)
    fractional_totals = (-32766,-30000,-24578,-24577,-24576,-24575,57342,57343,57344,65533)
    for i,(total,sign,pc,rc) in enumerate(product(fractional_totals,(0,SIGN),(0,2,3),range(4))):
        cw = 0xc7 | (i>>2&1)<<5 | pc<<8 | rc<<10
        yield request('fractional',total,limits(total)[0],sign,J+1,cw,i,Fraction(3,4))


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES,*RANGE_SOURCES,
                            'tools/probe_scale_normal_extreme.py','tools/check_e8087_revision_controls.py',
                            'verification/scale_reference.py'))
    requests = list(plan())
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75f00,segment_gap=192)
    prior = hybrid_reference(json.loads((ROOT/'private/e8087/intake.json').read_bytes()),0x7d000,128)
    results, failures, version_deltas, counts = [], [], [], Counter()
    for i,req in enumerate(requests):
        a,b,cw = (int(req[k],16) for k in ('a','b','cw'))
        word,tag,flags,unsupported = scale(a,b,cw>>3&3,cw>>10&3)
        assert not unsupported
        expected = f'{word:020X}',tag,flags
        current = observe(ref,req)
        counts[req['family']]+=1
        if expected != (current['result'],current['tag'],current['flags']):
            failures.append(dict(req,observed=current,expected=expected))
        row_result = dict(req,observed=current)
        if i%17==0 or req['family']=='fractional':
            common = dict(req,cc=req['cc'] & ~6)
            latest = current if common==req else observe(ref,common)
            assert (latest['result'],latest['tag'],latest['flags'])==(current['result'],current['tag'],current['flags'])
            earlier = observe(prior,common)
            counts['runtime-1.1-repeated']+=1
            if (earlier['result'],earlier['tag'],earlier['flags'])!=expected:
                version_deltas.append(dict(common,current=latest,earlier=earlier,expected=expected))
            row_result['earlier_runtime']={'input_cc':common['cc'],**earlier}
        results.append(row_result)

    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report = dict(schema='palim8087-fscale-normal-extreme-software-v1',passed=not failures,
                  native_capture=False,plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256={'1.3':ref[1]['derived_image_sha256'],'1.1':prior[1]['derived_image_sha256']},
                  sources_sha256=hashes,counts=counts,results=results,failures=failures,version_deltas=version_deltas)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,len(failures),'disagreements,',len(version_deltas),'earlier runtime differences',flush=True)
    return int(bool(failures))


if __name__=='__main__':
    raise SystemExit(main())
