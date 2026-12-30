# SPDX-License-Identifier: GPL-3.0-or-later
"""Own split fraction/low-field latch hypotheses, not translated microcode."""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'verification'), str(ROOT/'tools')]
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator
from check_f2xm1_factor_transfers import SCALE, integer, packet


def initial(value, policy):
    if policy == 'rounded64':
        return integer(m.quantize(value, 64, 'nearest'))
    unit = m.F(2)**(m.exponent_of(value)-66)
    w, tail = divmod(value, unit)
    return integer((int(w) | int(bool(tail)))*unit)


def fields(value, bits, exponent, jam):
    drop = SCALE+exponent-bits+1
    assert drop >= 0
    word, tail = divmod(value, 1 << drop)
    if jam:
        word |= int(bool(tail))
    return word, drop


def evaluate(n, decisions, bits, anchor, jam, latch):
    # Both widths preserve the upper64 of their own coordinate; the low4
    # variant is NOT an assertion of four physical rounding bits.
    low_bits = bits-64
    mask = (1 << low_bits)-1
    previous = (n >> max(0, n.bit_length()-bits)) & mask
    for i in reversed(decisions):
        assert n % (1 << i) == 0
        exact = n+((n+(1 << SCALE)) >> i)
        exponent = exact.bit_length()-1-SCALE if anchor == 'normalized' else -i
        word, drop = fields(exact, bits, exponent, jam)
        fresh = word & mask
        if latch == 'fresh':
            low = fresh
        elif latch == 'held':
            low = previous
        elif latch == 'cleared':
            low = 0
        else:
            assert latch == 'sticky-history'
            low = fresh | (previous & 1)
        n = ((word & ~mask) | low) << drop
        previous = low
    return n


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    capture = ROOT/'evidence/f2xm1-residual-pair-observations.json'
    old = json.loads(capture.read_text())
    assert old['capture_checks_passed'] and old['frozen_before_capture']
    for s, h in old['source_git_lf_sha256'].items():
        assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == h
    prepared = {}
    checks = 0
    for entry, returned in itertools.product(['RNE64', 'exact-residue'], ['rounded64', 'GRS67']):
        rows = []
        for pair in old['pairs']:
            r, q = m.reduction(int(pair['angle'], 16))
            r64 = m.quantize(r, 64, 'nearest')
            value = (r64 if entry == 'RNE64' else r)/denominator(r64)
            n = initial(value, returned)
            assert packet(n, 1 << SCALE) == f'{m.packet(value):020X}'
            checks += 1
            rows.append((pair['angle'], pair['previous_result'], n, q))
        prepared[entry, returned] = rows
    scores = []
    best = -1
    best_profiles = []
    for (entry, returned), rows in prepared.items():
        for bits, anchor, jam, latch in itertools.product([67, 68], ['normalized', 'factor'], [False, True],
                                                           ['fresh', 'held', 'cleared', 'sticky-history']):
            failures = []
            for angle, expected, n, q in rows:
                result = packet(evaluate(n, q, bits, anchor, jam, latch), 1 << SCALE)
                if result != expected:
                    failures.append(dict(angle=angle, expected=expected, actual=result))
            score = dict(entry=entry, returned=returned, bits=bits, anchor=anchor, jam=jam, latch=latch,
                         matches=len(rows)-len(failures))
            scores.append(score)
            if score['matches'] > best:
                best = score['matches']
                best_profiles = []
            if score['matches'] == best:
                best_profiles.append(dict(**score, failures=failures))
    # Independent rational validation of alignment, prefix and tail retention.
    field_checks = 0
    for rows in prepared.values():
        for _, _, n, q in rows:
            for i in q:
                exact = m.F(n, 1 << SCALE)+(m.F(n, 1 << SCALE)+1)/(1 << i)
                for bits, exponent, jam in itertools.product([67, 68], [-i, m.exponent_of(exact)], [False, True]):
                    word, drop = fields(integer(exact), bits, exponent, jam)
                    unit = m.F(2)**(exponent-bits+1)
                    whole, tail = divmod(exact, unit)
                    expected = int(whole) | (int(bool(tail)) if jam else 0)
                    assert word == expected and m.F(1 << drop, 1 << SCALE) == unit
                    field_checks += 1
    sources = ['tools/check_f2xm1_return_latches.py', 'tools/check_f2xm1_factor_transfers.py',
               'verification/f2xm1_short_product_reference.py', 'verification/f2xm1_reconstruction_words_reference.py',
               'verification/f2xm1_reconstruction_reference.py', 'verification/f2xm1_reciprocal_seed_reference.py',
               'verification/f2xm1_seed_constraints.py', 'verification/f2xm1_reference.py',
               'verification/f2xm1_tiny_interval_reference.py', 'verification/tangent_seed_reference.py',
               'verification/load_reference.py', 'verification/rounding_reference.py']
    result = dict(schema='palim8087-f2xm1-return-latches-v1', passed=True, factored_inputs=440,
                  profiles=len(scores), best_matches=best, scores=scores, best_profiles=best_profiles,
                  initial_RNE_identity_checks=checks, rational_field_checks=field_checks,
                  source_git_lf_sha256={s: hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources},
                  input_receipts_sha256={str(capture): hashlib.sha256(capture.read_bytes()).hexdigest()},
                  native_capture=False, original_controls_qualified=False, RTL_changed=False, qualified_fix_selected=False,
                  qualification='Own uniform pre-loop scalar quotient plus independent low-field latches. Fixed own reducer and short D from RNE64 residue; N may retain exact residue. Held means raw low-field latch, not exact numeric-tail conservation across scale. Jammed bits are bit-pattern hypotheses, not exact real intervals. Neither J14 control semantics nor implicit scales are decoded; no microprogram translated. Factored corpus only; seed paths and fresh inputs not qualified.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(profiles=len(scores), best=best, total=440,
                         controls=[{k: v for k, v in s.items() if k != 'failures'} for s in best_profiles])))


if __name__ == '__main__':
    main()
