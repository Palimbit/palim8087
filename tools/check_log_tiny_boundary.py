# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay tiny FYL2XP1 exponent boundaries, including both U masks and C1."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from check_round_c1 import make_record
from log_tiny_boundary_reference import evaluate_boundary


def load_capture(path, previous=False):
    data = json.loads(path.read_bytes())
    assert digest(path.with_name('plan.json')) == data['plan_sha256']
    assert source_hashes(data['source_sha256']) == data['source_sha256']
    if previous:
        evidence = json.loads((ROOT / 'evidence/log-tiny-normal-20261212.json').read_bytes())
        assert digest(path) == evidence['evidence']['normal-u-scout-v2/result.json']['sha256']
    else:
        assert data['schema'] == 'palim8087-log-tiny-boundary-v1' and data['passed']
    return data['results']


def make_rows(records):
    rows = []
    for index, record in enumerate(records):
        x, y, cw, value, status = (
            int(record[k], 16) for k in ('x', 'y', 'control', 'result', 'sw')
        )
        flags, c1 = status & 63, status >> 9 & 1
        assert status & 0x3800 == 0x3800
        assert (value, flags, record['tag'], c1) == evaluate_boundary(x, y, cw)
        assert record['events'] == (['logarithm'] if flags & ~cw and not cw & 128 else [])
        family = record.get('family', 'archive')
        row = make_record(index, dict(
            kind='logarithm', group=f"boundary/{family}/{record['base']}", opcode=0xd9f9,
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
    archive = load_capture(args.previous, previous=True)
    rows = make_rows(fresh + archive)
    assert 0 < len(rows) <= 16384
    out.mkdir(parents=True)
    (out / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='ascii', newline='\n')
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources = [*rtl, PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    verification = [*sources, 'tools/check_log_tiny_boundary.py', 'tools/check_log_tiny_normal.py',
                    'tools/check_round_c1.py', 'tools/check_fpatan_reduced_short.py',
                    'verification/log_tiny_boundary_reference.py']
    hashes = source_hashes(verification)
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    steps = []

    def check(label, vectors, files=sources, **options):
        step = run_case(out, label, vectors, iv, env, files, **options)
        print(label, step['cases'], step['checks'], flush=True)
        steps.append(step)

    # Check that the corpus distinguishes old admission, directed U,
    # correction of the wrapped exponent, and C1 after the first rounding.
    text = (ROOT / PRODUCER).read_text(encoding='ascii')
    mutations = [
        ('guard', '(use_factors || tiny_full || (x_exponent', "(use_factors || (tiny_full && product_exponent>=2) || (x_exponent",
         lambda r: r['result_tag'] == 2, b'final response'),
        ('directed', 'response_underflow<=!directed;', "response_underflow<=1'b1;",
         lambda r: r['result_tag'] == 2 and r['flags'] == 32, b'final response'),
        ('wrap', "15'h6000", "15'h6001",
         lambda r: r['flags'] & 16 and not r['cw'] & 16, b'exact destination'),
        ('precarry', 'round_increment && !precarry', 'round_increment',
         lambda r: r['result_tag'] == 2 and r['c1'] == 0 and
         (r['cw'] >> 10 & 3) == 2 - (r['result'] >> 79), b'C1 changes only on final metadata'),
    ]
    for label, old, new, predicate, failure in mutations:
        assert text.count(old) == 1
        altered = out / (label + '.sv')
        altered.write_text(text.replace(old, new), encoding='ascii')
        files = [str(altered) if path == PRODUCER else path for path in sources]
        witness = next(row for row in rows if predicate(row))
        check(label, [witness], files, c1=label == 'precarry', failure=failure)
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(run_case, out, 'enabled', rows, iv, env, sources)
        inactive = pool.submit(run_case, out, 'c1-disabled', rows, iv, env, sources, c1=False)
        steps.extend([active.result(), inactive.result()])
    assert source_hashes(verification) == hashes
    report = dict(schema='palim8087-log-tiny-boundary-sequencer-v1', passed=True,
                  fresh=len(fresh), archive=len(archive), rows_sha256=digest(out / 'rows.json'),
                  reference_sha256=digest(args.reference), previous_sha256=digest(args.previous),
                  sources_sha256=hashes, steps=steps)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii', newline='\n')


if __name__ == '__main__':
    main()

