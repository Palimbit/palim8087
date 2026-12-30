# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the E8087 logarithm factor captures in the sequencer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_round_c1 import make_record
from log_factor_fixed import predict

OPCODES = {'fyl2x': 0xd9f1, 'fyl2xp1': 0xd9f9}


ARCHIVE = ROOT / 'evidence/log-pseudodivision-research-20261201.json'


def historical():
    receipts = json.loads(ARCHIVE.read_bytes())['evidence']
    for label in ('scout', 'holdout', 'second_holdout', 'residue_holdout'):
        item = receipts[label]
        path = Path(item['path'])
        assert digest(path) == item['sha256']
        for row in json.loads(path.read_bytes())['results']:
            if -15 <= row['exponent'] <= -3:
                yield row


def load_capture(path):
    data = json.loads(path.read_bytes())
    assert digest(path.with_name('plan.json')) == data['plan_sha256']
    if data['schema'] == 'palim8087-log-factor-holdout-v1':
        # The prior receipt pins the unmodified capture even after the
        # coefficient model grows. New captures verify the current sources.
        evidence = json.loads((ROOT / 'evidence/log-factor-20261212.json').read_bytes())['evidence']
        if digest(path) != evidence['holdout/result.json']['sha256']:
            assert source_hashes(data['source_sha256']) == data['source_sha256']
    else:
        assert data['schema'] == 'palim8087-log-factor-edge-v1'
        assert source_hashes(data['source_sha256']) == data['source_sha256']
    assert data['passed']
    assert not data['native_capture'] and all(row['matched'] for row in data['results'])
    return data['results']


def make_rows(records):
    rows = []
    for index, record in enumerate(records):
        x, y, cw, value, status = (
            int(record[k], 16) for k in ('x', 'y', 'control', 'result', 'sw')
        )
        op = record['operation']
        flags, c1 = status & 63, status >> 9 & 1
        assert status & 0x3800 == 0x3800
        assert (value, flags, record['tag'], c1) == predict(x, y, cw, op == 'fyl2xp1')
        assert record.get('events', []) == (['logarithm'] if flags & ~cw and not cw & 128 else [])
        row = make_record(index, dict(
            kind='logarithm', group=f"factor/{op}/{record['exponent']}", opcode=OPCODES[op],
            a=x, b=y, pc=cw >> 8 & 3, rc=cw >> 10 & 3, cw=cw, prior_c1=(index // 3) & 1,
            expected=value, flags=flags, expected_c1=c1, memory_width=0,
        ), dest_indexed=True, pop=True)
        assert row['result_tag'] == int(record['tag'], 16) >> 14
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'output', 'iverilog-bin'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--previous-factor', type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    fresh = load_capture(args.reference)
    archive = list(historical())
    assert len(archive) == 4296
    prior = load_capture(args.previous_factor) if args.previous_factor else []
    records = archive + prior + fresh
    rows = make_rows(records)
    assert 0 < len(rows) <= 16384
    out.mkdir(parents=True)
    (out / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='ascii', newline='\n')
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources = [*rtl, PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    verification = [*sources, 'tools/check_log_factors.py', 'tools/check_log_tiny_normal.py',
                    'tools/check_round_c1.py', 'tools/check_fpatan_reduced_short.py',
                    'verification/log_factor_fixed.py', 'tools/probe_log_factor_holdout.py']
    hashes = source_hashes(verification)
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    steps = []
    boundary = (-15, -3, -2) if args.previous_factor else (-15, -3)
    for operation in OPCODES:
        for base in boundary:
            witness = next(row for row, record in zip(rows, records)
                           if record['operation'] == operation and record['exponent'] == base)
            steps.append(run_case(out, f'disabled-{operation}-{base}', [witness], iv, env, sources,
                                  enabled=True, c1=False, failure=b'final response'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(run_case, out, 'enabled', rows, iv, env, sources, factors=True)
        inactive = pool.submit(run_case, out, 'c1-disabled', rows, iv, env, sources, c1=False, factors=True)
        steps.extend([active.result(), inactive.result()])
    assert source_hashes(verification) == hashes
    report = dict(schema='palim8087-log-factor-sequencer-v1', passed=True,
                  fresh=len(fresh), archive=len(archive), previous_factor=len(prior), rows_sha256=digest(out / 'rows.json'),
                  reference_sha256=digest(args.reference), archive_receipt_sha256=digest(ARCHIVE),
                  previous_factor_sha256=digest(args.previous_factor) if prior else None,
                  sources_sha256=hashes, steps=steps)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii', newline='\n')
    print(steps[-2:], flush=True)


if __name__ == '__main__':
    main()
