# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare the serial logarithm, F2XM1 and FPTAN unit with the physical integer models."""
import argparse
import os
from pathlib import Path
import random
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from build_storage import is_build_output
from log_physical_reference import LIMIT, ONE, ROOT2, WORD, admitted, logarithm
import f2xm1_physical_reference as exponential
from fptan_extended_reference import evaluate as tangent
from tangent_reference import LIMIT as TANGENT_LIMIT

EDGES = [ONE, ONE | 1, ONE | 2, WORD, WORD - 1, ROOT2, ROOT2 - 1, ROOT2 + 1, 0xc << 60, LIMIT & WORD, (LIMIT & WORD) - 1]


def operand(rng, low, high):
    word = rng.choice(EDGES) if rng.random() < .25 else rng.getrandbits(63) | ONE
    return rng.randint(low, high) << 64 | word


def exponential_operand(rng):
    """Zeros, the tiny path, its border and the general path up to 1/2."""
    choice = rng.random()
    if choice < .03:
        return rng.getrandbits(1) << 79
    if choice < .06:
        return 0x3ffe8000000000000000
    low, high = rng.choice(((1, 3), (1, 16319), (16250, 16319), (16318, 16322), (16320, 16382), (16366, 16382), (16367, 16369)))
    return operand(rng, low, min(high, 16381) if high == 16382 and rng.random() < .5 else high)


def tangent_operand(rng):
    """Zeros, the copied range below 2^-63, the seed range and the rotations."""
    choice = rng.random()
    if choice < .03:
        return rng.getrandbits(1) << 79
    if choice < .06:
        return TANGENT_LIMIT - rng.randint(0, 3)
    low, high = rng.choice(((1, 16319), (16318, 16322), (16320, 16366), (16365, 16368), (16367, 16382), (16380, 16382)))
    return min(operand(rng, low, high), TANGENT_LIMIT)


def vectors(count, seed, share=0.0, tangent_share=0.0):
    rng, seen = random.Random(seed), 0
    while seen < count:
        if rng.random() < tangent_share:
            seen += 1
            yield tangent_operand(rng), 0, rng.getrandbits(12), 'tangent'
            continue
        if rng.random() < share:
            x = exponential_operand(rng)
            control = rng.choice((0, 2, 3)) << 8 | rng.getrandbits(2) << 10 | rng.getrandbits(6)
            if exponential.admitted(x):
                seen += 1
                yield x, 0, control, None
            continue
        one_plus = rng.random() < .5
        control = rng.choice((0, 2, 3)) << 8 | rng.getrandbits(2) << 10 | rng.getrandbits(6)
        if one_plus:
            x = operand(rng, *rng.choice(((16383 - 17, 16381), (16383 - 80, 16381), (1, 16381))))
            x |= rng.getrandbits(1) << 79
        else:
            x = operand(rng, *rng.choice(((16379, 16386), (1, 32766))))
        y = operand(rng, 1, 32766)
        if rng.random() < .5:
            # Aim the answer at either end of the exponent range.
            size = (x >> 64 & 32767) - 16383 if one_plus else max(abs((x >> 64) - 16383).bit_length() - 1, 0)
            bias = min(max(rng.choice((rng.randint(-70, 4), rng.randint(32763, 32770))) - size, 1), 32766)
            y = bias << 64 | y & WORD
        y |= rng.getrandbits(1) << 79
        if rng.random() < .02:
            y &= 1 << 79
        if one_plus and rng.random() < .02:
            x &= 1 << 79
        if not admitted(x, y, one_plus):
            continue
        seen += 1
        yield x, y, control, one_plus


def encode(x, y, control, one_plus):
    if one_plus == 'tangent':
        pair = tangent(x)
        value = 1 << 80 | x
        for field, bits in ((int(pair['x'], 16), 80), (control, 16), (0, 2), (int(pair['y'], 16), 80), (0, 9)):
            value = value << bits | field
        return f'{value:067x}'
    if one_plus is None:
        word, tag, flags, c1 = exponential.f2xm1(x, control)
        value = x
        for field, bits in ((y, 80), (control, 16), (1, 1), (0, 1), (word, 80), (tag, 2), (flags, 6), (c1, 1)):
            value = value << bits | field
        return f'{value:067x}'
    word, tag, flags, c1 = logarithm(x, y, control, one_plus)
    if flags is None:
        # Zero answers: P as captured for zero operands; X a power of two keeps E8087.
        power = not one_plus and x & WORD == ONE
        zero_x = x & ((1 << 79) - 1) == 0
        flags = 0 if zero_x or (power and x >> 64 & 32767 != 16383) else 0x20
        c1 = 0
    value = x
    for field, bits in ((y, 80), (control, 16), (0, 1), (int(one_plus), 1), (word, 80), (tag, 2), (flags, 6), (c1, 1)):
        value = value << bits | field
    return f'{value:067x}'


def slice_vector(number, x, y, control, one_plus):
    """Same answer seen through FLD, FLDCW and the real pop of the sequencer."""
    answer = int(encode(x, y, control, one_plus), 16) & (1 << 89) - 1
    value = int(one_plus)
    for field, bits in ((x, 80), (y, 80), (control, 16), (answer >> 1, 88), (0, 1), (number % 8, 3)):
        value = value << bits | field
    return f'{value:068x}'


def check_slice(a, out, env, tool):
    rows = [slice_vector(n, *v) for n, v in enumerate(vectors(min(a.count, 2000), a.seed))]
    path = out / 'slice.hex'
    path.write_text('\n'.join(rows) + '\n')
    # The two scenarios cancel a running logarithm and an exact zero with FNINIT.
    for scenario in ('LOG_GENERAL', 'LOG_ZERO'):
        image = out / f'{scenario}.vvp'
        subprocess.run([tool('iverilog'), '-g2012', '-s', 'fyl2x_numeric_slice_tb', '-Pfyl2x_numeric_slice_tb.LOG_GENERAL=1',
                        f'-Pfyl2x_numeric_slice_tb.{scenario}=1', '-o', str(image),
                        *map(str, sorted((ROOT / 'rtl').glob('*.sv'))), str(ROOT / 'sim/fyl2x_numeric_slice_tb.sv')],
                       env=env, check=True, stderr=subprocess.DEVNULL)
        run = subprocess.run([tool('vvp'), str(image), f'+vectors={path.as_posix()}', f'+count={len(rows)}'],
                             env=env, capture_output=True, text=True)
        (out / f'{scenario}.log').write_text(run.stdout + run.stderr)
        print(scenario, (run.stdout + run.stderr)[-400:])
        if 'PASS binary transcendental slice' not in run.stdout:
            raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=20000)
    parser.add_argument('--seed', type=int, default=8087)
    parser.add_argument('--stall', action='store_true')
    parser.add_argument('--exponential', type=float, default=0.3, help='Share of F2XM1 vectors')
    parser.add_argument('--tangent', type=float, default=0.2, help='Share of FPTAN vectors')
    parser.add_argument('--slice', action='store_true', help='Run in the sequencer, with FNINIT cancellation')
    a = parser.parse_args()
    out = a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    out.mkdir(parents=True)
    tool = lambda n: str(a.iverilog_bin / (n + ('.exe' if os.name == 'nt' else '')))
    env = dict(os.environ, PATH=str(a.iverilog_bin) + os.pathsep + os.environ['PATH'])
    if a.slice:
        return check_slice(a, out, env, tool)
    lines = [encode(*v) for v in vectors(a.count, a.seed, a.exponential, a.tangent)]
    path = out / 'vectors.hex'
    path.write_text('\n'.join(lines) + '\n')
    subprocess.run([tool('iverilog'), '-g2012', '-s', 'logarithm_tb', '-o', str(out / 'sim.vvp'),
                    str(ROOT / 'rtl/palim8087_logarithm.sv'), str(ROOT / 'sim/logarithm_tb.sv')], env=env, check=True)
    run = subprocess.run([tool('vvp'), str(out / 'sim.vvp'), f'+vectors={path.as_posix()}', f'+count={len(lines)}',
                          f'+stall={int(a.stall)}'], env=env, capture_output=True, text=True)
    (out / 'run.log').write_text(run.stdout + run.stderr)
    print((run.stdout + run.stderr)[-3500:])
    if not re.search(r'DONE count=\d+ failures=0 ', run.stdout):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
