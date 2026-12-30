# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast masked F2XM1 directed rounding with exact interval predictions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_directed_underflow_reference import ceildiv, evaluate
from f2xm1_nearest_underflow_reference import MATH_SPAN, NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS, relative_bounds
from f2xm1_tiny_interval_reference import LOWER, UPPER


def plan():
    rng = Random(0x8087_2D1C)
    first, last = (1 << 63) + 1, ceildiv(NORMAL_PRODUCT, UPPER) - 1
    for pc in (0, 2):
        quantum = 1 << (136 - PRECISIONS[pc])
        units = range(ceildiv(first * UPPER, quantum) + 1, last * LOWER // quantum)
        input_family = {sig: 'interior' for sig in rng.sample(range(first, last), 384)}
        for unit in rng.sample(units, 192):
            for factor in (LOWER, UPPER, UPPER + 1):
                center = ceildiv(unit * quantum, factor)
                for sig in range(center-2,center+3):
                    input_family[sig] = 'unit-boundary'
        for distance, label in ((quantum, 'promotion'), (quantum//2, 'early-carry'), (0,'normal-boundary')):
            for factor in (LOWER, UPPER, UPPER + 1):
                center = ceildiv(NORMAL_PRODUCT-distance, factor)
                for sig in range(center-12,center+13):
                    input_family[sig] = label
        for index, (sig, family) in enumerate(sorted(input_family.items())):
            for rc in (1, 2):
                pm, iem = index & 1, (index >> 1) & 1
                cw = 0x5f | (pc<<8) | (rc<<10) | (pm<<5) | (iem<<7)
                yield dict(raw=f'{MATH_SPAN|sig:020X}', pc=pc, rc=rc, cw=f'{cw:04X}', pm=pm, iem=iem,
                           family=family, repeat=index % 128 == 0)


def verify(reference, row):
    raw, pc, rc = int(row['raw'],16), row['pc'], row['rc']
    found = capture(reference,row)
    word, flags = int(found['result'],16), int(found['sw'],16) & 63
    assert int(found['sw'],16) & 0x3800 == 0x3800
    assert found['events'] == ([] if row['pm'] or row['iem'] else ['f2xm1'])
    if row['repeat']:
        assert capture(reference,row,True) == found
    expected, classification = evaluate(raw,pc,rc)
    if expected is not None:
        lo, hi, precision, _ = relative_bounds(raw)
        shift = 64 - PRECISIONS[pc]
        unit = 1 << (precision + shift)
        sig = raw & (MATH_SPAN - 1)
        if rc == 1:
            a,b = sig*lo//unit, sig*hi//unit
        else:
            a,b = ceildiv(sig*lo,unit), ceildiv(sig*hi,unit)
        assert (a << shift) == (b << shift) == expected
    matches = expected is not None and word == expected and flags == 32 and found['tag'] == 'BFFF'
    return dict(row, **found, flags=flags, classification=classification, matches=matches,
                candidate=f'{expected:020X}' if expected is not None else None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    output = cli.parse_args().output.resolve()
    if not is_build_output(output,ROOT) or output.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_directed.py', 'tools/probe_f2xm1_minimum_exponent.py',
             'verification/f2xm1_directed_underflow_reference.py', 'verification/f2xm1_nearest_boundary_reference.py',
             'verification/f2xm1_nearest_underflow_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    rows = [verify(reference,case) for case in json.loads(frozen)]
    counts = {}
    for pc in (0,2):
        for rc in (1,2):
            mode = [row for row in rows if row['pc']==pc and row['rc']==rc]
            admitted = [row for row in mode if row['classification']=='bounded']
            counts[f'pc{pc}-rc{rc}'] = dict(observed=len(mode), bounded=len(admitted),
                word_status_agrees=sum(r['matches'] for r in admitted),
                special_integer_bit=sum(int(r['result'],16)==1<<63 for r in admitted),
                flags=dict(Counter(f'{r["flags"]:02X}' for r in mode)),
                by_class=dict(Counter(r['classification'] for r in mode)))
    assert source_hashes(files) == hashes and (output/'plan.json').read_bytes() == frozen
    receipt = dict(schema='palim8087-f2xm1-directed-observations-v1', passed=True, native_capture=False,
                   counts=counts, plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                   linked_image_sha256=reference[1]['derived_image_sha256'], results=rows)
    (output/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
