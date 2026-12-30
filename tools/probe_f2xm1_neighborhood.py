# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture F2XM1 neighborhoods and threshold controls with guarded E8087."""
import argparse
from collections import Counter
import hashlib
from itertools import combinations
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_reference import ExponentialMachine, load_reference, fp, word, real80, display80

from f2xm1_reference import ideal, rank
from f2xm1_reconstruction_words_reference import constants, F, packet, reduction
from f2xm1_short_product_reference import evaluate

ROOT = Path(__file__).resolve().parents[1]
BASELINE = 'evidence/f2xm1-residual-pair-observations.json'
CW = 0x03FF
RADIUS = 8

SOURCE_FILES = (
    'tools/build_storage.py',
    'tools/probe_f2xm1_neighborhood.py',
    'tools/probe_f2xm1_reference.py',
    'tools/probe_fptan_precision.py',
    'tools/run_e8087_reference.py',
    'verification/f2xm1_reference.py',
)


def canonical_json(value):
    return json.dumps(value, separators=(',', ':'), sort_keys=True).encode('ascii')


def source_hashes(paths):
    return {p: hashlib.sha256((ROOT / p).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
            for p in sorted(set(paths))}


def plan_capture(baseline):
    historical = {int(p['angle'], 16): p['previous_result'] for p in baseline['pairs']}
    witnesses = [int(p['angle'], 16) for p in baseline['pairs']
                 if p['previous_result'] != p['predicted_original']]
    assert len(historical) == 440 and len(witnesses) == 21
    logs = {row['index']: F(row['word'] + 1, 1 << (66 + row['index'])) for row in constants()}
    centers = [{'kind': 'witness', 'center': raw} for raw in witnesses]
    # A positive example for each pure threshold and selected combined
    # thresholds. Exclude index 1, whose threshold is outside the domain.
    mixed = [(i, j) for i, j in combinations(range(2, 17), 2)
             if (i + 3 * j) % 6 == 0]
    paths = [(i,) for i in range(2, 17)] + mixed
    for path in paths:
        anchor = sum(logs[i] for i in path)
        if anchor >= F(1, 2):
            continue
        centers.append({'kind': 'threshold', 'center': packet(anchor), 'path': list(path),
                        'anchor': str(anchor)})
    angles = set(historical)
    for row in centers:
        angles.update(range(row['center'] - RADIUS, row['center'] + RADIUS + 1))
    requests = []
    for raw in sorted(angles):
        residual, decisions = reduction(raw)
        model = evaluate(raw)['result']
        nearest = ideal(raw)
        requests.append(dict(angle=f'{raw:020X}', residual=str(residual), decisions=list(decisions),
                             model=model, nearest=f'{nearest:020X}', previous=historical.get(raw)))
    return dict(cw=f'{CW:04X}', radius=RADIUS, centers=centers, requests=requests,
                repeat_angles=[f'{raw:020X}' for raw in witnesses])


class TimedExponentialMachine(ExponentialMachine):
    """Record only the number of guest instructions between public markers."""

    def __init__(self, reference):
        super().__init__(reference)
        self.boundaries = {}

    def interrupt(self, uc, number, user):
        if number in (242, 243):
            assert number not in self.boundaries
            self.boundaries[number] = self.instructions
        return super().interrupt(uc, number, user)


def observe(reference, angle):
    machine = TimedExponentialMachine(reference)
    machine.put(0x100, real80(angle))
    machine.put(0x140, word(CW))
    body = (b'\xcd\xf6' + fp(0xd9, 0x2e, 0x140) + fp(0xdb, 0x2e, 0x100)
            + b'\xcd\xf2' + fp(0xd9, 0xf0) + b'\xcd\xf3' + fp(0xd9, 0x36, 0x160)
            + b'\xcd\xf4' + fp(0xdb, 0x3e, 0x110))
    run = machine.run(body)
    env = machine.get(0x160, 14)
    status = int.from_bytes(env[2:4], 'little')
    tags = int.from_bytes(env[4:6], 'little')
    assert int.from_bytes(env[:2], 'little') == CW
    assert status & 0x383F == 0x3820 and tags == 0x3FFF and not machine.events
    estimate = machine.boundaries[243] - machine.boundaries[242] - 1
    assert 0 < estimate < run['instructions']
    return dict(result=display80(machine.get(0x110, 10)), sw=f'{status:04X}',
                guest_f2xm1_instruction_count=estimate, **run)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')

    input_bytes = (ROOT / BASELINE).read_bytes()
    baseline = json.loads(input_bytes)
    assert baseline['capture_checks_passed'] and baseline['frozen_before_capture']
    assert source_hashes(baseline['source_git_lf_sha256']) == baseline['source_git_lf_sha256']
    plan = plan_capture(baseline)
    hashes = source_hashes([*baseline['source_git_lf_sha256'], *SOURCE_FILES])
    output.mkdir(parents=True)
    plan_path = output / 'plan.json'
    plan_data = canonical_json(plan)
    plan_path.write_bytes(plan_data)
    print(json.dumps(dict(requests=len(plan['requests']), centers=len(plan['centers']))), flush=True)

    reference = load_reference()
    alternate = load_reference(start=0x60010, segment_gap=64)
    actual = {}
    errors = Counter()
    for index, request in enumerate(plan['requests'], start=1):
        angle = request['angle']
        row = observe(reference, angle)
        if request['previous'] is not None:
            assert row['result'] == request['previous'], (request, row)
        errors[(request['previous'] is not None, row['result'] == request['model'])] += 1
        # Reject an unexpected format independently of any profile equality.
        assert abs(rank(int(row['result'], 16)) - rank(int(request['nearest'], 16))) <= 3
        actual[angle] = row
        if index % 250 == 0:
            print(f'{index}/{len(plan["requests"])}', flush=True)
    repeats = {}
    for angle in plan['repeat_angles']:
        second = observe(alternate, angle)
        assert second == actual[angle], (angle, actual[angle], second)
        repeats[angle] = second
    assert errors[True, True] == 419 and errors[True, False] == 21
    assert plan_path.read_bytes() == plan_data
    assert (ROOT / BASELINE).read_bytes() == input_bytes
    assert source_hashes(hashes) == hashes
    receipt = dict(schema='palim8087-f2xm1-neighborhood-v1', passed=True, native_capture=False,
                   source_git_lf_sha256=hashes, baseline_sha256=hashlib.sha256(input_bytes).hexdigest(),
                   plan_sha256=hashlib.sha256(plan_data).hexdigest(), plan=plan,
                   reference_linked_image_sha256=reference[1]['derived_image_sha256'],
                   alternate_linked_image_sha256=alternate[1]['derived_image_sha256'],
                   results=actual, alternate_results=repeats,
                   baseline_match_count=errors[True, True], baseline_mismatch_count=errors[True, False],
                   fresh_match_count=errors[False, True], fresh_mismatch_count=errors[False, False])
    (output / 'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps({k: v for k, v in receipt.items() if k.endswith('_count')}), flush=True)


if __name__ == '__main__':
    main()
