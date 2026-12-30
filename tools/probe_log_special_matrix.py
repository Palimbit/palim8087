# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe logarithm operands injected through FRSTOR, including exceptional TOP."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from check_log_precision_exception import LogarithmMachine
from probe_binary_transcendentals import OPCODES, SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fpatan_special_scout import WORDS
from probe_fptan_precision import fp, word

WORDS = dict(WORDS, offset=(normal(-4, 0x901), 0), multiplier=(normal(0, 0x5678), 0))
SPECIAL = tuple(name for name in WORDS if name not in ('normal', 'half', 'offset', 'multiplier'))


def plan():
    for op in ('fyl2x', 'fyl2xp1'):
        ordinary_x = 'half' if op == 'fyl2x' else 'offset'
        pairs = [(special, 'multiplier') for special in SPECIAL]
        pairs += [(ordinary_x, special) for special in SPECIAL]
        pairs += [('zero', 'zero'), ('zero', 'infinity'), ('infinity', 'zero'),
                  ('qnan', 'snan'), ('snan', 'qnan'), ('qnan', 'qnan'), ('empty', 'empty')]
        for (xf, yf), (sx, sy), mask_control in product(pairs, ((0, 0), (1, 0), (0, 1)),
                                                       (0xff, 0x7e, 0x7d, 0x7b)):
            x, tx = WORDS[xf]
            y, ty = WORDS[yf]
            yield dict(operation=op, x_format=xf, y_format=yf, x=f'{x|sx<<79:020X}', y=f'{y|sy<<79:020X}',
                       x_tag=tx, y_tag=ty, control=f'{0x300 | mask_control:04X}')


def observe(ref, record):
    x, y, cw = (int(record[k], 16) for k in ('x', 'y', 'control'))
    tags = 0xfff | record['x_tag'] << 12 | record['y_tag'] << 14
    image = word(cw) + word(0x3200) + word(tags) + bytes(8)
    image += x.to_bytes(10, 'little') + y.to_bytes(10, 'little') + bytes(60)
    device = LogarithmMachine(ref)
    device.put(0x100, image)
    device.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)
               +b'\xcd\xf2'+fp(0xd9,OPCODES[record['operation']])+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before = device.get(0x300,94)
    after = device.get(0x200,94)
    sw = int.from_bytes(after[2:4], 'little')
    return dict(precondition_exact=before[:6]==image[:6] and before[14:]==image[14:],
                result=f'{int.from_bytes(after[14:24],"little"):020X}',
                st1=f'{int.from_bytes(after[24:34],"little"):020X}',top=sw>>11&7,
                sw=f'{sw:04X}',tag=f'{int.from_bytes(after[4:6],"little"):04X}',
                events=device.events)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES,'tools/probe_log_special_matrix.py','tools/probe_fpatan_special_scout.py',
                           'tools/check_log_precision_exception.py','tools/probe_round_c1_boundaries.py'))
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x75c00, segment_gap=192)
    results, failures, counts = [], [], Counter()
    for r in json.loads(frozen):
        try:
            obs=observe(ref,r)
            results.append(dict(r,**obs))
            counts['exact_preconditions'] += obs['precondition_exact']
            counts['events'] += len(obs['events'])
            counts[r['operation']] += 1
        except RuntimeError as err:
            failures.append(dict(r,error=str(err)))
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-special-matrix-v1',native_capture=False,rtl_tested=False,counts=counts,
                plan_sha256=sha256(frozen).hexdigest(),source_sha256=hashes,results=results,failures=failures,
                linked_image_sha256=ref[1]['derived_image_sha256'])
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,'failed',len(failures),flush=True)


if __name__ == '__main__':
    main()
