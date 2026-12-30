# SPDX-License-Identifier: GPL-3.0-or-later
"""Own coupled exact-residue entry and final quotient-transfer hypotheses.

The denominator stays on the frozen short-product/RNE64-residue contract.
No quotient field width is identified with a physical 8087 register here.
"""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator


def cut(value, unit, mode):
    n, d = (value/unit).as_integer_ratio()
    word, tail = divmod(n, d)
    if mode == 'nearest':
        word += 2*tail > d or (2*tail == d and word & 1)
    elif mode == 'ceil':
        word += bool(tail)
    elif mode == 'odd':
        word |= bool(tail)
    else:
        assert mode == 'floor'
    return word*unit


def division_grs_check(value):
    """Own integer quotient64 + two extra bits + nonzero remainder certificate.

    Generic positive normalized division, not original F2XM1 RC selection.
    """
    exponent = m.exponent_of(value)
    numerator, divisor = (value/m.F(2)**(exponent-65)).as_integer_ratio()
    quotient66, remainder = divmod(numerator, divisor)
    significand = quotient66 >> 2
    guard, round_bit, sticky = (quotient66 >> 1) & 1, quotient66 & 1, bool(remainder)
    inexact = bool(guard or round_bit or sticky)
    assert inexact == (value != m.quantize(value, 64, 'floor'))
    for rc, mode in enumerate(['nearest', 'floor', 'ceil', 'floor']):
        increment = (guard and (round_bit or sticky or significand & 1)) if rc == 0 else (inexact and rc == 2)
        rounded = (significand+int(increment))*m.F(2)**(exponent-63)
        assert rounded == m.quantize(value, 64, mode)
        if not rc:
            assert m.packet(rounded) == m.packet(value)
    return 4


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    inputs = [ROOT/'evidence'/f'{name}.json' for name in [
        'f2xm1-reference', 'f2xm1-precision-domain', 'f2xm1-reconstruction-observations',
        'f2xm1-seed-followup', 'f2xm1-seed-alias-capture', 'f2xm1-reconstruction-words-followup',
        'f2xm1-quadratic32-followup', 'f2xm1-short-product-followup']]
    rows = {}
    for source in inputs:
        for row in json.loads(source.read_text())['results']:
            if row['pc'] != 3 or row['rc'] != 0 or not 16320 <= int(row['angle'], 16) >> 64 <= 16382:
                continue
            if row['angle'] in rows:
                assert rows[row['angle']]['result'] == row['result']
            rows[row['angle']] = row
    assert len(rows) == 2322
    prepared = {}
    rational_step_checks = 0
    for entry in ['RNE64', 'exact-residue']:
        states = []
        for angle, row in rows.items():
            r, q = m.reduction(int(angle, 16))
            r64 = m.quantize(r, 64, 'nearest')
            d = denominator(r64)
            n = r64 if entry == 'RNE64' else r
            for i in reversed(q):
                exact = n+(n+d)/(1 << i)
                n = m.quantize(exact, 68, 'floor')
                assert 0 <= exact-n < m.F(2)**(m.exponent_of(exact)-67)
                rational_step_checks += 1
            value = n/d
            states.append(dict(angle=angle, expected=row['result'], value=value, n=n,
                               factored=bool(q), factors=list(q)))
        prepared[entry] = states
    assert sum(s['factored'] for s in prepared['RNE64']) == 440
    baseline_bad = {s['angle'] for s in prepared['RNE64'] if f'{m.packet(s["value"]):020X}' != s['expected']}
    assert len(baseline_bad) == 21
    grs_checks = sum(division_grs_check(s['value']) for states in prepared.values() for s in states)
    for sig, tail, exponent in itertools.product([1 << 63, (1 << 63)+1, (1 << 64)-1],
            [m.F(0), m.F(1, 4), m.F(1, 2), m.F(1, 2)+m.F(1, 1 << 128), m.F(3, 4)], [-127, 0, 16]):
        grs_checks += division_grs_check((sig+tail)*m.F(2)**(exponent-63))
    scores = []
    best = -1
    best_profiles = []
    odd_identities = 0
    quantizer_checks = 0
    controls = [(None, 0, 'exact')]+list(itertools.product(['quotient', 'numerator'], range(64, 73),
                                                                            ['floor', 'nearest', 'ceil', 'odd']))
    for entry, states in prepared.items():
        for anchor, bits, mode in controls:
            failures = []
            seed_failures = 0
            for s in states:
                value = s['value']
                if anchor:
                    exponent = m.exponent_of(value if anchor == 'quotient' else s['n'])
                    unit = m.F(2)**(exponent-bits+1)
                    rounded = cut(value, unit, mode)
                    # Independent normalized Fraction quantizer at the effective precision.
                    effective = bits+m.exponent_of(value)-exponent
                    if mode != 'odd':
                        assert rounded == m.quantize(value, effective, mode)
                        quantizer_checks += 1
                    elif effective >= 66:
                        assert m.packet(rounded) == m.packet(value)
                        odd_identities += 1
                else:
                    rounded = value
                actual = f'{m.packet(rounded):020X}'
                if actual != s['expected']:
                    failures.append(dict(angle=s['angle'], expected=s['expected'], actual=actual,
                                         factors=s['factors']))
                    seed_failures += not s['factored']
            score = dict(entry=entry, anchor=anchor, bits=bits, mode=mode,
                         matches=len(states)-len(failures), seed_failures=seed_failures,
                         factored_matches=440-(len(failures)-seed_failures),
                         prior_21_corrected=21-sum(f['angle'] in baseline_bad for f in failures),
                         newly_broken=sum(f['angle'] not in baseline_bad for f in failures),
                         isolated_factor_failures=sum(len(f['factors']) == 1 for f in failures))
            if not anchor:
                score['failures'] = failures
            scores.append(score)
            if score['matches'] > best:
                best = score['matches']
                best_profiles = []
            if score['matches'] == best:
                best_profiles.append({**score, 'failures': failures})
    baseline = next(s for s in scores if s['entry'] == 'RNE64' and not s['anchor'])
    assert baseline['matches'] == 2301 and baseline['seed_failures'] == 0
    sources = ['tools/check_f2xm1_seed_tail_final.py', 'verification/f2xm1_short_product_reference.py',
               'verification/f2xm1_reconstruction_words_reference.py', 'verification/f2xm1_reconstruction_reference.py',
               'verification/f2xm1_reciprocal_seed_reference.py', 'verification/f2xm1_seed_constraints.py',
               'verification/f2xm1_reference.py', 'verification/f2xm1_tiny_interval_reference.py',
               'verification/tangent_seed_reference.py', 'verification/load_reference.py', 'verification/rounding_reference.py']
    result = dict(schema='palim8087-f2xm1-seed-tail-final-v1', passed=True, inputs=len(rows),
                  factored_inputs=440, profiles=len(scores), baseline_matches=baseline['matches'],
                  best_matches=best, scores=scores, best_profiles=best_profiles,
                  rational_step_checks=rational_step_checks, normalized_quantizer_checks=quantizer_checks,
                  odd_RNE64_identity_checks=odd_identities,
                  generic_positive_division_GRS_RC_checks=grs_checks,
                  source_git_lf_sha256={s: hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() for s in sources},
                  input_receipts_sha256={str(s): hashlib.sha256(s.read_bytes()).hexdigest() for s in inputs},
                  native_capture=False, original_controls_qualified=False, RTL_changed=False,
                  qualified_fix_selected=False,
                  qualification='Known2322 PC3/RC0 software inputs. N entry exact residue or RNE64, D frozen from RNE64 short product, floor68 factors, final quotient exact or cut64..72 using quotient/numerator exponent before final RNE64 packing. Own coordinate hypotheses, no native helper/control decode. Calibration only; no independent new capture or selected fix.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(profiles=len(scores), best=best, total=len(rows),
                          best_controls=[{k: v for k, v in s.items() if k != 'failures'} for s in best_profiles])))


if __name__ == '__main__':
    main()
