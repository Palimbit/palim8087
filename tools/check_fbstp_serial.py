# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the serial FBSTP converter against the decimal oracles.

Integers come from the independent BCD oracle, fractions from the measured
add-1/2-and-divide model. Every class goes through store_convert with the
fractional profile on: there is no second integer path left.
"""
import argparse
from fractions import Fraction
import os
from pathlib import Path
import random
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
sys.path.insert(0, str(ROOT / 'tools'))
from bcd_store_reference import cases as bcd_cases, convert_bcd_store
from build_storage import is_build_output
from check_fyl2x_power_two import pack
from fbstp_fractional_reference import packed_bcd
from load_reference import encode_normal


def expected(raw, tag, im):
    exponent = raw >> 64 & 32767
    if tag == 0 and 0 < exponent < 32767 and raw >> 63 & 1 and exponent < 16443:
        if exponent < 16382:
            return raw & 1 << 79, 0, 0
        model = packed_bcd(raw)
        return (model, 0, 0) if model is not None else ((0xffff << 64) if im else 0, 1, 0)
    # Raw words whose tag disagrees stay outside coverage, as before.
    data, flags, unsupported, _ = convert_bcd_store(raw, tag, im)
    return data, flags, unsupported


def inputs(count, seed):
    yield from bcd_cases()
    rng = random.Random(seed)
    for _ in range(count):
        e = rng.randrange(-2, 61)
        kind = rng.randrange(4)
        if kind == 0:     # any value with this exponent
            s = rng.randrange(1 << 63, 1 << 64)
            raw = (16383 + e) << 64 | s
        else:             # half-integers and their neighbours
            k = rng.randrange(1 << max(e, 0), 1 << max(e + 1, 1))
            v = Fraction(2 * k + 1, 2)
            if kind == 2:
                v += Fraction(rng.choice((-1, 1)), 1 << rng.randrange(1, 64))
            if v <= 0 or v >= 1 << 60 or (v * (1 << 63 - (v.numerator // v.denominator).bit_length() + 1)).denominator != 1:
                continue    # not a 64-bit significand
            raw = encode_normal(v)
        yield raw | rng.randrange(2) << 79, 0
    for v in (Fraction(10**18) - Fraction(1, 2), Fraction(10**18) - Fraction(3, 4), Fraction(1, 2), Fraction(3, 4)):
        for sign in range(2):
            yield encode_normal(v) | sign << 79, 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--count', type=int, default=20000)
    parser.add_argument('--seed', type=int, default=0x8087b5d)
    a = parser.parse_args()
    out = a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    out.mkdir(parents=True)
    rows, outside = [], 0
    for raw, tag in inputs(a.count, a.seed):
        for im in (1, 0):
            data, flags, unsupported = expected(raw, tag, im)
            outside += unsupported
            rc = len(rows) & 3   # FBSTP ignores RC on the chip
            rows.append(pack(((6, 3), (raw, 80), (tag, 2), (rc, 2), (1, 1), (1, 1), (im, 1), (data, 80),
                              (flags, 6), (unsupported, 1), (0, 1))))
    assert len(rows) <= 60000
    (out / 'unit.hex').write_text(''.join(f'{w:048x}\n' for w in rows), encoding='ascii')
    tool = lambda n: str(a.iverilog_bin / (n + ('.exe' if os.name == 'nt' else '')))
    sources = [ROOT / 'rtl' / n for n in ('palim8087_store_convert.sv', 'palim8087_round.sv', 'palim8087_round_port.sv')]
    sources.append(ROOT / 'rtl/experimental/palim8087_fbstp_fractional.sv')
    done = subprocess.run([tool('iverilog'), '-g2012', '-s', 'store_convert_tb', '-Pstore_convert_tb.FBSTP_FRACTIONAL=1',
                           '-o', str(out / 'unit.vvp'), *map(str, sources), str(ROOT / 'sim/store_convert_tb.sv')],
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    run = subprocess.run([tool('vvp'), str(out / 'unit.vvp'), f'+vectors={(out / "unit.hex").as_posix()}',
                          f'+count={len(rows)}'], capture_output=True, text=True)
    (out / 'unit.log').write_text(run.stdout + run.stderr)
    match = re.search(r'PASS store conversion: (\d+) checks, (\d+) vectors', run.stdout)
    print(dict(vectors=len(rows), outside=outside, passed=bool(match), checks=int(match[1]) if match else None))
    if not match:
        print(run.stdout[-1500:])
        sys.exit(1)


if __name__ == '__main__':
    main()
