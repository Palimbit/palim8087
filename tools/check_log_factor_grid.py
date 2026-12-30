# SPDX-License-Identifier: GPL-3.0-or-later
"""Check hidden coefficients, mutation sensitivity and the preceding offset corpus."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
import os
from pathlib import Path

from build_storage import is_build_output
from check_log_factors import ARCHIVE, load_capture, make_rows
from check_log_tiny_normal import PRODUCER, ROOT, digest, run_case, source_hashes
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from log_factor_fixed import coefficient, predict
from probe_log_rounding_order import coefficient_cell, intersection, round_grid


def read_grid(path, carry):
    data = json.loads(path.read_bytes())
    assert data['schema'] == 'palim8087-log-factor-grid-v1' and data['carry'] == carry
    assert digest(path.with_name('plan.json')) == data['plan_sha256']
    assert source_hashes(data['source_sha256']) == data['source_sha256']
    assert not data['native_capture']
    plan = json.loads(path.with_name('plan.json').read_bytes())
    assert plan == [[r['pc'], int(r['x'], 16)] for r in data['results']]
    rows = []
    outside_67 = 0
    for subject in data['results']:
        delta = decode_extended(int(subject['x'], 16))
        pc = subject['pc']
        cells = []
        for record in subject['rows']:
            assert record['x'] == subject['x'] and int(record['control'], 16) == (0xcff | pc << 8)
            cells.append(coefficient_cell(int(record['result'], 16), int(record['y'], 16), pc, 3, None))
            rows.append(dict(record, exponent=exponent_of(abs(delta))))
        cell = intersection(cells)
        lower, upper = round_grid(*cell, 67)
        assert lower == Fraction(subject['lower']) and upper == Fraction(subject['upper'])
        outside_67 += lower > upper
        assert cell[0] <= coefficient(delta, pc) < cell[1]
    return rows, outside_67


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('grid', 'carry', 'holdout', 'previous-rows', 'output', 'iverilog-bin'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    old = json.loads(ARCHIVE.read_bytes())['evidence']['coefficient_cells']
    path = Path(old['path'])
    assert digest(path) == old['sha256']
    archived = json.loads(path.read_bytes())
    for item in archived['results']:
        value = coefficient(decode_extended(int(item['x'], 16)), item['pc'])
        assert Fraction(item['lower']) < value < Fraction(item['upper'])
    original = [dict(r, exponent=exponent_of(abs(decode_extended(int(r['x'], 16)))))
                for r in archived['observations']]
    grid, missing = read_grid(args.grid, False)
    carry, more = read_grid(args.carry, True)
    assert missing == 0 and more == 2
    inputs = original + grid + carry
    rows = make_rows(inputs)
    prior = json.loads((ROOT / 'evidence/log-offset-boundary-20261212.json').read_bytes())
    assert digest(args.previous_rows) == prior['evidence']['sequencer/rows.json']['sha256']
    previous = json.loads(args.previous_rows.read_bytes())
    holdout = load_capture(args.holdout)
    candidates = make_rows(holdout)
    out.mkdir(parents=True)
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources = [*rtl, PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    verification = [*sources, 'tools/check_log_factor_grid.py', 'tools/check_log_factors.py',
                    'tools/check_log_tiny_normal.py', 'tools/check_round_c1.py',
                    'tools/probe_log_rounding_order.py', 'verification/log_factor_fixed.py']
    hashes = source_hashes(verification)
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    steps, sensitivity = [], {}
    text = (ROOT / PRODUCER).read_text(encoding='ascii')
    variants = [
        ('carry', dict(drop=True), 'coefficient<=sum_term;',
         "coefficient<={sum_term[67:1],sum_term[0] && !sum_term[67]};"),
        ('first', dict(extra=False), 'reduced[0] && keep_extra', "1'b0"),
    ]
    for label, options, before, after in variants:
        witnesses = []
        for row in candidates:
            cw = row['cw']
            bad = predict(row['a'], row['b'], cw, row['opcode'] == 0xd9f9, **options)
            if bad[0] != row['result']:
                witnesses.append(row)
        assert witnesses and text.count(before) == 1
        sensitivity[label] = len(witnesses)
        altered = out / (label + '.sv')
        altered.write_text(text.replace(before, after), encoding='ascii')
        files = [str(altered) if path == PRODUCER else path for path in sources]
        steps.append(run_case(out, label, witnesses[:1], iv, env, files,
                              factors=True, c1=False, failure=b'exact destination'))
    with ThreadPoolExecutor(max_workers=2) as pool:
        a = pool.submit(run_case, out, 'grid', rows, iv, env, sources, factors=True)
        b = pool.submit(run_case, out, 'previous', previous, iv, env, sources, factors=True)
        steps.extend([a.result(), b.result()])
    assert source_hashes(verification) == hashes
    report = dict(schema='palim8087-log-factor-grid-replay-v1', passed=True,
                  sources_sha256=hashes, grid_sha256=digest(args.grid), carry_sha256=digest(args.carry),
                  previous_sha256=digest(args.previous_rows), holdout_sha256=digest(args.holdout),
                  old_cell_sha256=digest(path), grid_observations=len(grid), carry_observations=len(carry),
                  historical_observations=len(original), incompatible_grid67=missing+more,
                  sensitive_words=sensitivity, steps=steps)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii', newline='\n')
    print(steps[-2:], sensitivity, flush=True)


if __name__ == '__main__':
    main()
