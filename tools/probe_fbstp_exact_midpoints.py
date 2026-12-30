# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe FBSTP exact-divisor midpoints and nearby nonzero remainders."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from fbstp_fractional_reference import BINARY_MODULUS, DECIMAL_MODULUS, packed_bcd
from load_reference import encode_normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fbstp_midpoints import CANONICALIZE, capture

PERIOD = 5**18


def closest(exponent, cell, offset):
    """Match the quotient's low cell bits, with a specific nonzero residue."""
    span = 1 << (exponent - 46)
    target = cell * PERIOD // span + offset
    base = target * pow(2, exponent - 107, PERIOD) % PERIOD
    low = 1 << exponent
    high = min(1 << (exponent + 1), DECIMAL_MODULUS)
    rank = -(-(low + 1 - base) // PERIOD)
    return base + rank * PERIOD if base + rank * PERIOD < high else None


def plan():
    rng = Random(0x8087_FB57)
    for exponent in range(52, 60):
        ground = 1 << exponent
        ceiling = min(1 << (exponent + 1), DECIMAL_MODULUS)
        first = ground // PERIOD + 1
        limit = (ceiling - 1) // PERIOD
        ranks = {first, first + 1, (first + limit) // 2, limit - 1, limit}
        ranks.update(rng.sample(range(first + 2, limit - 1), 17))
        for index, rank in enumerate(sorted(ranks)):
            n = rank * PERIOD
            raw = encode_normal(Fraction(2 * n - 1, 2))
            assert raw >> 64 == 16383 + exponent
            controls = product((0, 2, 3), range(4), range(2)) if index in (0, len(ranks) - 1) else [(3, 0, index % 2)]
            for pc, rc, sign in controls:
                yield recipe(n, raw, exponent, pc, rc, sign, 'exact')
        cells = (0, 1, (1 << (exponent - 51)) - 1, 1 << (exponent - 51))
        for cell, delta in product(sorted(set(cells)), (1, 2, 3)):
            n = closest(exponent, cell, delta)
            if n is None:
                continue
            raw = encode_normal(Fraction(2*n - 1, 2))
            assert raw >> 64 == 16383 + exponent
            for sign in (0, 1):
                yield recipe(n, raw, exponent, 3, 0, sign, 'retained' if cell < cells[-1] else 'outside')
    raw = encode_normal(Fraction(2 * DECIMAL_MODULUS - 1, 2))
    yield recipe(DECIMAL_MODULUS, raw, 59, 3, 0, 0, 'invalid')


def recipe(n, raw, exponent, pc, rc, sign, family):
    quotient, remainder = divmod(n * BINARY_MODULUS, DECIMAL_MODULUS)
    assert (not remainder) == (family in ('exact', 'invalid'))
    tail = quotient & ((1 << (exponent - 46)) - 1)
    if family in ('exact', 'retained'):
        assert tail < 1 << (exponent - 51)
    return dict(angle=f'{raw | sign << 79:020X}', control=f'{0xff | pc << 8 | rc << 10:04X}',
                n=n, exponent=exponent, family=family, remainder=remainder, tail=tail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*CANONICALIZE, 'verification/fbstp_fractional_reference.py',
                            'tools/probe_fbstp_exact_midpoints.py', 'tools/check_e8087_revision_controls.py'))
    requests = list(plan())
    assert len({(row['angle'], row['control']) for row in requests}) == len(requests)
    frozen = canonical_json(requests)
    out.mkdir(parents=True)
    (out / 'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75b00, segment_gap=192)
    intake = json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    prior = hybrid_reference(intake, 0x7d000, 128)
    rows, failures, counts = [], [], Counter()
    for row in requests:
        observed = capture(ref, row)
        raw = int(row['angle'], 16)
        flags = int(observed['sw'], 16) & 63
        family = row['family']
        counts[family] += 1
        assert int(observed['sw'], 16) & 0x3800 == 0 and observed['tag'] == 'FFFF'
        if family == 'invalid':
            assert flags == 1 and int(observed['bcd'], 16) >> 64 == 0xffff
        elif family == 'retained':
            assert flags == 0 and observed['sign'] == raw >> 79
            counts['retained-bump'] += observed['magnitude'] == row['n']
        else:
            assert flags == 0
            if int(observed['bcd'], 16) != packed_bcd(raw):
                failures.append(dict(row, observed=observed))
            if family == 'exact':
                assert packed_bcd(raw) == ((raw >> 79) << 79) | int(f"{row['n']:018d}", 16)
        versions = {'1.3': observed}
        if family != 'exact' or int(row['control'], 16) == 0x03ff:
            alternative = capture(prior, row)
            versions['1.1'] = alternative
            counts['revision-repeats'] += 1
            if family in ('exact','outside') and alternative != observed:
                failures.append(dict(row, observed=observed, alternative=alternative))
            if alternative != observed:
                counts[f'{family}-version-difference'] += 1
        rows.append(dict(row, **observed, versions=versions))
    assert source_hashes(hashes) == hashes and (out / 'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fbstp-exact-midpoints-v1', passed=not failures, native_capture=False,
                  plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes, counts=counts,
                  linked_image_sha256={'1.3': ref[1]['derived_image_sha256'], '1.1': prior[1]['derived_image_sha256']},
                  results=rows, failures=failures)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')
    print(counts, len(failures), 'discrepancies', flush=True)


if __name__ == '__main__':
    main()
