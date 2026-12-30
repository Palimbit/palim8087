# SPDX-License-Identifier: GPL-3.0-or-later
"""Invert two possible rounding stages in the normal logarithm product."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import ceil, floor
from pathlib import Path

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc

PRECISION = {0: 24, 2: 53, 3: 64}
SIGNIFICAND = (1 << 64) - 1


def spacing(value, precision):
    step = Fraction(2) ** (exponent_of(value) + 1 - precision)
    return step/2 if value == Fraction(2)**exponent_of(value) else step, step


def inverse(value, precision, mode):
    before, after = spacing(value, precision)
    odd = int(value/after) & 1
    if mode == 'nearest':
        return value-before/2, value+after/2, not odd, not odd
    if mode == 'down':
        return value, value+after, True, False
    if mode == 'up':
        return value-before, value, False, True
    if odd:
        return value-before, value+after, False, False
    return value, value, True, True


def round_grid(low, high, include_low, include_high, precision):
    _, step = spacing(low, precision)
    lower = ceil(low/step)*step
    if lower == low and not include_low:
        lower += step
    before, step = spacing(high, precision)
    upper = floor(high/step)*step
    if upper == high and not include_high:
        upper -= before
    return lower, upper


def coefficient_cell(word, raw_y, pc, rc, intermediate):
    result = abs(decode_extended(word))
    y = abs(decode_extended(raw_y))
    assert 0 < result and word & ~SIGNIFICAND
    effective_rc = magnitude_rc(word >> 79, rc)
    mode = ('nearest', 'down', 'up', 'down')[effective_rc]
    low, high, li, hi = inverse(result, PRECISION[pc], mode)
    if intermediate is not None:
        width, pre_mode = intermediate
        lo, up = round_grid(low, high, li, hi, width)
        if lo > up:
            return None
        if pre_mode == 'caller':
            pre_mode = mode
        low, _, li, _ = inverse(lo,width,pre_mode)
        _, high, _, hi = inverse(up,width,pre_mode)
    return low/y, high/y, li, hi


def intersection(cells):
    if not cells or any(cell is None for cell in cells):
        return None
    lower, li = max((low, not inc) for low, _, inc, _ in cells)
    upper, hi = min((high, inc) for _, high, _, inc in cells)
    if lower > upper or (lower == upper and (li or not hi)):
        return None
    return lower, upper, not li, hi


def on_grid(cell, width):
    if cell is None:
        return False
    lower, upper = round_grid(*cell,width)
    return lower <= upper


def observations(name, capture):
    for row in capture['results']:
        y, rc = int(row['y'], 16), row['rc']
        if name == 'adaptive':
            yield (row['operation'],row['x'],2), (int(row['result'],16),y,2,rc)
        elif row['revision']=='1.3':
            pc = row['pc']
            for operation in ('fyl2x','fyl2xp1'):
                x = row['x'] if operation=='fyl2x' else row['offset_x']
                yield (operation,x,pc), (int(row['observations'][operation]['result'],16),y,pc,rc)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--adaptive',required=True,type=Path)
    parser.add_argument('--equivalent',required=True,type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=['tools/probe_log_rounding_order.py','tools/probe_fyl2xp1_unit_factor.py',
           'verification/load_reference.py','verification/f2xm1_reconstruction_reference.py']
    hashes=source_hashes(paths)
    origins={}
    totals={}
    models=[None,*product((64,65,66,67,68),('nearest','down','up','odd','caller'))]
    for name,path in (('adaptive',args.adaptive),('equivalent',args.equivalent)):
        raw=path.read_bytes()
        capture=json.loads(raw)
        assert not capture['native_capture'] and source_hashes(capture['sources_sha256'])==capture['sources_sha256']
        origins[name]=sha256(raw).hexdigest()
        groups={}
        for key,obs in observations(name,capture):
            groups.setdefault(key,[]).append(obs)
        for model in models:
            label='direct' if model is None else f'{model[0]}/{model[1]}'
            for (op,_,pc), rows in groups.items():
                stat=totals.setdefault(f'{name}/{op}/pc{pc}',{}).setdefault(label,Counter())
                stat['arguments']+=1
                cell=intersection([coefficient_cell(*row,model) for row in rows])
                stat['some-coefficient']+=cell is not None
                for width in (64,67,68):
                    stat[f'coef-{width}']+=on_grid(cell,width)
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-log-rounding-order-v1',native_capture=False,
                source_captures_sha256=origins,sources_sha256=hashes,totals=totals)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    for name,table in totals.items():
        order=sorted(table.items(),key=lambda item:tuple(item[1][k] for k in ('coef-67','some-coefficient','coef-64')),reverse=True)
        print(name, 'direct',table['direct'],'best',order[:2],flush=True)


if __name__=='__main__':
    main()
