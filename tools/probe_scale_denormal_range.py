# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast FSCALE range rules for a canonical denormal against E8087 1.3."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from load_reference import encode_normal
from probe_scale_denormal_finite import J, SIGN, observe, row
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from scale_denormal_range_reference import evaluate_range

RANGE_SOURCES = (
    'tools/probe_scale_denormal_finite.py',
    'tools/probe_scale_denormal_range.py',
    'verification/scale_denormal_finite_reference.py',
    'verification/scale_denormal_range_reference.py',
    'verification/scale_nan_remainder_c2_reference.py',
    'verification/context_reference.py',
    'verification/load_reference.py',
)


def plan():
    rng = Random(0x8087_77)
    scales = (-32768, -24577, -24576, -130, -65, -64, -63, -62, -53, -52, -24,
              -23, -10, -2, Fraction(-5, 2), -1, 32765, 32766, Fraction(65533, 2), 32767)
    for idx, (scale, pc, rc, enable_range, pm, sign) in enumerate(
            product(scales, (0, 2, 3), range(4), range(2), range(2), (0, SIGN))):
        n = int(scale)
        scale_bit = 16 if n < 0 else 8
        cw = (0xdf & ~scale_bit) | enable_range * scale_bit | pm << 5 | pc << 8 | rc << 10
        ic = idx >> 1 & 1
        cut = -n + {0: 40, 2: 11, 3: 0}[pc]
        samples = [1, J - 1, rng.randrange(1, J)]
        if 0 < cut <= 63:
            mid = 1 << (cut - 1)
            samples.extend([max(1, mid - 1), mid, mid + 1])
        for i, magnitude in enumerate(dict.fromkeys(samples)):
            yield row(('U' if n < 0 else 'O' if n > 32765 else 'in') +
                      ('-masked' if enable_range else '-unmasked'),
                      magnitude | sign, encode_normal(Fraction(scale)), [2, 0],
                      cw | ic << 12, (idx+i)%8, (idx+3*i)%16)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, *RANGE_SOURCES))
    requests = list(plan())
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75f00, segment_gap=192)
    results, failures, counts = [], [], Counter()
    for request in requests:
        actual = observe(ref, request)
        a,b,cw = (int(request[key],16) for key in ('a','b','cw'))
        expected = evaluate_range(a,b,*request['tags'],cw)
        if expected is not None:
            data,tag,flags,_ = expected
            counts[request['family']]+=1
            if (f'{data:020X}',tag,flags)!=(actual['result'],actual['tag'],actual['flags']):
                failures.append(dict(request,observed=actual,expected=[f'{data:020X}',tag,flags]))
        else:
            counts['control-or-diagnostic']+=1
        results.append(dict(request,observed=actual))
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report = dict(schema='palim8087-fscale-denormal-range-software-v1', passed=not failures,
                  native_capture=False, plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'], sources_sha256=hashes,
                  counts=counts, results=results, failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,len(failures),'disagreements',flush=True)
    return int(bool(failures))


if __name__ == '__main__':
    raise SystemExit(main())
