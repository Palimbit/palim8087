# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay frozen E8087 logarithm results through the numeric sequencer."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_fpatan_reduced_short import write_fixture
from check_round_c1 import make_record
from probe_f2xm1_neighborhood import ROOT, source_hashes

SCHEMA = 'palim8087-log-tiny-normal-v1'
PRODUCER = 'rtl/experimental/palim8087_log_pc53.sv'
CLAMP = "distance<=tiny_full ? 7'd70 : 7'(-x_exponent);"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fixture_rows(results):
    rows = []
    for index, row in enumerate(results):
        x, y, cw, result, status = (
            int(row[key], 16) for key in ('x', 'y', 'control', 'result', 'sw')
        )
        opcode = {'fyl2x': 0xd9f1, 'fyl2xp1': 0xd9f9}[row['operation']]
        assert row['tag'] == '3FFF' and status & 0x383f == 0x3820
        rows.append(make_record(index, dict(
            kind='logarithm', group=f"logarithm/{row['exponent']}",
            opcode=opcode, a=x, b=y, pc=(cw >> 8) & 3, rc=(cw >> 10) & 3,
            cw=cw, prior_c1=index % 2, expected=result, flags=status & 63,
            expected_c1=(status >> 9) & 1, memory_width=0,
        ), dest_indexed=True, pop=True))
    return rows


def verify_capture(path):
    reference = json.loads(path.read_bytes())
    assert reference['schema'] == SCHEMA and reference['passed']
    assert source_hashes(reference['source_sha256']) == reference['source_sha256']
    assert digest(path.with_name('plan.json')) == reference['plan_sha256']
    assert reference['counts']['matched'] == reference['counts']['total'] == len(reference['results'])
    assert all(row['matched'] for row in reference['results'])
    return reference['results']


def run_case(out, label, rows, iv, env, sources, *, enabled=True, c1=True, failure=None, mutate=False, factors=False):
    folder = out / label
    folder.mkdir()
    vector_path = folder / 'vectors.hex'
    write_fixture(vector_path, rows)
    program = folder / 'sim.vvp'
    compile_sources = [ROOT / f for f in sources]
    if mutate:
        producer = ROOT / PRODUCER
        text = producer.read_text(encoding='ascii')
        assert text.count(CLAMP) == 1
        altered = folder / producer.name
        altered.write_text(text.replace(CLAMP, "distance<=7'(-x_exponent);"), encoding='ascii')
        compile_sources[compile_sources.index(producer)] = altered
    cmd = [
        str(iv), '-g2012', '-s', 'round_c1_tb',
        f'-Pround_c1_tb.LOG_TINY_FULL={int(enabled)}', f'-Pround_c1_tb.ENABLED={int(c1)}',
        f'-Pround_c1_tb.LOG_FACTORS={int(factors)}',
        '-o', str(program), *map(str, compile_sources),
    ]
    compiled = subprocess.run(cmd, env=env, capture_output=True, timeout=120)
    (folder / 'compile.log').write_bytes(compiled.stdout + compiled.stderr)
    compiled.check_returncode()
    vvp = iv.with_name('vvp' + iv.suffix)
    run = subprocess.run([str(vvp), str(program), '+vectors=' + str(vector_path),
                          '+count=' + str(len(rows))], env=env, capture_output=True, timeout=1800)
    log = folder / 'run.log'
    raw = run.stdout + run.stderr
    log.write_bytes(raw)
    found = re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits', raw)
    if failure:
        assert run.returncode and b'C1 case 0' in raw and failure in raw, (label, raw)
    else:
        assert run.returncode == 0 and found and int(found[2]) == len(rows), (label, raw[-3000:])
    program.unlink()
    return dict(label=label, enabled=enabled, c1=c1, cases=len(rows), exit=run.returncode,
                expected_failure=failure.decode() if failure else None,
                checks=int(found[1]) if found else 0, final_commits=int(found[3]) if found else 0,
                fixture_sha256=digest(vector_path), log_sha256=digest(log))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('reference', 'legacy', 'output', 'iverilog-bin'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    results = verify_capture(args.reference)
    legacy = json.loads(args.legacy.read_bytes())
    legacy_evidence = json.loads((ROOT / 'evidence/log-precision-exception-20261201.json').read_bytes())
    assert digest(args.legacy) == legacy_evidence['evidence']['reference']['sha256']
    assert not legacy['failures'] and len(legacy['results']) == legacy_evidence['counts']['e8087_vectors']
    rows, legacy_rows = fixture_rows(results), fixture_rows(legacy['results'])
    wrap = next(r for r, observation in zip(rows, results) if observation['exponent'] == -128)
    out.mkdir(parents=True)
    (out / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='ascii')
    rtl = [f.relative_to(ROOT).as_posix() for f in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources = [*rtl, PRODUCER, 'rtl/experimental/palim8087_fyl2x_power_two.sv', 'sim/round_c1_tb.sv']
    verification = [*sources, Path(__file__).relative_to(ROOT).as_posix(),
                    'tools/check_round_c1.py', 'tools/check_fpatan_reduced_short.py']
    hashes = source_hashes(verification)
    iv = args.iverilog_bin.resolve() / ('iverilog.exe' if os.name == 'nt' else 'iverilog')
    env = dict(os.environ, PATH=str(iv.parent) + os.pathsep + os.environ.get('PATH', ''))
    tests = [
        ('legacy-rejects-witness', rows[:1], dict(enabled=False, failure=b'C1 changes only on final metadata')),
        ('wrapped-distance', [wrap], dict(c1=False, mutate=True, failure=b'exact destination')),
        ('enabled', rows, {}),
        ('c1-disabled', rows, dict(c1=False)),
        ('legacy-enabled', legacy_rows, {}),
        ('legacy-disabled', legacy_rows, dict(enabled=False)),
    ]
    steps = []
    for label, vectors, options in tests:
        step = run_case(out, label, vectors, iv, env, sources, **options)
        steps.append(step)
        print(step, flush=True)
    assert source_hashes(verification) == hashes
    report = dict(schema='palim8087-log-tiny-normal-sequencer-v1', passed=True,
                  rows_sha256=digest(out / 'rows.json'), reference_sha256=digest(args.reference),
                  legacy_sha256=digest(args.legacy), sources_sha256=hashes, steps=steps)
    (out / 'result.json').write_text(json.dumps(report, indent=2) + '\n', encoding='ascii')


if __name__ == '__main__':
    main()
