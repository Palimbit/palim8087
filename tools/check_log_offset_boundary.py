# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay both logarithms across the lower product boundary in the sequencer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_round_c1 import make_record
from log_pc53_reference import logarithm_offset
from probe_log_offset_boundary import predict

OPCODES = {'fyl2x': 0xd9f1, 'fyl2xp1': 0xd9f9}


def load_capture(path, archive=False):
    data = json.loads(path.read_bytes())
    assert digest(path.with_name('plan.json')) == data['plan_sha256']
    assert source_hashes(data['source_sha256']) == data['source_sha256']
    if archive:
        prior = json.loads((ROOT / 'evidence/log-tiny-boundary-20261212.json').read_bytes())
        assert digest(path) == prior['evidence']['offset-scout/result.json']['sha256']
    else:
        assert data['schema'] == 'palim8087-log-offset-holdout-v1' and data['passed']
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
        assert (value, flags, record['tag'], c1) == predict(logarithm_offset(x, op == 'fyl2xp1'), y, cw)
        assert record['events'] == (['logarithm'] if flags & ~cw and not cw & 128 else [])
        row = make_record(index, dict(
            kind='logarithm', group=f"offset/{op}/{record['exponent']}", opcode=OPCODES[op],
            a=x, b=y, pc=cw >> 8 & 3, rc=cw >> 10 & 3, cw=cw, prior_c1=(index // 3) & 1,
            expected=value, flags=flags, expected_c1=c1, memory_width=0,
        ), dest_indexed=True, pop=True)
        assert row['result_tag'] == int(record['tag'], 16) >> 14
        rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'previous', 'output', 'iverilog-bin'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    fresh = load_capture(args.reference)
    archive = load_capture(args.previous, archive=True)
    records = archive + fresh
    rows = make_rows(records)
    assert 0 < len(rows) <= 16384
    out.mkdir(parents=True)
    (out / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='ascii', newline='\n')
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources = [*rtl, PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    verification = [*sources, 'tools/check_log_offset_boundary.py', 'tools/check_log_tiny_normal.py',
                    'tools/check_round_c1.py', 'tools/check_fpatan_reduced_short.py',
                    'tools/probe_log_offset_boundary.py']
    hashes = source_hashes(verification)
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    steps = []
    for operation in OPCODES:
        for base in (1, -2):
            witness = next(row for row, record in zip(rows, records)
                           if record['operation'] == operation and record['base'] == base)
            steps.append(run_case(out, f'disabled-{operation}-{base}', [witness], iv, env, sources,
                                  enabled=False, c1=False, failure=b'final response'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(run_case, out, 'enabled', rows, iv, env, sources)
        inactive = pool.submit(run_case, out, 'c1-disabled', rows, iv, env, sources, c1=False)
        steps.extend([active.result(), inactive.result()])
    assert source_hashes(verification) == hashes
    report = dict(schema='palim8087-log-offset-sequencer-v1', passed=True,
                  fresh=len(fresh), archive=len(archive), rows_sha256=digest(out / 'rows.json'),
                  reference_sha256=digest(args.reference), previous_sha256=digest(args.previous),
                  sources_sha256=hashes, steps=steps)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii', newline='\n')
    print(steps[-2:], flush=True)


if __name__ == '__main__':
    main()
