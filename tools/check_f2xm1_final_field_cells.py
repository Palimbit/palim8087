# SPDX-License-Identifier: GPL-3.0-or-later
"""Own final N/D field projections and exact inverse correction cells.

The normalized68 N and normalized67 D are laboratory coordinates, not a
decoded native register layout. Closed target cells deliberately retain ties.
"""
import argparse
import hashlib
import itertools
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'verification'), str(ROOT / 'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator
from check_f2xm1_residual_pairs import cell


def coordinate(value, bits):
    unit = m.F(2) ** (m.exponent_of(value) - bits + 1)
    word = value / unit
    assert word.denominator == 1 and 1 << (bits-1) <= word < 1 << bits
    return int(word), unit


def projection(word, unit, low_bits, mask):
    return ((word & ~((1 << low_bits)-1)) | (word & mask)) * unit


def correction_groups(rows, family):
    groups = defaultdict(list)
    for r in rows:
        key = {'global': (), 'last_factor': (r['q'][0],), 'N_low4': (r['nw'] & 15,),
               'N_low4_last': (r['nw'] & 15, r['q'][0]),
               'N_low4_D_low3': (r['nw'] & 15, r['dw'] & 7),
               'N_low4_last_D_low3': (r['nw'] & 15, r['q'][0], r['dw'] & 7)}[family]
        groups[key].append(r)
    certificates = []
    for key, group in sorted(groups.items()):
        lo = max(group, key=lambda r: r['lower'])
        hi = min(group, key=lambda r: r['upper'])
        empty = lo['lower'] > hi['upper']
        if empty:
            # Two closed necessary intervals alone already contradict.
            assert max(lo['lower'], hi['lower']) > min(lo['upper'], hi['upper'])
        certificates.append(dict(key=list(key), inputs=len(group), excluded=empty,
                                 lower=str(lo['lower']), upper=str(hi['upper']),
                                 lower_witness=lo['angle'], upper_witness=hi['angle']))
    return dict(family=family, groups=len(groups),
                excluded_groups=sum(c['excluded'] for c in certificates),
                uniform_rule_excluded=any(c['excluded'] for c in certificates),
                certificates=certificates)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT / 'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    source = ROOT / 'evidence/f2xm1-residual-pair-observations.json'
    capture = json.loads(source.read_text())
    assert capture['capture_checks_passed'] and capture['frozen_before_capture']
    for path, expected_hash in capture['source_git_lf_sha256'].items():
        assert hashlib.sha256((ROOT/path).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == expected_hash
    rows = []
    cell_checks = 0
    for pair in capture['pairs']:
        r, q = m.reduction(int(pair['angle'], 16))
        assert q and list(q) == pair['decisions']
        n = m.quantize(r, 64, 'nearest')
        d = denominator(n)
        for i in reversed(q):
            n = m.quantize(n + (n+d)/(1 << i), 68, 'floor')
        nw, nu = coordinate(n, 68)
        dw, du = coordinate(d, 67)
        low, high = cell(int(pair['previous_result'], 16))
        baseline_result = f'{m.packet(n/d):020X}'
        assert baseline_result == pair['predicted_original']
        # Verify both nearest-even tie decisions independently of the closed
        # outer-cell convention used by the necessary correction intervals.
        target = int(pair['previous_result'], 16)
        target_word = target & ((1 << 64)-1)
        target_exp = target >> 64
        previous = target-1 if target_word > 1 << 63 else ((target_exp-1) << 64) | ((1 << 64)-1)
        following = target+1 if target_word < (1 << 64)-1 else ((target_exp+1) << 64) | (1 << 63)
        assert m.packet(low) == (target if not target_word & 1 else previous)
        assert m.packet(high) == (target if not target_word & 1 else following)
        cell_checks += 2
        lower, upper = (low*d-n)/nu, (high*d-n)/nu
        for t in [m.F(1, 4), m.F(1, 2), m.F(3, 4)]:
            delta = lower + (upper-lower)*t
            assert f'{m.packet((n+delta*nu)/d):020X}' == pair['previous_result']
            cell_checks += 1
        assert (n+lower*nu)/d == low and (n+upper*nu)/d == high
        cell_checks += 2
        rows.append(dict(angle=pair['angle'], expected=pair['previous_result'],
                         n=n, d=d, nw=nw, nu=nu, dw=dw, du=du, q=q,
                         lower=lower, upper=upper))
    assert len(rows) == 440 and len({r['angle'] for r in rows}) == 440
    baseline = sum(f'{m.packet(r["n"]/r["d"]):020X}' == r['expected'] for r in rows)
    assert baseline == 419
    scores = []
    identities = 0
    for nmask, dmask in itertools.product(range(16), range(8)):
        failures = []
        for r in rows:
            n = projection(r['nw'], r['nu'], 4, nmask)
            d = projection(r['dw'], r['du'], 3, dmask)
            assert 0 < n <= r['n'] and 0 < d <= r['d']
            assert int(n/r['nu']) & ~15 == r['nw'] & ~15
            assert int(d/r['du']) & ~7 == r['dw'] & ~7
            identities += 2
            actual = f'{m.packet(n/d):020X}'
            if actual != r['expected']:
                failures.append(dict(angle=r['angle'], actual=actual, expected=r['expected']))
        scores.append(dict(n_mask=nmask, d_mask=dmask, matches=len(rows)-len(failures), failures=failures))
    best = max(s['matches'] for s in scores)
    groups = [correction_groups(rows, f) for f in
              ['global', 'last_factor', 'N_low4', 'N_low4_last', 'N_low4_D_low3', 'N_low4_last_D_low3']]
    diagnostics = [dict(angle=r['angle'], expected=r['expected'],
                        current=f'{m.packet(r["n"]/r["d"]):020X}',
                        numerator_word=str(r['nw']), denominator_word=str(r['dw']),
                        n_low4=r['nw'] & 15, d_low3=r['dw'] & 7,
                        last_factor=r['q'][0], correction_unit=str(r['nu']),
                        necessary_closed_delta=[str(r['lower']), str(r['upper'])])
                   for r in rows if f'{m.packet(r["n"]/r["d"]):020X}' != r['expected']]
    sources = ['tools/check_f2xm1_final_field_cells.py', 'tools/check_f2xm1_residual_pairs.py',
               'verification/f2xm1_residual_pair_reference.py', 'verification/f2xm1_tiny_precision_reference.py',
               'verification/f2xm1_short_product_reference.py', 'verification/f2xm1_reconstruction_words_reference.py',
               'verification/f2xm1_reconstruction_reference.py', 'verification/f2xm1_reciprocal_seed_reference.py',
               'verification/f2xm1_seed_constraints.py', 'verification/f2xm1_reference.py',
               'verification/f2xm1_tiny_interval_reference.py', 'verification/tangent_seed_reference.py',
               'verification/load_reference.py', 'verification/rounding_reference.py']
    result = dict(schema='palim8087-f2xm1-final-field-cells-v1', passed=True,
                  inputs=len(rows), baseline_matches=baseline, profiles=len(scores), best_matches=best,
                  scores=[{k: v for k, v in s.items() if k != 'failures'} for s in scores],
                  best_profiles=[s for s in scores if s['matches'] == best],
                  correction_families=groups, diagnostics=diagnostics,
                  rational_cell_checks=cell_checks, projection_checks=identities,
                  source_git_lf_sha256={s: hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources},
                  input_receipts_sha256={str(source): hashlib.sha256(source.read_bytes()).hexdigest()},
                  native_capture=False, original_controls_qualified=False, RTL_changed=False,
                  qualified_fix_selected=False,
                  qualification='Known440 factored inputs, unchanged reducer/short seed/floor68 recurrence. Final projections preserve top64 and mask low4 N/low3 D in own normalized coordinates. Inverse cells bound any additive delta in final normalized68 N ulps with fixed D; equal-key groups require one common real delta. Closed ties are conservative. No native field mapping, unseen-data validation, joint N/D correction exclusion or internal-seed equivalence claimed.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(inputs=len(rows), profiles=len(scores), baseline=baseline, best=best,
                          families=[{k: v for k, v in f.items() if k != 'certificates'} for f in groups],
                          checks=cell_checks+identities)))


if __name__ == '__main__':
    main()
