# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture the quarter boundaries that distinguish two F2XM1 roundings."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_nearest_boundary_reference import admission, nearest_choices, product_interval, rounding_direction
from f2xm1_nearest_underflow_reference import MATH_SPAN, NORMAL_PRODUCT, mathematical_bounds, nearest_units
from f2xm1_reference import PRECISIONS
from f2xm1_tiny_interval_reference import LOWER, UPPER

# The top 64 bits of the project's exact ln(2) interval, aligned to Q72.
COARSE = (UPPER >> 8) << 8
FAMILIES = ('quarter', 'half-minus-full', 'half', 'half-plus-full', 'three-quarters')


def ceildiv(value, denominator):
    return -(-value // denominator)


def plan():
    rng = Random(0x8087_1124)
    for pc in (0, 2):
        quantum = 1 << (136 - PRECISIONS[pc])
        first_fraction = 1 << 63
        last_fraction = ceildiv(NORMAL_PRODUCT, UPPER) - 1
        min_unit = first_fraction * UPPER // quantum + 1
        max_unit = last_fraction * LOWER // quantum - 1
        samples = {}

        def around(threshold, family, radius):
            for coefficient in (COARSE, LOWER, UPPER, UPPER + 1):
                center = ceildiv(threshold, coefficient)
                for fraction in range(center - radius, center + radius + 1):
                    if first_fraction <= fraction <= last_fraction:
                        samples[fraction] = family

        for parity in range(2):
            for unit in rng.sample(range(min_unit + ((min_unit ^ parity) & 1), max_unit, 2), 18):
                edges = (quantum // 4, quantum // 2 - (1 << 70), quantum // 2,
                         quantum // 2 + (1 << 70), 3 * quantum // 4)
                for edge, family in zip(edges, FAMILIES):
                    around(unit * quantum + edge, family, 2)
        around(NORMAL_PRODUCT - quantum // 4, 'early-promotion', 32)
        for index, (fraction, family) in enumerate(sorted(samples.items())):
            pm, iem = index & 1, (index >> 1) & 1
            control = 0x5f | (pc << 8) | (pm << 5) | (iem << 7)
            yield dict(raw=f'{MATH_SPAN | fraction:020X}', cw=f'{control:04X}', pc=pc, rc=0,
                       pm=pm, iem=iem, family=family, repeat=index % 137 == 0)


def observe(reference, row):
    raw, pc = int(row['raw'], 16), row['pc']
    observed = capture(reference, row)
    if row['repeat']:
        assert capture(reference, row, True) == observed
    status = int(observed['sw'], 16)
    word = int(observed['result'], 16)
    shift = 64 - PRECISIONS[pc]
    assert status & 0x383f == 0x3830
    assert observed['tag'] == 'BFFF'
    assert observed['events'] == ([] if row['pm'] or row['iem'] else ['f2xm1'])
    assert word & ((1 << shift) - 1) == 0
    selected = admission(raw, pc, 0)
    direction = rounding_direction(raw, pc, 0, selected)
    if selected is not None:
        assert mathematical_bounds(raw, pc) == (word, word) and selected == word
        assert direction is None or direction == (status >> 9) & 1
    lower, upper, quantum = product_interval(raw, pc)
    coarse_product = (raw & (MATH_SPAN - 1)) * COARSE
    coarse_candidates = nearest_choices(coarse_product, quantum)
    coarse_first = nearest_units(coarse_product, 1 << 71) * (1 << 71)
    return dict(row, **observed, flags=48, candidate=f'{selected:020X}' if selected is not None else None,
                c1=direction, coarse_first_64_eq=nearest_units(coarse_first, quantum) << shift == word,
                coarse_direct_eq=coarse_candidates[0] << shift == word,
                coarse_twice_eq=coarse_candidates[1] << shift == word,
                first=f'{min(nearest_choices(lower, quantum)) << shift:020X}',
                last=f'{max(nearest_choices(upper, quantum)) << shift:020X}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    output = parser.parse_args().output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_double_round.py',
             'tools/probe_f2xm1_minimum_exponent.py', 'verification/f2xm1_nearest_boundary_reference.py',
             'verification/f2xm1_nearest_underflow_reference.py', 'verification/f2xm1_tiny_interval_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    results = [observe(reference, row) for row in json.loads(frozen)]
    selected_stats = {}
    for pc in (0, 2):
        rows = [row for row in results if row['pc'] == pc]
        accepted = [row for row in rows if row['candidate'] is not None]
        selected_stats[pc] = dict(cases=len(rows), selected=len(accepted),
            c1_known=sum(row['c1'] is not None for row in accepted), repeats=sum(row['repeat'] for row in rows),
            by_family=dict(Counter(row['family'] for row in rows)),
            accepted_by_family=dict(Counter(row['family'] for row in accepted)),
            coarse_disagrees={key: sum(not row[key] for row in accepted)
                              for key in ('coarse_first_64_eq', 'coarse_direct_eq', 'coarse_twice_eq')})
    assert source_hashes(files) == hashes and (output/'plan.json').read_bytes() == frozen
    receipt = dict(schema='palim8087-f2xm1-double-round-v1', passed=True, native_capture=False,
                   counts=selected_stats, plan_sha256=sha256(frozen).hexdigest(),
                   sources_sha256=hashes, linked_image_sha256=reference[1]['derived_image_sha256'], results=results)
    (output/'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps(selected_stats))


if __name__ == '__main__':
    main()
