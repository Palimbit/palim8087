# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the full FSCALE denormal exponent-word boundary in two E8087 runtimes."""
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
from scale_denormal_finite_reference import evaluate
from scale_denormal_range_reference import evaluate_range

BOUNDARY = (-32768, -32767, -30000, -24579, -24578, -24577, -24576, -24575)


def plan():
    rng = Random(0x80876000)
    for i, exponent in enumerate(range(-32768, -24576)):
        sign = SIGN if i&1 else 0
        cw = 0xcf | (0,2,3)[i%3]<<8 | (i>>1&3)<<10 | (i>>3&1)<<5 | (i>>4&1)<<12
        yield row('all-factors',rng.randrange(1,J)|sign,encode_normal(Fraction(exponent)),
                  [2,0],cw,(i>>2)%8,(i>>5)%16)

    for i,(exponent,sign,pc,rc,pm) in enumerate(product(BOUNDARY,(0,SIGN),(0,2,3),range(4),range(2))):
        cw = 0xcf | pc<<8 | rc<<10 | pm<<5 | (i>>2&1)<<12
        for j,word in enumerate((1,0x5555555555555555,J-1)):
            yield row('boundary',word|sign,encode_normal(Fraction(exponent)),[2,0],cw,(i+j)%8,(i+2*j)%16)

    fractions = (Fraction(-131071,4),Fraction(-120001,4),Fraction(-49157,2),
                 Fraction(-98311,4),Fraction(-98305,4))
    for i,(factor,sign,pc,rc,dm) in enumerate(product(fractions,(0,SIGN),(0,2,3),range(4),range(2))):
        cw = 0xed | dm<<1 | pc<<8 | rc<<10
        yield row('fractional' if dm else 'D-before-U',(J-3)|sign,encode_normal(factor),
                  [2,0],cw,i%8,(i//2)%16)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES,*RANGE_SOURCES,
                            'tools/probe_scale_exponent_word.py','tools/check_e8087_revision_controls.py'))
    requests = list(plan())
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75f00,segment_gap=192)
    intake = json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    prior = hybrid_reference(intake,0x7d000,128)
    results, failures, version_deltas, counts = [], [], [], Counter()
    for i,request in enumerate(requests):
        a,b,cw = (int(request[key],16) for key in ('a','b','cw'))
        data,tag,flags,_ = evaluate_range(a,b,*request['tags'],cw) or evaluate(a,b,*request['tags'],cw)
        expected = (f'{data:020X}',tag,flags)
        actual = observe(ref,request)
        counts[request['family']]+=1
        if expected != (actual['result'],actual['tag'],actual['flags']):
            failures.append(dict(request,observed=actual,expected=expected))
        row_result = dict(request,observed=actual)
        if i%31==0 or request['family']!='all-factors':
            # Runtime 1.1 clears C1/C2 when restoring a context. Compare
            # identical admissible images in both releases.
            common = dict(request,cc=request['cc'] & ~6)
            current = actual if common==request else observe(ref,common)
            assert (current['result'],current['tag'],current['flags'])==expected
            other = observe(prior,common)
            counts['runtime-1.1-repeated']+=1
            if (other['result'],other['tag'],other['flags'])!=expected:
                version_deltas.append(dict(common,current=current,earlier=other,expected=expected))
            row_result['earlier_runtime']={'input_cc':common['cc'],**other}
        results.append(row_result)

    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report = dict(schema='palim8087-fscale-exponent-word-software-v1',passed=not failures,
                  native_capture=False,plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256={'1.3':ref[1]['derived_image_sha256'],'1.1':prior[1]['derived_image_sha256']},
                  sources_sha256=hashes,counts=counts,results=results,failures=failures,version_deltas=version_deltas)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,len(failures),'disagreements,',len(version_deltas),'earlier runtime differences',flush=True)
    return int(bool(failures))


if __name__=='__main__':
    raise SystemExit(main())
