# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast short normal F2XM1 with selected/full precision FDIV controls."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_divisor_exact import observe
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_division_exact_reference import DIVISORS, EXACT_FRACTIONS, FRACTION_MASK, INTEGER_BIT
from f2xm1_reference import PRECISIONS, relative_bounds
from f2xm1_tiny_precision_reference import evaluate as software_model
from rounding_reference import round_value

def pack(magnitude, exponent, pc, rc):
    if magnitude < 1:
        exponent -= 1
        magnitude *= 2
    fraction, carry, _, _ = round_value(magnitude, False, pc, rc)
    return (exponent+carry)<<64 | fraction


def mathematical(raw, pc, rc):
    low, high, bits, _ = relative_bounds(raw)
    exponent, fraction = raw >> 64, raw & FRACTION_MASK
    return sorted({pack(Fraction(fraction * endpoint, 1 << (63 + bits)), exponent, pc, rc)
                   for endpoint in (low, high)})


def plan():
    rng = Random(0x8087_2453)
    candidates={}
    for exponent in (2,3,17,127,1024,16318,16319,16320,16321,16365):
        anchors=sorted(EXACT_FRACTIONS | {INTEGER_BIT,INTEGER_BIT+1,FRACTION_MASK})
        samples=anchors+rng.sample(range(INTEGER_BIT,FRACTION_MASK), 10)
        for pc in (0,2):
            q=1<<(64-PRECISIONS[pc])
            for unit in rng.sample(range(INTEGER_BIT//q+2, (1<<64)//q-2), 4):
                # A half-grid of a normalized quotient reached from below 1.
                scaled=2*unit*q+q
                center=(scaled*DIVISORS[0])>>65
                samples.extend(v for v in (center-1,center,center+1) if INTEGER_BIT<=v<=FRACTION_MASK)
        for fraction in sorted(set(samples)):
            raw=exponent<<64 | fraction
            candidates[raw]=exponent
    for raw, exponent in sorted(candidates.items()):
        for rc in (0,1,2,3):
            yield dict(raw=f'{raw:020X}', exponent=exponent, rc=rc)


def control_word(pc,rc):
    return 0xff | pc<<8 | rc<<10


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path)
    out=cli.parse_args().output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_f2xm1_short_pc_control.py','tools/probe_f2xm1_divisor_exact.py',
           'tools/probe_f2xm1_division_boundary.py','verification/f2xm1_division_exact_reference.py',
           'verification/f2xm1_tiny_precision_reference.py','verification/rounding_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    counts={}
    results=[]
    for index, condition in enumerate(json.loads(frozen),1):
        raw, rc = int(condition['raw'],16), condition['rc']
        significand=raw & FRACTION_MASK
        exponent=condition['exponent']
        region='short' if exponent<=16319 else 'reconstruction-neighbor'
        tests={}
        original={}
        for pc in (0,2,3):
            setup=dict(condition,cw=f'{control_word(pc,rc):04X}')
            original[pc]=observe(reference,setup)
            quotients=[]
            for divisor in DIVISORS:
                answer=observe(reference,setup,divisor)
                ideal=pack(Fraction(significand,divisor),exponent,pc,rc)
                assert int(answer['result'],16)==ideal,(condition,pc,divisor,answer,hex(ideal))
                quotients.append(answer)
            tests[pc]=quotients
        for pc in (0,2,3):
            answer=original[pc]
            word=int(answer['result'],16)
            ideal=mathematical(raw,pc,rc)
            selected={int(t['result'],16) for t in tests[pc]}
            full={int(t['result'],16) for t in tests[3]}
            fitted=software_model(raw,rc,pc)
            stats=counts.setdefault(f'{region}-pc{PRECISIONS[pc]}-rc{rc}',Counter())
            stats['cases']+=1
            stats['E8087-lower-PC-word']+=word in selected
            stats['E8087-full-PC-word']+=word in full
            stats['E8087-mathematical-word']+=word in ideal
            stats['E8087-off-PC-grid']+=bool(word & ((1 << (64-PRECISIONS[pc]))-1))
            if fitted['cycles'] and not fitted['unsupported']:
                stats['project-fitted-admitted']+=1
                stats['project-fitted-disagreement']+=fitted['data']!=word
            if selected==full and len(selected)==1:
                stats['both-precision-hypotheses-agree']+=1
                stats['matched-all-hypotheses']+=word in selected and word in ideal
            results.append(dict(condition,pc=pc,observed=answer,selected_division=tests[pc],full_division=tests[3],
                                ideal=[f'{v:020X}' for v in ideal],model_support=not fitted['unsupported']))
        if index%512==0:
            print(index,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    result=dict(schema='palim8087-f2xm1-short-precision-controls-v1',passed=True,native_capture=False,
                cases=len(results),sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=reference[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results), counts=counts)))


if __name__=='__main__':
    main()
