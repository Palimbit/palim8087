# SPDX-License-Identifier: GPL-3.0-or-later
"""Random equivalence of the serial FPATAN of palim8087_logarithm with palim8087_fpatan_pc64_general."""
import argparse
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['sim/fpatan_serial_tb.sv', 'rtl/palim8087_fpatan_pc64_general.sv', 'rtl/palim8087_logarithm.sv']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=8)
    parser.add_argument('--count', type=int, default=10000, help='cases per seed')
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new dedicated build output required')
    out.mkdir(parents=True)
    suffix = '.exe' if os.name == 'nt' else ''
    iverilog = args.iverilog_bin.resolve() / ('iverilog' + suffix)
    vvp = iverilog.with_name('vvp' + suffix)
    env = dict(os.environ, PATH=str(iverilog.parent) + os.pathsep + os.environ.get('PATH', ''))
    binary = out / 'sim.vvp'
    compiled = subprocess.run([str(iverilog), '-g2012', '-s', 'fpatan_serial_tb', '-o', str(binary),
                               *[str(ROOT / s) for s in SOURCES]], env=env, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr, encoding='utf-8')
    if compiled.returncode:
        raise SystemExit(compiled.stdout + compiled.stderr)

    def run(seed):
        done = subprocess.run([str(vvp), str(binary), f'+count={args.count}', f'+seed={seed}'],
                              env=env, capture_output=True, text=True)
        text = done.stdout + done.stderr
        return seed, done.returncode == 0 and 'PASS fpatan serial equivalence' in text, text.strip().splitlines()[-2:]

    with ThreadPoolExecutor(min(args.seeds, os.cpu_count() or 1)) as pool:
        runs = list(pool.map(run, [11 * (i + 1) for i in range(args.seeds)]))
    result = dict(schema='palim8087-fpatan-serial-equivalence-v1', cases=args.seeds * args.count,
                  passed=all(ok for _, ok, _ in runs),
                  failures=[dict(seed=seed, tail=tail) for seed, ok, tail in runs if not ok])
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(dict(passed=result['passed'], cases=result['cases'])))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
