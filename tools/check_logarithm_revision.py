# SPDX-License-Identifier: GPL-3.0-or-later
"""Check palim8087_logarithm against an earlier revision of itself.

The earlier module is taken from git (--base), renamed and simulated beside
the current one (sim/logarithm_revision_tb.sv): FYL2X, FYL2XP1, F2XM1 and
FPTAN, each alone and mixed, with operands of every class and every control.
Odd seeds also pause the step enable. Every output must match.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
from pathlib import Path

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
NAME = 'module palim8087_logarithm '


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base', default='0894125', help='git revision of the earlier module')
    parser.add_argument('--seeds', type=int, default=4, help='seeds per instruction setting')
    parser.add_argument('--count', type=int, default=20000, help='cases per seed')
    parser.add_argument('--current', type=Path, default=ROOT / 'rtl/palim8087_logarithm.sv',
                        help='module under test (for fault injection)')
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new dedicated build output required')
    out.mkdir(parents=True)
    old = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(ROOT), 'show',
                          f'{args.base}:rtl/palim8087_logarithm.sv'],
                         capture_output=True, text=True, check=True, encoding='utf-8').stdout
    assert old.count(NAME) == 1
    (out / 'logarithm_old.sv').write_text(old.replace(NAME, 'module palim8087_logarithm_old '), encoding='utf-8')
    suffix = '.exe' if os.name == 'nt' else ''
    iverilog = args.iverilog_bin.resolve() / ('iverilog' + suffix)
    vvp = iverilog.with_name('vvp' + suffix)
    env = dict(os.environ, PATH=str(iverilog.parent) + os.pathsep + os.environ.get('PATH', ''))
    binary = out / 'sim.vvp'
    compiled = subprocess.run([str(iverilog), '-g2012', '-s', 'logarithm_revision_tb', '-o', str(binary),
                               str(ROOT / 'sim/logarithm_revision_tb.sv'), str(args.current.resolve()),
                               str(out / 'logarithm_old.sv')], env=env, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr, encoding='utf-8')
    if compiled.returncode:
        raise SystemExit(compiled.stdout + compiled.stderr)

    def run(job):
        mode, seed = job
        done = subprocess.run([str(vvp), str(binary), f'+count={args.count}', f'+seed={seed}', f'+mode={mode}',
                               f'+pauses={seed % 2}'], env=env, capture_output=True, text=True)
        text = done.stdout + done.stderr
        lines = [x for x in text.splitlines() if x.startswith('PASS') or x.startswith('FAIL')]
        ok = done.returncode == 0 and any(x.startswith('PASS') for x in lines)
        return mode, seed, ok, (lines or text.strip().splitlines())[-2:]

    # Modes 0..3: FYL2X, FYL2XP1, F2XM1, FPTAN; -1 mixes them.
    jobs = [(mode, 104729 * (i + 1) + mode) for mode in (0, 1, 2, 3, -1) for i in range(args.seeds)]
    with ThreadPoolExecutor(min(len(jobs), os.cpu_count() or 1)) as pool:
        runs = list(pool.map(run, jobs))
    result = dict(schema='palim8087-logarithm-revision-v1', base=args.base, cases=len(jobs) * args.count,
                  passed=all(ok for _, _, ok, _ in runs),
                  runs=[dict(mode=mode, seed=seed, passed=ok, tail=tail) for mode, seed, ok, tail in runs])
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('passed', 'cases')}))
    for mode, seed, ok, tail in runs:
        print(mode, seed, 'PASS' if ok else 'FAIL', tail[-1][:400] if tail else '')
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
