# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FSCALE and FRNDINT in the sequencer with answers measured on the PCS 86 8087.

FRSTOR recipes give the whole state. Rows written as FLDCW, FLD... after
FNINIT are replayed from an equivalent FRSTOR image: values from ST(0) up,
TOP 8-n, tags as FLD sets them, flags and C1 clear, measured C0, C2 and C3.
Word, tag, flags, TOP and C1 are physical. The group names the operand kinds;
for FRNDINT the pc field carries RC.
"""
import json
import lzma
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_fpatan_pcs86 as base
from check_fpatan_pcs86 import ROOT, arguments, number, run
from check_fprem_pcs86 import kind, row as fprem_row
from check_fptan_pcs86 import write_fixture as write_rows
from compare_pcs86_e8087 import recipes, word

OPCODES = {'FSCALE': 0xd9fd, 'd9fc': 0xd9fc, 'd9fd': 0xd9fd}
WITNESS = []


def load_tag(x):
    exponent, zero = x >> 64 & 32767, x & ((1 << 79) - 1) == 0
    return 1 if zero else 2 if exponent in (0, 32767) else 0


def expected(memory, save, env, opcode, case_id):
    top, control = word(memory, 2) >> 11 & 7, word(memory, 0)
    tags, sw = word(memory, 4), word(env, 2)
    a, b = number(memory, 14), number(memory, 24)
    pair = kind(a, tags >> 2 * top & 3), kind(b, tags >> 2 * ((top + 1) % 8) & 3)
    flags = sw & 63
    return dict(image=int.from_bytes(memory, 'little'), opcode=opcode, result=number(save, 14),
                result_tag=word(env, 4) >> 2 * top & 3, flags=flags, code=2 if flags & ~control & 63 else 0,
                dest=top, pop=False, store_size=0, qualified=True, c1=sw >> 9 & 1, second=sw,
                group=('rndint/' + pair[0]) if opcode == 0xd9fc else 'scale/' + '/'.join(pair),
                pc=control >> (10 if opcode == 0xd9fc else 8) & 3, id=case_id)


def stack_rows(texts, manifest):
    for module in manifest['modules']:
        rows = None
        for case in module.get('cases', []):
            op = re.sub(r'\s', '', ''.join(case['code'])).lower()
            if op not in ('d9fc', 'd9fd') or not case.get('stack80') or case.get('memory_le'):
                continue
            if rows is None:
                lines = (texts / (module['tag'] + '.TXT')).read_text('ascii').splitlines()
                rows = {f[0]: f for f in (x.split(',') for x in lines) if len(f) >= 9}
            env, save = bytes.fromhex(rows[case['id']][7]), bytes.fromhex(rows[case['id']][8])
            values = [int(v, 16) for v in case['stack80']]
            top, control = 8 - len(values), int(case['cw'], 16)
            tags = 0xffff
            for i, x in enumerate(values):
                tags &= ~(3 << 2 * (top + i)) | load_tag(x) << 2 * (top + i)
            # FSAVE order: ST(0) first.
            registers = b''.join(x.to_bytes(10, 'little') for x in values) + bytes(10 * top)
            image = (control.to_bytes(2, 'little') + (top << 11 | word(env, 2) & 0x4500).to_bytes(2, 'little')
                     + tags.to_bytes(2, 'little') + bytes(8) + registers)
            yield expected(image, save, env, OPCODES[op], case['id'])


def restored_rows(texts, manifest):
    for case in recipes(manifest, texts):
        if case['name'] in ('FSCALE', 'd9fc'):
            yield expected(*(bytes.fromhex(case[k]) for k in ('memory', 'save', 'env')), OPCODES[case['name']], case['id'])


def write_fixture(path, rows):
    write_rows(path, [*rows, WITNESS[0]])


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--only', choices=['FSCALE', 'FRNDINT'])
    extra, rest = parser.parse_known_args()
    sys.argv[1:] = rest
    a = arguments(__doc__)
    base.write_fixture = write_fixture
    manifest = json.loads(lzma.decompress((ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    rows = [*stack_rows(a.texts, manifest), *restored_rows(a.texts, manifest)]
    if extra.only:
        rows = [r for r in rows if (r['opcode'] == 0xd9fc) == (extra.only == 'FRNDINT')]
    WITNESS.append(next(r for r in map(fprem_row, (c for c in recipes(manifest, a.texts) if c['name'] == 'FPREM'))
                        if r['group'] == 'normal' and r['result'] != r['image'] >> 112 & (1 << 80) - 1))
    run(a, rows, {}, ['-Pround_c1_tb.WITNESS_LAST=1'], 'palim8087-scale-rndint-physical-check-v1')
