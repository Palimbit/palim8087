# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FPTAN in the sequencer with answers measured on the PCS 86 8087.

Same method as check_f2xm1_pcs86.py: both words, both tags, flags, TOP and C1
are physical. The rows were loaded with FLD after FNINIT; they are replayed
from an equivalent FRSTOR image with TOP 7 and the measured C0, C2 and C3.
Both PCS 86 captures are used: --texts holds the first, --texts2 the second.
"""
import argparse
import json
import lzma
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'verification'))
import check_fpatan_pcs86 as base
from check_fpatan_pcs86 import ROOT, number, run
from check_fpatan_reduced_short import KEYS, WIDTHS
from check_mister_p87next import pack
from compare_pcs86_e8087 import word
from build_storage import is_build_output
from tangent_reference import LIMIT

ZERO = lambda v: v & ((1 << 79) - 1) == 0
CAPTURES = ('pcs86-capture-20261216', 'pcs86-capture-20261217')


def group(x):
    if ZERO(x):
        return 'zero'
    if x >> 79 or not x >> 63 & 1 or not 0 < x >> 64 & 32767 < 32767 or x > LIMIT:
        return 'special'
    k = 16383 - (x >> 64 & 32767)
    return 'copy' if k >= 64 else 'seed' if k >= 17 else 'rotation'


def stack_rows(capture, texts):
    """Cases written as FLDCW, FLD, FPTAN with one stack operand."""
    manifest = json.loads(lzma.decompress((ROOT / 'evidence' / capture / 'manifest.json.xz').read_bytes()))
    for module in manifest['modules']:
        rows = None
        for case in module.get('cases', []):
            if re.sub(r'\s', '', ''.join(case['code'])).lower() != 'd9f2' or len(case.get('stack80', [])) != 1:
                continue
            if rows is None:
                lines = (texts / (module['tag'] + '.TXT')).read_text('ascii').splitlines()
                rows = {f[0]: f for f in (x.split(',') for x in lines) if len(f) >= 9}
            env, save = bytes.fromhex(rows[case['id']][7]), bytes.fromhex(rows[case['id']][8])
            sw, tags = word(env, 2), word(env, 4)
            x, control = int(case['stack80'][0], 16), int(case['cw'], 16)
            tag = int(ZERO(x)) if x >> 64 & 32767 or ZERO(x) else 2
            image = (control.to_bytes(2, 'little') + (7 << 11 | sw & 0x4500).to_bytes(2, 'little')
                     + (0x3fff | tag << 14).to_bytes(2, 'little') + bytes(8) + x.to_bytes(10, 'little') + bytes(70))
            flags = sw & 63
            assert sw >> 11 & 7 == 6, case['id']
            yield dict(image=int.from_bytes(image, 'little'), opcode=0xd9f2, result=number(save, 24),
                       result_tag=tags >> 14 & 3, flags=flags, code=2 if flags & ~control & 63 else 0,
                       dest=7, pop=False, store_size=0, qualified=True, c1=sw >> 9 & 1,
                       second=number(save, 14), group=group(x), pc=control >> 8 & 3,
                       id=f"{capture[-4:]}-{module['tag']}-{case['id']}")


def write_fixture(path, rows):
    path.write_text(''.join(f"{r['second'] << 868 | pack(tuple(r[k] for k in KEYS), WIDTHS):0237x}\n" for r in rows),
                    encoding='ascii', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--texts', type=Path, required=True)
    parser.add_argument('--texts2', type=Path, required=True)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rtl', type=Path, default=ROOT / 'rtl')
    parser.add_argument('--jobs', type=int, default=12)
    a = parser.parse_args()
    a.output = a.output.resolve()
    if not is_build_output(a.output, ROOT) or a.output.exists():
        parser.error('new build output required')
    base.write_fixture = write_fixture
    rows = [*stack_rows(CAPTURES[0], a.texts), *stack_rows(CAPTURES[1], a.texts2)]
    run(a, rows, {}, ['-Pround_c1_tb.FPTAN=1'], 'palim8087-fptan-physical-check-v1')
