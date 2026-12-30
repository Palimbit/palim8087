# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the expanded logarithm window against archived and fresh E8087 1.3 results."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from log_precision_reference import DIVISION_BITS, fields
from log_range_reference import FIRST_NEW_EXPONENT, MAX_EXPONENT, SCHEMA, result
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J
from probe_log_precision import near_boundary
from probe_log_signed_holdout import normal_state

SEED = 0x8087_3116_1201


def arguments(exponent, negative, rng):
    grid = 1 << (-exponent - negative)
    offset = rng.randrange(grid, J - grid) // grid * grid
    choices = {
        'aligned': J + offset,
        'above-grid': J + offset + 1,
        'largest-aligned': 2 * J - grid,
        'largest': 2 * J - 1,
    }
    if not negative:
        # The positive reduction divides m by 1+m*2^e and can cross 1.
        crossing = (J << -exponent) // ((1 << -exponent) - 1)
        choices.update({'below-reciprocal': crossing, 'above-reciprocal': crossing + 1})
    return choices.items()


def plan(seed):
    rng = Random(seed)
    for exponent, negative in product(range(FIRST_NEW_EXPONENT, MAX_EXPONENT + 1), (False, True)):
        for family, sig in arguments(exponent, negative, rng):
            offset, x, alternate = operands(exponent, Fraction(sig, J), negative)
            for pc, rc in product(DIVISION_BITS, range(4)):
                reduced, _, _, coefficient = fields(offset, *DIVISION_BITS[pc])
                scaled = coefficient * Fraction(2) ** (reduced - exponent)
                y_sign = (rc ^ negative) & 1
                near = near_boundary(scaled, rng, pc, magnitude_rc(y_sign ^ negative, rc))
                for displacement in (-1, 0, 1):
                    y_exp = 2 - 16383 - exponent if displacement == 0 else (127 if y_sign else -294)
                    y = normal(y_exp, near - J + displacement, y_sign)
                    cw = 0xff | pc << 8 | rc << 10
                    words = [('fyl2xp1', x)]
                    if alternate is not None:
                        words.append(('fyl2x', alternate))
                    for operation, raw_x in words:
                        yield dict(operation=operation, x=f'{raw_x:020X}', y=f'{y:020X}',
                                   control=f'{cw:04X}', exponent=exponent, family=family)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('previous', 'scout', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output below build required')

    files = (*SOURCE_FILES, 'tools/check_log_extended_range.py', 'tools/probe_log_precision.py',
             'tools/probe_log_exponent58.py', 'tools/probe_log_signed_holdout.py',
             'tools/probe_fyl2xp1_unit_factor.py', 'tools/probe_log_intermediate_coefficient.py',
             'verification/log_pc53_reference.py', 'verification/log_precision_reference.py',
             'verification/log_range_reference.py')
    hashes = source_hashes(files)
    inputs, captures = {}, {}
    for name, schema in (('previous', 'palim8087-log-extended-precision-v1'),
                         ('scout', 'palim8087-log-range-scout-v1')):
        raw = getattr(args, name).read_bytes()
        captures[name] = capture = json.loads(raw)
        assert capture['schema'] == schema and not capture['native_capture']
        assert source_hashes(capture['sources_sha256']) == capture['sources_sha256']
        inputs[name] = sha256(raw).hexdigest()

    previous, scout = captures['previous'], captures['scout']
    assert not previous['failures']
    archived = previous['archived'] + previous['holdout']
    new_archived = [row for row in scout['results'] if FIRST_NEW_EXPONENT <= row['e'] <= MAX_EXPONENT]
    assert set(row['e'] for row in new_archived) == set(range(FIRST_NEW_EXPONENT, MAX_EXPONENT + 1))
    archived.extend(new_archived)
    reference = load_reference(start=0x9d100, segment_gap=208)

    holdout, failures = [], []
    totals = {group: Counter() for group in ('archived', 'holdout')}
    for group, rows in (('archived', archived), ('holdout', plan(SEED))):
        for row in rows:
            x, y, cw = (int(row[key], 16) for key in ('x', 'y', 'control'))
            predicted = result(x, y, row['operation'] == 'fyl2xp1', cw)
            assert predicted is not None, row
            observation = row if group == 'archived' else dict(row, **observe(reference, row))
            if group == 'holdout':
                holdout.append(observation)
            totals[group][str((cw >> 8) & 3)] += 1
            if not normal_state(observation) or observation['result'] != f'{predicted:020X}':
                failures.append(dict(observation, predicted=f'{predicted:020X}', group=group))

    assert source_hashes(files) == hashes
    report = dict(schema=SCHEMA, native_capture=False, sources_sha256=hashes, inputs_sha256=inputs,
                  linked_image_sha256=reference[1]['derived_image_sha256'], seed=SEED, totals=totals,
                  prior_range_vectors=len(archived) - len(new_archived), scout_vectors=len(new_archived),
                  failures=failures, archived=archived, holdout=holdout)
    output.mkdir(parents=True)
    (output/'result.json').write_bytes(canonical_json(report) + b'\n')
    print({group: dict(n) for group, n in totals.items()}, len(failures), failures[:4], flush=True)
    assert not failures


if __name__ == '__main__':
    main()
