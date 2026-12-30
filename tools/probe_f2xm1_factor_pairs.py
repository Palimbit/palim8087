# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe two arguments differing by one exact reduction factor."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_f2xm1_residual_pairs import cell
from probe_f2xm1_neighborhood import (
    BASELINE, ROOT, canonical_json, load_reference, observe, source_hashes,
)

from f2xm1_reference import canonical
from f2xm1_residual_pair_reference import decode_normal
from f2xm1_reconstruction_reference import exponent_of
from f2xm1_reconstruction_words_reference import constants, packet, quantize, reduction

RECENT = 'evidence/f2xm1-neighborhood-analysis.json'
SOURCES = (
    'tools/probe_f2xm1_factor_pairs.py',
    'tools/check_f2xm1_residual_pairs.py',
)
J = 1 << 63


def local_reduce(raw):
    if raw >> 64 >= 16320:
        return reduction(raw)
    # A positive normal this small is below the smallest generated log.
    return decode_normal(raw), ()


def verified_pair(before, after, index, log):
    if not before or not canonical(before) or not canonical(after):
        return None
    x, y = decode_normal(before), decode_normal(after)
    if x + log != y:
        return None
    residual, decisions = local_reduce(before)
    final_residual, final_decisions = local_reduce(after)
    if residual != final_residual or final_decisions != (index, *decisions):
        return None
    return dict(before=f'{before:020X}', after=f'{after:020X}', factor=index,
                prefix=list(decisions), residual=str(residual))


def make_plan(baseline, recent):
    logs = {r['index']: Fraction(r['word'] + 1, 1 << (66 + r['index'])) for r in constants()}
    first_phase = recent['scores']['previous']['changed']['q67-nearest']
    best_changes = {row['angle']: row['profile'] for row in first_phase}
    originals = {row['angle']: row for row in baseline['pairs']}
    witness = {}
    for angle, row in originals.items():
        before, after = row['predicted_original'], row['previous_result']
        if before == after and best_changes.get(angle, before) == after:
            continue
        raw = int(angle, 16)
        value = decode_normal(raw)
        factor = row['decisions'][0]
        remaining = value - logs[factor]
        if not remaining:
            continue
        low = packet(remaining)
        pair = verified_pair(low, raw, factor, logs[factor])
        if pair:
            witness[angle] = dict(pair, kind='witness',
                                  historical_mismatch=before != after,
                                  q67_mismatch=best_changes.get(angle, before) != after)
    assert witness

    rng = Random(0x8087F2C0)
    sample = {}
    for index in range(2, 17):
        for separation in (3, 4, 6):
            exponent = index + separation
            step = Fraction(1, 1 << (63 + exponent))
            in_quanta = logs[index] / step
            assert in_quanta.denominator == 1
            modulus = 1 << separation
            low_tail = -int(in_quanta) % modulus
            bucket = {}
            for _ in range(160):
                before = ((16383 - exponent) << 64) | J | (rng.getrandbits(63) & -modulus) | low_tail
                after = packet(decode_normal(before) + logs[index])
                pair = verified_pair(before, after, index, logs[index])
                if pair and pair['after'] not in originals:
                    bucket[pair['after']] = dict(pair, kind='sample', input_exponent_separation=separation)
                if len(bucket) == 20:
                    break
            assert len(bucket) == 20, (index, separation)
            sample.update(bucket)
    assert len(sample) == 900
    pairs = [*witness.values(), *sample.values()]
    requests = sorted({entry for pair in pairs for entry in (pair['before'], pair['after'])})
    return dict(witnesses=len(witness), samples=len(sample), pairs=pairs, requests=requests)


def round_to_odd(value, bits):
    unit = Fraction(2) ** (exponent_of(value) - bits + 1)
    word, low = divmod(value, unit)
    return (int(word) | int(bool(low))) * unit


def advance(y, factor, mode):
    operand = 1 + y
    if mode != 'exact':
        operand = quantize(operand, 67, 'floor')
    out = y + operand / (1 << factor)
    return round_to_odd(out, 67) if mode == 'shift-floor67-store-odd67' else out


def examine(pair, observed):
    before = observed[pair['before']]['result']
    after = observed[pair['after']]['result']
    input_low, input_high = cell(int(before, 16))
    out_low, out_high = cell(int(after, 16))
    factor = pair['factor']
    checks = {}
    for mode in ('exact', 'shift-floor67', 'shift-floor67-store-odd67'):
        low, high = advance(input_low, factor, mode), advance(input_high, factor, mode)
        for x in range(5):
            inner = input_low + (input_high - input_low) * Fraction(x, 4)
            assert low <= advance(inner, factor, mode) <= high
        # Closed outer bounds conservatively include all endpoints and do
        # not infer the unrounded value or a common internal path.
        gap = max(out_low - high, low - out_high)
        if gap > 0:
            checks[mode] = dict(gap=str(gap), direction='too-low' if high < out_low else 'too-high')
    return dict(before_result=before, after_result=after, exclusions=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')
    source = (ROOT / BASELINE).read_bytes()
    summary = (ROOT / RECENT).read_bytes()
    baseline, recent = json.loads(source), json.loads(summary)
    assert recent['baseline_sha256'] == hashlib.sha256(source).hexdigest()
    assert source_hashes(recent['source_git_lf_sha256']) == recent['source_git_lf_sha256']
    hashes = source_hashes([*recent['source_git_lf_sha256'], *SOURCES])
    plan = make_plan(baseline, recent)
    output.mkdir(parents=True)
    plan_path = output / 'plan.json'
    plan_raw = canonical_json(plan)
    plan_path.write_bytes(plan_raw)
    print(json.dumps(dict(witness_pairs=plan['witnesses'], new_pairs=plan['samples'],
                          requests=len(plan['requests']))), flush=True)
    ref = load_reference()
    results = {}
    for index, raw in enumerate(plan['requests'], start=1):
        results[raw] = observe(ref, raw)
        if index % 300 == 0:
            print(f'{index}/{len(plan["requests"])}', flush=True)
    witnesses, counts = {}, Counter()
    detail = []
    for row in plan['pairs']:
        result = examine(row, results)
        detail.append(result)
        kind = 'factored-prefix' if row['prefix'] else 'seed-only'
        counts[(row['kind'], kind, 'pairs')] += 1
        for mode in result['exclusions']:
            counts[(row['kind'], kind, mode)] += 1
        if row['kind'] == 'witness':
            witnesses[row['after']] = dict(row, **result)
    assert source_hashes(hashes) == hashes
    assert plan_path.read_bytes() == plan_raw
    assert (ROOT / BASELINE).read_bytes() == source and (ROOT / RECENT).read_bytes() == summary
    (output / 'observations.json').write_bytes(canonical_json(results) + b'\n')
    (output / 'detail.json').write_bytes(canonical_json(detail) + b'\n')
    report = dict(schema='palim8087-f2xm1-exact-factor-pairs-v1', passed=True,
                  plan_sha256=hashlib.sha256(plan_raw).hexdigest(),
                  sources_sha256=hashes, inputs_sha256={
                      BASELINE: hashlib.sha256(source).hexdigest(),
                      RECENT: hashlib.sha256(summary).hexdigest(),
                  }, observations_sha256=hashlib.sha256((output / 'observations.json').read_bytes()).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'],
                  detail_sha256=hashlib.sha256((output / 'detail.json').read_bytes()).hexdigest(),
                  pairs=len(plan['pairs']), distinct_requests=len(results),
                  counts={'/'.join(key): count for key, count in sorted(counts.items())},
                  arithmetic_checks=15 * len(plan['pairs']), witnesses=witnesses,
                  native_capture=False, numeric_rtl_enabled=False)
    (output / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps(report['counts']), flush=True)


if __name__ == '__main__':
    main()
