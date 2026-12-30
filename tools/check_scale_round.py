# SPDX-License-Identifier: GPL-3.0-or-later
"""Check palim8087_scale_round against verification/scale_round_reference.py.

The reference matches every FSCALE and FRNDINT row of the PCS 86 capture
(check_scale_pcs86.py runs those rows in the sequencer). Here the unit alone
meets random operands of every tag and class, factors across and beyond the
supported range, exponents at both range edges and all control words.
"""
import argparse
from collections import Counter
import json
import os
import random
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from scale_round_reference import rndint, scale  # noqa: E402

SOURCES = ['sim/scale_round_tb.sv', 'rtl/palim8087_scale_round.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv']
M64 = (1 << 64) - 1


def significand(r):
    kind = r.randrange(6)
    if kind == 0:
        return 1 << 63
    if kind == 1:
        return M64
    if kind == 2:
        return 1 << 63 | r.getrandbits(r.randrange(1, 64))
    if kind == 3:
        return r.getrandbits(r.randrange(1, 64))
    if kind == 4:
        return 1 << 63 | r.getrandbits(63) & ~((1 << r.randrange(64)) - 1)
    return r.getrandbits(64)


def value(r, role):
    """An operand and its tag: tags follow the value or are chosen freely."""
    sign = r.getrandbits(1)
    kind = r.randrange(12)
    if kind == 0:
        e, f = 0, 0
    elif kind == 1:
        e, f = 0, significand(r) or 1
    elif kind == 2:
        e, f = 0x7fff, 1 << 63 if r.randrange(2) else 0
    elif kind == 3:
        e, f = 0x7fff, significand(r) | 1 << r.randrange(63)
    elif role == 'b' and kind <= 9:
        n = r.choice([r.randrange(1, 4), r.randrange(1, 70), r.randrange(1, 32769), r.randrange(1, 65536),
                      16383, 16384, 24576, 24577, 32767, 32768])
        if kind == 9:
            n = r.randrange(1, 1 << r.randrange(1, 20))
        e = 16382 + n.bit_length()
        f = n << (64 - n.bit_length())
        if kind == 8:
            f |= r.getrandbits(64 - n.bit_length())
    elif kind <= 7:
        e, f = r.choice([r.randrange(1, 80), r.randrange(32700, 32767), r.randrange(16300, 16450),
                         r.randrange(1, 32767)]), significand(r)
    else:
        e, f = r.randrange(0, 32768), significand(r)
    if role == 'b' and r.randrange(8) == 0:
        e = r.choice([16318, 16319, 16320, 16381, 16382, 16383, 16397, 16398, 16399, 16446, 16447])
    x = sign << 79 | e << 64 | f
    zero, special = x & ((1 << 79) - 1) == 0, e in (0, 0x7fff)
    tag = 1 if zero else 2 if special else 0
    if r.randrange(6) == 0:
        tag = r.randrange(4)
    return x, tag


def control(r):
    masks = 0x3f if r.randrange(3) else r.getrandbits(6)
    return 0x1040 | r.randrange(4) << 10 | r.randrange(4) << 8 | masks


def pack(op, a, b, ta, tb, cw):
    data, tag, flags, write, c1, unsupported = (scale(a, b, ta, tb, cw) if op else rndint(a, ta, cw))
    return (op << 287 | a << 207 | b << 127 | ta << 125 | tb << 123 | cw << 107 | data << 11 | tag << 9
            | flags << 3 | int(write) << 2 | c1 << 1 | int(unsupported))


def vectors(seed, count):
    r = random.Random(seed)
    out = []
    while len(out) < count:
        op = r.randrange(3) != 0
        a, ta = value(r, 'a')
        b, tb = value(r, 'b') if op else (0, 0)
        if op and r.randrange(4) == 0 and ta == 0 and tb == 0:
            # Aim the sum at the range edges.
            ea = a >> 64 & 0x7fff
            target = r.choice([0, 1, -1, -63, -64, -66, -67, -200, 32766, 32767, 32768, 40000])
            n = target - max(ea, 1)
            if 0 < abs(n) < 65536:
                b = (n < 0) << 79 | (16382 + abs(n).bit_length()) << 64 | abs(n) << (64 - abs(n).bit_length())
        if op and r.randrange(12) == 0:
            # Equal fractions: NaN ties and equal-magnitude pairs.
            b, tb = r.getrandbits(1) << 79 | a & ((1 << 79) - 1), ta
        out.append(pack(int(op), a, b, ta, tb, control(r)))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, default=8)
    parser.add_argument('--count', type=int, default=20000, help='vectors per seed')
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
    compiled = subprocess.run([str(iverilog), '-g2012', '-s', 'scale_round_tb', '-o', str(binary),
                               *[str(ROOT / s) for s in SOURCES]], env=env, capture_output=True, text=True)
    (out / 'compile.log').write_text(compiled.stdout + compiled.stderr, encoding='utf-8')
    if compiled.returncode:
        raise SystemExit(compiled.stdout + compiled.stderr)

    def run(seed):
        rows = vectors(seed, args.count)
        path = out / f'vectors-{seed}.hex'
        path.write_text(''.join(f'{v:072x}\n' for v in rows), encoding='ascii')
        done = subprocess.run([str(vvp), str(binary), f'+vectors={path.as_posix()}', f'+count={len(rows)}'],
                              env=env, capture_output=True, text=True)
        text = done.stdout + done.stderr
        reached = Counter()
        for v in rows:
            op, flags, write, c1 = v >> 287, v >> 3 & 63, v >> 2 & 1, v >> 1 & 1
            name = 'fscale' if op else 'frndint'
            reached[name] += 1
            reached['refused'] += v & 1
            reached['c1'] += c1
            reached['no-write'] += not write and not v & 1
            for bit, flag in enumerate('IDZOUP'):
                reached[f'{name}-{flag}'] += flags >> bit & 1
        lines = [x for x in text.splitlines() if x.startswith('PASS')]
        return seed, done.returncode == 0 and bool(lines), (lines or text.strip().splitlines())[-2:], reached

    with ThreadPoolExecutor(min(args.seeds, os.cpu_count() or 1)) as pool:
        runs = list(pool.map(run, [101 + i for i in range(args.seeds)]))
    result = dict(schema='palim8087-scale-round-unit-v1', vectors=args.seeds * args.count,
                  reached=dict(sum((u for *_, u in runs), Counter())), passed=all(ok for _, ok, _, _ in runs),
                  runs=[dict(seed=s, passed=ok, tail=tail) for s, ok, tail, _ in runs])
    (out / 'result.json').write_text(json.dumps(result, indent=1) + '\n', encoding='utf-8')
    print(json.dumps({k: result[k] for k in ('passed', 'vectors', 'reached')}))
    for s, ok, tail, _ in runs:
        print(s, 'PASS' if ok else 'FAIL', tail[-1] if tail else '')
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
