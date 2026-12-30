# SPDX-License-Identifier: GPL-3.0-or-later
"""Run F2XM1 in the sequencer with answers measured on the PCS 86 8087.

Same method as check_fpatan_pcs86.py: word, tag, flags, TOP and C1 are
physical. Most F2XM1 rows were loaded with FLD after FNINIT; they are replayed
from an equivalent FRSTOR image with TOP 7 and the measured C0, C2 and C3.
"""
import json
import lzma
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'verification'))
from check_fpatan_pcs86 import ROOT, arguments, number, run
from compare_pcs86_e8087 import recipes, word
from f2xm1_physical_reference import GENERAL, admitted

ZERO = lambda v: v & ((1 << 79) - 1) == 0


def group(x, tag):
    if not admitted(x):
        return 'special'
    if tag != int(ZERO(x)):
        return 'forced-tag'
    return 'zero' if ZERO(x) else 'general' if x >> 64 & 32767 >= GENERAL else 'tiny'


def expected(image, x, sw, tags, top, result, case_id, tag):
    control = word(image, 0)
    flags = sw & 63
    return dict(image=int.from_bytes(image, 'little'), opcode=0xd9f0, result=result,
                result_tag=tags >> 2 * top & 3, flags=flags, code=2 if flags & ~control & 63 else 0,
                dest=top, pop=False, store_size=0, qualified=True, c1=sw >> 9 & 1,
                group=group(x, tag), pc=control >> 8 & 3, id=case_id)


def stack_rows(texts):
    """Cases written as FLDCW, FLD, F2XM1 with one stack operand."""
    manifest = json.loads(lzma.decompress((ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    for module in manifest['modules']:
        rows = None
        for case in module.get('cases', []):
            if re.sub(r'\s', '', ''.join(case['code'])).lower() != 'd9f0' or len(case.get('stack80', [])) != 1:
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
            yield expected(image, x, sw, tags, 7, number(save, 14), case['id'], tag)


def restored_rows(texts):
    """Cases restored with FRSTOR, where the whole state is given."""
    manifest = json.loads(lzma.decompress((ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    for case in recipes(manifest, texts):
        if case['name'] != 'F2XM1':
            continue
        memory, save, env = (bytes.fromhex(case[k]) for k in ('memory', 'save', 'env'))
        top = word(memory, 2) >> 11 & 7
        yield expected(memory, number(memory, 14), word(env, 2), word(env, 4), top, number(save, 14), case['id'],
                       word(memory, 4) >> 2 * top & 3)


if __name__ == '__main__':
    a = arguments(__doc__)
    rows = [*stack_rows(a.texts), *restored_rows(a.texts)]
    run(a, rows, {}, ['-Pround_c1_tb.F2XM1=1'], 'palim8087-f2xm1-physical-check-v1')
