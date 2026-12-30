# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FBSTP in the sequencer with answers measured on the PCS 86 8087.

Every FRSTOR recipe followed by one FBSTP to memory. The ten stored bytes,
the flags, TOP and C1 are physical. The last fixture row is an FPREM that
writes ST(0), used by the bench as its cancellation witness.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_fpatan_pcs86 as base
from check_fpatan_pcs86 import arguments, run
from check_fprem_pcs86 import row as fprem_row
from check_fptan_pcs86 import write_fixture as write_rows
from compare_pcs86_e8087 import recipes, word

WITNESS = []


def row(case):
    memory, env = bytes.fromhex(case['memory']), bytes.fromhex(case['env'])
    control, sw, top = word(memory, 0), word(env, 2), word(memory, 2) >> 11 & 7
    flags = sw & 63
    x = int.from_bytes(memory[14:24], 'little')
    exponent = (x >> 64 & 32767) - 16383
    return dict(image=int.from_bytes(memory, 'little'), opcode=0xdf36,
                result=int.from_bytes(bytes.fromhex(case['out']), 'little'),
                result_tag=0, flags=flags, code=2 if flags & ~control & 63 else 0,
                dest=top, pop=True, store_size=10, qualified=True, c1=sw >> 9 & 1, second=0,
                group=f'e{exponent}' if 52 <= exponent <= 59 else 'other', pc=control >> 10 & 3, id=case['id'])


def write_fixture(path, rows):
    write_rows(path, [*rows, WITNESS[0]])


if __name__ == '__main__':
    import argparse, json, lzma
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--no-fraction', action='store_true', help='Build without EXPERIMENTAL_FBSTP_FRACTIONAL')
    extra, rest = parser.parse_known_args()
    sys.argv[1:] = rest
    a = arguments(__doc__)
    base.write_fixture = write_fixture
    manifest = json.loads(lzma.decompress((base.ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    every = list(recipes(manifest, a.texts))
    rows = [row(case) for case in every if case['name'] == 'FBSTP']
    WITNESS.append(next(r for r in map(fprem_row, (c for c in every if c['name'] == 'FPREM'))
                        if r['group'] == 'normal' and r['result'] != r['image'] >> 112 & (1 << 80) - 1))
    options = ['-Pround_c1_tb.WITNESS_LAST=1'] + ([] if extra.no_fraction else ['-Pround_c1_tb.FBSTP_FRACTIONAL=1'])
    # The pc field carries RC here: FBSTP ignores PC.
    run(a, rows, {}, options, 'palim8087-fbstp-physical-check-v1',
        [a.rtl / 'experimental/palim8087_fbstp_fractional.sv'])
