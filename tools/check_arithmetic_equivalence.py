# SPDX-License-Identifier: GPL-3.0-or-later
"""Check palim8087_arithmetic against an earlier revision of itself.

The earlier module is taken from git (--base), renamed and simulated beside
the current one. Inputs: the exact-rational vectors of
verification/arithmetic_reference.py at every keep-precision, mask and FPATAN
raw-divide setting, then random operands of every encoding class with
exponents aimed at both range edges, alignment gaps and quotient extremes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import random
import subprocess
import sys
from pathlib import Path

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from arithmetic_reference import vectors as reference_vectors  # noqa: E402

ONE = 1 << 63
M64 = (1 << 64) - 1


def significand(r):
    k = r.randrange(8)
    if k == 0:
        return ONE
    if k == 1:
        return M64
    if k == 2:
        return ONE | r.getrandbits(r.randrange(1, 64))
    if k == 3:
        return ONE | (r.getrandbits(63) & ~((1 << r.randrange(64)) - 1))
    if k == 4:
        return ONE | ((1 << r.randrange(63)) - 1)
    return ONE | r.getrandbits(63)


def operand(r, near=None):
    sign = r.getrandbits(1)
    k = r.randrange(16)
    if k == 0:
        return sign << 79
    if k == 1:   # unnormal
        return sign << 79 | r.randrange(1, 32767) << 64 | (r.getrandbits(r.randrange(1, 64)) or 1)
    if k == 2:   # denormal or pseudo-denormal
        return sign << 79 | (r.getrandbits(r.randrange(1, 64)) or 1) | (ONE if r.randrange(4) == 0 else 0)
    if k == 3:   # pseudo-zero, infinity, NaN
        return sign << 79 | r.choice([r.randrange(1, 32767) << 64, 0x7fff << 64 | ONE, 0x7fff << 64 | significand(r)])
    if k == 4 and near is not None:
        e = max(1, min(32766, near + r.randrange(-70, 71)))
    elif k == 5:
        e = r.choice([r.randrange(1, 40), r.randrange(32727, 32767), r.randrange(16300, 16460)])
    else:
        e = r.randrange(1, 32767)
    return sign << 79 | e << 64 | significand(r)


def unnormal_pair(r):
    """Additions where an unnormal dominates or meets zero."""
    a = operand(r)
    e = r.choice([r.randrange(1, 32767), r.randrange(1, 80), r.randrange(32700, 32767)])
    u = r.getrandbits(1) << 79 | e << 64 | (r.getrandbits(r.randrange(1, 64)) << 0 or 1) & (M64 >> 1)
    if u & M64 == 0:
        u |= 1
    if r.randrange(3) == 0:
        a = r.getrandbits(1) << 79
    elif r.randrange(2) == 0:
        a = a & ~(0x7fff << 64) | max(1, e - r.randrange(0, 80)) << 64
        a = a & ~(M64 >> 1) if r.randrange(2) else a
    return (u, a) if r.randrange(2) else (a, u)


def pack(op, a, b, pc, rc, keep, masks, raw):
    return op << 168 | a << 88 | b << 8 | pc << 6 | rc << 4 | keep << 3 | masks << 1 | raw


def all_vectors(seed, count):
    r = random.Random(seed)
    out = []
    if seed == 0:
        for op, a, b, pc, rc in reference_vectors():
            for keep, masks, raw in ((0, 3, 0), (1, r.randrange(4), 1), (0, r.randrange(4), 0)):
                out.append(pack(op, a, b, pc, rc, keep, masks, raw))
        return out
    while len(out) < count:
        op = r.randrange(4)
        if op < 2 and r.randrange(4) == 0:
            a, b = unnormal_pair(r)
        else:
            a = operand(r)
            near = a >> 64 & 0x7fff
            if op == 2 and r.randrange(3) == 0:
                near = r.choice([16383 * 2 - near, 16383 - near + r.randrange(-70, 70), 49149 - near])
            elif op == 3 and r.randrange(3) == 0:
                near = r.choice([near - 16383 + r.randrange(-70, 70), near + 16383 - 32766])
            b = operand(r, near % 32767 if near > 0 else 1)
        pc = r.choice([0, 2, 3, 3, 1]) if r.randrange(20) else 1
        out.append(pack(op, a, b, pc, r.randrange(4), r.getrandbits(1), r.randrange(4), int(r.randrange(4) == 0)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--base', default='d56e53e', help='git revision of the earlier module')
    parser.add_argument('--seeds', type=int, default=8)
    parser.add_argument('--count', type=int, default=25000, help='random vectors per seed')
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new dedicated build output required')
    out.mkdir(parents=True)
    old = subprocess.run(['git', '-c', 'safe.directory=*', '-C', str(ROOT), 'show', f'{args.base}:rtl/palim8087_arithmetic.sv'],
                         capture_output=True, text=True, check=True).stdout
    assert old.count('module palim8087_arithmetic ') == 1
    (out / 'arithmetic_old.sv').write_text(old.replace('module palim8087_arithmetic ', 'module palim8087_arithmetic_old '),
                                           encoding='utf-8')
    suffix = '.exe' if os.name == 'nt' else ''
    iverilog = args.iverilog_bin.resolve() / ('iverilog' + suffix)
    vvp = iverilog.with_name('vvp' + suffix)
    env = dict(os.environ, PATH=str(iverilog.parent) + os.pathsep + os.environ.get('PATH', ''))
    binary = out / 'sim.vvp'
    compiled = subprocess.run([str(iverilog), '-g2012', '-s', 'arithmetic_equivalence_tb', '-o', str(binary),
                               str(ROOT / 'sim/arithmetic_equivalence_tb.sv'), str(ROOT / 'rtl/palim8087_arithmetic.sv'),
                               str(ROOT / 'rtl/palim8087_round.sv'),str(ROOT / 'rtl/palim8087_round_port.sv'), str(out / 'arithmetic_old.sv')],
                              env=env, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr, encoding='utf-8')
    if compiled.returncode:
        raise SystemExit(compiled.stdout + compiled.stderr)

    def run(seed):
        rows = all_vectors(seed, args.count)
        path = out / f'vectors-{seed}.hex'
        path.write_text(''.join(f'{v:043x}\n' for v in rows), encoding='ascii')
        done = subprocess.run([str(vvp), str(binary), f'+vectors={path.as_posix()}', f'+count={len(rows)}'],
                              env=env, capture_output=True, text=True)
        text = done.stdout + done.stderr
        lines = [x for x in text.splitlines() if x.startswith('PASS')]
        return seed, len(rows), done.returncode == 0 and bool(lines), (lines or text.strip().splitlines())[-2:]

    with ThreadPoolExecutor(min(args.seeds + 1, os.cpu_count() or 1)) as pool:
        runs = list(pool.map(run, range(args.seeds + 1)))
    result = dict(schema='palim8087-arithmetic-equivalence-v1', base=args.base, vectors=sum(n for _, n, _, _ in runs),
                  passed=all(ok for _, _, ok, _ in runs),
                  runs=[dict(seed=s, vectors=n, passed=ok, tail=tail) for s, n, ok, tail in runs])
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('passed', 'vectors')}))
    for s, n, ok, tail in runs:
        print(s, n, 'PASS' if ok else 'FAIL', tail[-1][:400] if tail else '')
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
