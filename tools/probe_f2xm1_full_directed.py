# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure directed PC64 candidates before selecting any experimental RTL."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_division_exact_reference import DIVISORS, EXACT_FRACTIONS, INTEGER_BIT
from f2xm1_full_directed_reference import LOWER, QUANTUM, UPPER, admission
from f2xm1_reference import relative_bounds


def plan():
    rng = Random(0x8087_6464)
    samples = {sig: 'interior' for sig in rng.sample(range(INTEGER_BIT, DIVISORS[0]), 768)}
    for target in rng.sample(range(INTEGER_BIT * UPPER // QUANTUM + 1, INTEGER_BIT), 256):
        for candidate in (LOWER,UPPER):
            edge = target * QUANTUM // candidate
            for sig in range(edge - 2,edge + 3):
                if sig >= INTEGER_BIT:
                    samples[sig] = 'unit-boundary'
    for center in DIVISORS:
        for sig in range(center - 24, center + 25):
            samples[sig] = 'normal-boundary'
    for sig in EXACT_FRACTIONS:
        samples[sig] = 'exact-divisor'
    for index, (sig, family) in enumerate(sorted(samples.items())):
        for rc in (1,2):
            iem, pm = (index >> 1)&1, index&1
            cw = 0x35f | rc << 10 | iem << 7 | pm << 5
            raw = (1 << 64) | sig
            word, outcome = admission(raw,rc)
            yield dict(raw=f'{raw:020X}', rc=rc, pc=3, cw=f'{cw:04X}', pm=pm, iem=iem, family=family,
                       candidate=f'{word:020X}' if word is not None else None,
                       classification=outcome, repeat=index%128==0)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    out = cli.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_full_directed.py', 'tools/probe_f2xm1_minimum_exponent.py',
             'verification/f2xm1_full_directed_reference.py','verification/f2xm1_division_exact_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference = load_reference()
    counts = {rc:Counter() for rc in (1,2)}
    rows = []
    for request in json.loads(frozen):
        raw, rc = int(request['raw'],16), request['rc']
        result = capture(reference,request)
        if request['repeat']:
            assert capture(reference,request,True) == result
        sw = int(result['sw'],16)
        assert sw & 0x3800 == 0x3800
        flags = sw & 63
        assert result['events'] == ([] if request['pm'] or request['iem'] else ['f2xm1'])
        count = counts[rc]
        count[request['classification']] += 1
        if request['candidate'] is not None:
            x = raw & ((1<<64)-1)
            minimum, maximum, precision, _ = relative_bounds(raw)
            grid = 1 << precision
            adjust = grid - 1 if rc==2 else 0
            assert (x*minimum + adjust)//grid == (x*maximum + adjust)//grid == int(request['candidate'],16)
            count['agrees'] += result['result']==request['candidate'] and flags==32 and result['tag']=='BFFF'
            count['c1_set'] += (sw >> 9)&1
            count['promoted'] += int(result['result'],16)==1<<63
        rows.append(dict(request, **result, flags=flags))
    assert source_hashes(files) == hashes and (out/'plan.json').read_bytes() == frozen
    summary = dict(schema='palim8087-f2xm1-full-directed-observations-v1',passed=True,native_capture=False,
                   sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                   linked_image_sha256=reference[1]['derived_image_sha256'],counts=counts,cases=len(rows),results=rows)
    (out/'result.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(rows),counts=counts)))


if __name__=='__main__':
    main()
