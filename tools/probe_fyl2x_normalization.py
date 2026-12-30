# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze a directed FYL2X normalization corpus and compare with E8087."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from random import Random
from itertools import product
from pathlib import Path
import json

from build_storage import is_build_output
from check_log_precision_exception import observe
from f2xm1_reconstruction_reference import exponent_of
from fyl2x_normalization_reference import J, SQRT2_SPLIT, components, factor
from log_tiny_boundary_reference import rounded_cell
from log_tiny_normal_reference import DIVISION, MASK
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_precision import near_boundary

SEED = 0x80876367
EXPS = (-16382, -16000, -128, -7, -2, -1, 0, 1, 2, 7, 128, 16000, 16383)


def predict(x, y, cw, *, sticky=True):
    pc, rc = cw >> 8 & 3, cw >> 10 & 3
    c = factor(x, pc, sticky=sticky)
    sign = (c < 0) ^ bool(y >> 79)
    c = abs(c)
    mode = magnitude_rc(sign, rc)
    precision = DIVISION[pc][2]
    p = c.numerator * (y & MASK)
    shift = p.bit_length() - precision
    base = (y >> 64 & 32767) + p.bit_length() - c.denominator.bit_length() - 63
    cell, c1 = rounded_cell(p << 64, shift+64, mode)
    carry = int(cell == 1 << precision)
    tag, flags = '3FFF', 32
    if base + carry <= 0 and cw & 16:
        before = cell >> (1 - base)
        cell, _ = rounded_cell(p << 64, shift+65-base, mode)
        c1 = int(cell > before)
        flags |= 16 if mode in (0, 3) else 0
        tag = 'BFFF' if cell else '7FFF'
        base = 0
    else:
        cell >>= carry
        base += carry
        if base <= 0:
            flags |= 16
            base += 0x6000
    assert 0 <= base < 32767
    return sign << 79 | base << 64 | cell << (64 - precision), flags, tag, c1


def cases():
    rng = Random(SEED)
    for e, pc, rc in product(EXPS, (0, 2, 3), range(4)):
        sigs = (J + 1, J + (J >> 15), SQRT2_SPLIT - 1, SQRT2_SPLIT, SQRT2_SPLIT+1, 2*J-1,
                rng.randrange(J, SQRT2_SPLIT), rng.randrange(SQRT2_SPLIT, 2*J))
        for i,sig in enumerate(sigs):
            x = normal(e, sig-J)
            integer, delta = components(x)
            val = factor(x, pc)
            sy = rng.randrange(2)
            cw = 0x4f | pc << 8 | rc << 10 | rng.randrange(4) << 4 | rng.randrange(2) << 7
            mode = magnitude_rc((val < 0) ^ sy, rc)
            depend = near_boundary(abs(val), rng, pc, mode) if i < 6 else rng.randrange(J,2*J)
            bias = rng.choice((1,2,32748,16383)) if i >= 6 else rng.randrange(14000,18000)
            y = normal(bias-16383, depend-J, sy)
            expected, flags, tag, c1 = predict(x,y,cw)
            events = ['logarithm'] if flags & ~cw and not cw & 128 else []
            yield dict(operation='fyl2x', x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}',
                       exponent=e, folded_exponent=exponent_of(abs(delta)), integer=integer, sample=i,
                       predicted=f'{expected:020X}', flags=flags, c1=c1, tag_expected=tag, expected_events=events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_fyl2x_normalization.py',
                            'tools/check_log_precision_exception.py', 'tools/probe_log_precision.py',
                            'verification/fyl2x_normalization_reference.py', 'verification/log_factor_fixed.py',
                            'verification/log_precision_reference.py'))
    plan = canonical_json(list(cases()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(plan)
    ref = load_reference(start=0x75f00, segment_gap=240)
    results, counts = [], Counter()
    for r in json.loads(plan):
        x,y,cw=(int(r[k],16) for k in ('x','y','control'))
        obs=observe(ref,'fyl2x',x,y,cw)
        matched=(obs['result']==r['predicted'] and obs['tag']==r['tag_expected']
                 and int(obs['sw'],16)&0x3a3f==0x3800|r['flags']|r['c1']<<9
                 and obs['events']==r['expected_events'] and obs['saved_control']==r['control'])
        results.append(dict(r,**obs,matched=matched))
        counts['vectors']+=1
        counts['failures']+=not matched
        if not matched and counts['failures']<=4:print(results[-1],flush=True)
        if len(results)%256==0:print(counts,flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==plan
    report=dict(schema='palim8087-fyl2x-normalization-v1', counts=counts, results=results,
                passed=not counts['failures'], native_capture=False, source_sha256=hashes,
                plan_sha256=sha256(plan).hexdigest(), linked_image_sha256=ref[1]['derived_image_sha256'])
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts)


if __name__ == '__main__':
    main()

