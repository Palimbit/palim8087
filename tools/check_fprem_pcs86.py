# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FPREM in the sequencer with answers measured on the PCS 86 8087.

Every FRSTOR recipe followed by one FPREM. Word, tag, flags, TOP, C1 and the
final C0, C2 and C3 are physical; the expected status word travels in the
fixture field that FPTAN uses for its second result.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'verification'))
import check_fpatan_pcs86 as base
from check_fpatan_pcs86 import arguments, cases, number, run
from check_fptan_pcs86 import write_fixture as write_rows
from compare_pcs86_e8087 import word


def kind(v, tag):
    exponent, significand = v >> 64 & 32767, v & ((1 << 64) - 1)
    if tag == 3:
        return 'empty'
    if exponent == 32767:
        return 'infinity' if significand == 1 << 63 else 'nan'
    if exponent == 0:
        return 'zero' if significand == 0 else 'denormal'
    return 'normal' if significand >> 63 else 'unnormal'


def row(case):
    memory, save, env = (bytes.fromhex(case[k]) for k in ('memory', 'save', 'env'))
    top, control = word(memory, 2) >> 11 & 7, word(memory, 0)
    tags, sw = word(memory, 4), word(env, 2)
    a, b = number(memory, 14), number(memory, 24)
    pair = kind(a, tags >> 2 * top & 3), kind(b, tags >> 2 * ((top + 1) % 8) & 3)
    group = 'normal' if pair == ('normal', 'normal') else '/'.join(pair)
    flags = sw & 63
    return dict(image=int.from_bytes(memory, 'little'), opcode=0xd9f8, result=number(save, 14),
                result_tag=word(env, 4) >> 2 * top & 3, flags=flags, code=2 if flags & ~control & 63 else 0,
                dest=top, pop=False, store_size=0, qualified=True, c1=sw >> 9 & 1, second=sw,
                group=group, pc=control >> 8 & 3, id=case['id'])


WITNESS = []


def write_fixture(path, rows):
    # The cancellation witness must write ST(0): an ordinary reduction does.
    write_rows(path, [*rows, WITNESS[0]])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--no-cc', action='store_true', help='Leave C0-C3 and C1 out')
    extra, rest = parser.parse_known_args()
    sys.argv[1:] = rest
    a = arguments(__doc__)
    base.write_fixture = write_fixture
    kept, skipped = [], {}
    import json, lzma
    from compare_pcs86_e8087 import recipes
    manifest = json.loads(lzma.decompress((base.ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    rows = [row(case) for case in recipes(manifest, a.texts) if case['name'] == 'FPREM']
    WITNESS.append(next(r for r in rows if r['group'] == 'normal' and r['result'] != r['image'] >> 112 & (1 << 80) - 1))
    options = ['-Pround_c1_tb.WITNESS_LAST=1'] + (['-Pround_c1_tb.FPREM_CC=0'] if extra.no_cc else [])
    run(a, rows, skipped, options, 'palim8087-fprem-physical-check-v1')
