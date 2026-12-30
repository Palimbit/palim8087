# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the serial FPATAN of palim8087_logarithm against palim8087_fpatan_serial.

The earlier module is taken from git (--base, the last revision that has
it by default), renamed and simulated beside the current unit
(sim/fpatan_serial_revision_tb.sv) with vectoring and the equal shortcut
both on and both off. Half the requests follow the
sequencer's ranges and half are raw random words.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import subprocess
from pathlib import Path

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
NAME = 'module palim8087_fpatan_serial '


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base', default='0894125', help='git revision of the earlier module')
    parser.add_argument('--seeds', type=int, default=6, help='seeds per parameter setting')
    parser.add_argument('--count', type=int, default=20000, help='cases per seed')
    parser.add_argument('--current', type=Path, default=ROOT / 'rtl/palim8087_logarithm.sv',
                        help='module under test (for fault injection)')
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new dedicated build output required')
    out.mkdir(parents=True)
    old = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(ROOT), 'show',
                          f'{args.base}:rtl/palim8087_fpatan_serial.sv'],
                         capture_output=True, text=True, check=True).stdout
    old = old.replace('module palim8087_fpatan_serial(', NAME + '(')
    assert old.count(NAME) == 1
    (out / 'fpatan_serial_old.sv').write_text(old.replace(NAME, 'module palim8087_fpatan_serial_old '), encoding='utf-8')
    suffix = '.exe' if os.name == 'nt' else ''
    iverilog = args.iverilog_bin.resolve() / ('iverilog' + suffix)
    vvp = iverilog.with_name('vvp' + suffix)
    env = dict(os.environ, PATH=str(iverilog.parent) + os.pathsep + os.environ.get('PATH', ''))
    binaries = {}
    for setting in (1, 0):
        binary = out / f'sim-{setting}.vvp'
        compiled = subprocess.run([str(iverilog), '-g2012', '-s', 'fpatan_serial_revision_tb',
                                   f'-Pfpatan_serial_revision_tb.VECTORING={setting}',
                                   f'-Pfpatan_serial_revision_tb.EQUAL={setting}', '-o', str(binary),
                                   str(ROOT / 'sim/fpatan_serial_revision_tb.sv'), str(args.current.resolve()),
                                   str(out / 'fpatan_serial_old.sv')], env=env, capture_output=True, text=True)
        (out / f'compile-{setting}.log').write_text(compiled.stdout + compiled.stderr, encoding='utf-8')
        if compiled.returncode:
            raise SystemExit(compiled.stdout + compiled.stderr)
        binaries[setting] = binary

    def run(job):
        setting, seed = job
        done = subprocess.run([str(vvp), str(binaries[setting]), f'+count={args.count}', f'+seed={seed}'],
                              env=env, capture_output=True, text=True)
        text = done.stdout + done.stderr
        lines = [x for x in text.splitlines() if x.startswith('PASS') or x.startswith('FAIL')]
        ok = done.returncode == 0 and any(x.startswith('PASS') for x in lines)
        return setting, seed, ok, (lines or text.strip().splitlines())[-2:]

    jobs = [(s, 7919 * (i + 1) + s) for s in (1, 0) for i in range(args.seeds)]
    with ThreadPoolExecutor(min(len(jobs), os.cpu_count() or 1)) as pool:
        runs = list(pool.map(run, jobs))
    result = dict(schema='palim8087-fpatan-serial-revision-v1', base=args.base, cases=len(jobs) * args.count,
                  passed=all(ok for _, _, ok, _ in runs),
                  runs=[dict(vectoring_equal=s, seed=seed, passed=ok, tail=tail) for s, seed, ok, tail in runs])
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('passed', 'cases')}))
    for s, seed, ok, tail in runs:
        print(s, seed, 'PASS' if ok else 'FAIL', tail[-1][:400] if tail else '')
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
