# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate neighboring binary divisors and PC64 first rounding in F2XM1."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_division_boundary import EXP, INT, LIFT, RECIPROCAL_LOW, observe
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_nearest_underflow_reference import nearest_units
from f2xm1_reference import PRECISIONS


def rounded_quotient(numerator, denominator):
    whole, remainder = divmod(numerator, denominator)
    return whole + (2 * remainder > denominator or
                    2 * remainder == denominator and whole % 2 == 1)


def split_word(significand, divisor, pc):
    intermediate = rounded_quotient(significand << 64, divisor)
    shift = 64 - PRECISIONS[pc]
    unit = 1 << (shift + 1)
    rounded = nearest_units(intermediate, unit)
    return intermediate, rounded << shift, rounded - intermediate // unit


def plan():
    rng = Random(0x8087_6000)
    for pc in (0, 2):
        quantum = 1 << (65 - PRECISIONS[pc])
        low = ((INT + 1) << 64) // (RECIPROCAL_LOW * quantum) + 1
        high = ((RECIPROCAL_LOW - 1) << 64) // (RECIPROCAL_LOW * quantum) - 1
        found = {}
        for parity in range(2):
            for n in rng.sample(range(low + ((low ^ parity) & 1), high, 2), 256):
                # For even n the second operation leaves its exact midpoint
                # at n. For odd n it rounds up at that midpoint.
                transition = n * quantum + quantum // 2 + (n % 2 == 0)
                center = ((2 * transition - 1) * RECIPROCAL_LOW) >> 65
                for sig in range(center-2, center+3):
                    if not INT < sig < RECIPROCAL_LOW:
                        continue
                    floor = split_word(sig, RECIPROCAL_LOW, pc)
                    ceiling = split_word(sig, RECIPROCAL_LOW + 1, pc)
                    if floor[1] != ceiling[1]:
                        found.setdefault(parity, {})[sig] = (floor, ceiling)
            assert len(found[parity]) >= 64
            for sig in rng.sample(sorted(found[parity]), 64):
                expected = found[parity][sig]
                yield dict(raw=f'{EXP|sig:020X}', pc=pc, cw=f'{0xff|pc<<8:04X}', parity=parity,
                           candidate=[dict(lifted_fraction=f'{a:016X}', result=f'{b:020X}', c1=c) for a,b,c in expected])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    output = cli.parse_args().output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_divisor_bits.py', 'tools/probe_f2xm1_division_boundary.py',
             'tools/probe_f2xm1_minimum_exponent.py', 'verification/f2xm1_nearest_underflow_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    counts = Counter()
    rows = []
    for case in json.loads(frozen):
        raw, pc = int(case['raw'], 16), case['pc']
        observed = capture(reference, case)
        status = int(observed['sw'], 16)
        assert observed['tag'] == 'BFFF' and status & 63 == 48 and not observed['events']
        alternatives = {}
        for label, expected in zip(('floor','ceiling'),case['candidate']):
            alt = observe(reference, raw, pc, label, LIFT, 3)
            alternatives[label] = alt
            match = observed['result'] == alt['word'] and (status >> 9) & 1 == alt['c1']
            counts[(pc,label,'same-as-f2xm1')] += match
            counts[(pc,label,'exact-lifted')] += alt['precalculated'] == '0020' + expected['lifted_fraction']
            counts[(pc,label,'exact-final')] += alt['word'] == expected['result'] and alt['c1'] == expected['c1']
        counts[(pc,'pairs','E8087-alternatives-distinct')] += alternatives['floor']['word'] != alternatives['ceiling']['word']
        rows.append(dict(case, f2xm1=observed, alternatives=alternatives))
    assert source_hashes(files) == hashes and (output/'plan.json').read_bytes() == frozen
    stats = {f'PC{pc}-{label}-{kind}': n for (pc,label,kind),n in sorted(counts.items())}
    receipt = dict(schema='palim8087-f2xm1-divisor-bits-v1', passed=True, native_capture=False,
                   counts=stats, plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                   linked_image_sha256=reference[1]['derived_image_sha256'], results=rows)
    (output/'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps(dict(cases=len(rows), counts=stats)))


if __name__ == '__main__':
    main()
