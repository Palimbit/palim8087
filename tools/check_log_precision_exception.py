# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the rounded logarithm result and software handler across PM and IEM."""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from build_storage import is_build_output
from log_range_reference import result
from probe_binary_transcendentals import OPCODES, SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fptan_precision import PrecisionMachine, display80, fp, real80, word
from probe_log_exponent58 import operands
from probe_log_signed_holdout import normal_state

SCHEMA = 'palim8087-log-precision-exception-v1'
FAMILIES = (
    (-78, Fraction(1), True),
    (-68, Fraction(3, 2), False),
    (-64, Fraction(1), True),
    (-63, Fraction(1), False),
    (-52, Fraction(7, 4), True),
    (-32, Fraction(5, 4), False),
    (-31, Fraction(5, 4), True),
    (-24, Fraction(3, 2), False),
    (-17, Fraction(7, 4), True),
    (-16, Fraction(1), False),
    (-16, Fraction(7, 4), True),
)


class LogarithmMachine(PrecisionMachine):
    def interrupt(self, uc, number, user):
        if number == 0xf2:
            self.phase = 'logarithm'
            return
        return super().interrupt(uc, number, user)


def plan():
    for index, (exponent, magnitude, negative) in enumerate(FAMILIES):
        _, offset, whole = operands(exponent, magnitude, negative)
        arguments = [('fyl2xp1', offset)]
        if whole is not None:
            arguments.append(('fyl2x', whole))
        for (operation, x), pc, rc, pm, iem in product(arguments, (0, 2, 3), range(4), (0, 1), (0, 1)):
            y = normal(-62 if index % 2 else 41, 0x123456789ABCEFA, (index ^ rc) & 1)
            cw = 0x5f | pc << 8 | rc << 10 | pm << 5 | iem << 7
            yield operation, x, y, cw, exponent


def observe(reference, operation, x, y, cw):
    device = LogarithmMachine(reference)
    device.put(0x100, real80(f'{x:020X}'))
    device.put(0x120, real80(f'{y:020X}'))
    device.put(0x140, word(cw))
    body = (b'\xcd\xf6' + fp(0xd9, 0x2e, 0x140) + fp(0xdb, 0x2e, 0x120) + fp(0xdb, 0x2e, 0x100)
            + b'\xcd\xf2' + fp(0xd9, OPCODES[operation]) + b'\xcd\xf3' + fp(0xdd, 0x36, 0x160))
    device.run(body)
    saved = device.get(0x160, 94)
    return dict(result=display80(saved[14:24]), sw=f'{int.from_bytes(saved[2:4], "little"):04X}',
                tag=f'{int.from_bytes(saved[4:6], "little"):04X}',
                saved_control=f'{int.from_bytes(saved[:2], "little"):04X}', events=device.events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output below build required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/check_log_precision_exception.py',
                            'tools/probe_log_exponent58.py', 'tools/probe_log_signed_holdout.py',
                            'verification/log_pc53_reference.py', 'verification/log_precision_reference.py',
                            'verification/log_range_reference.py'))
    reference = load_reference(start=0x9a900, segment_gap=224)
    results, failures = [], []
    counts = Counter()
    for operation, x, y, cw, exponent in plan():
        pm, iem = bool(cw & 0x20), bool(cw & 0x80)
        expected = result(x, y, operation == 'fyl2xp1', cw | 0x20)
        assert expected is not None
        row = dict(operation=operation, x=f'{x:020X}', y=f'{y:020X}', control=f'{cw:04X}',
                   exponent=exponent, **observe(reference, operation, x, y, cw))
        results.append(row)
        counts[f'PM{int(pm)}/IEM{int(iem)}'] += 1
        counts['handler_events'] += len(row['events'])
        expected_events = [] if pm or iem else ['logarithm']
        if (row['result'] != f'{expected:020X}' or row['saved_control'] != row['control']
                or not normal_state(row) or row['events'] != expected_events):
            failures.append(dict(row, expected=f'{expected:020X}', expected_events=expected_events))
    assert source_hashes(hashes) == hashes
    report = dict(schema=SCHEMA, native_capture=False, sources_sha256=hashes, counts=counts,
                  linked_image_sha256=reference[1]['derived_image_sha256'], results=results, failures=failures)
    output.mkdir(parents=True)
    (output/'result.json').write_bytes(canonical_json(report) + b'\n')
    print(len(results), dict(counts), len(failures), failures[:3], flush=True)
    assert not failures


if __name__ == '__main__':
    main()
