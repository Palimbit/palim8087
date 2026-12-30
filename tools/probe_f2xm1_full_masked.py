# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast masked PC64 nearest and chop with guarded E8087 and exact grids."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from probe_f2xm1_full_directed import plan as directed_plan
from f2xm1_division_exact_reference import DIVISORS, FRACTION_MASK, INTEGER_BIT
from f2xm1_full_directed_reference import LOWER, QUANTUM, UPPER
from f2xm1_full_masked_reference import admission, nearest_direction
from f2xm1_nearest_underflow_reference import nearest_units
from f2xm1_reference import relative_bounds


def plan():
    rng = Random(0x8087_6403)
    samples = {int(row['raw'],16) & FRACTION_MASK: row['family'] for row in directed_plan() if row['rc']==1}
    for parity in (0,1):
        grid = range((INTEGER_BIT*UPPER//QUANTUM+2)&~1 | parity, INTEGER_BIT-2, 2)
        for unit in rng.sample(grid, 96):
            for edge in (QUANTUM//4, QUANTUM//2, 3*QUANTUM//4):
                target = unit*QUANTUM+edge
                for coefficient in (LOWER,UPPER):
                    center=target//coefficient
                    for fraction in range(center-1,center+2):
                        if INTEGER_BIT <= fraction < DIVISORS[0]:
                            samples[fraction] = 'midpoint-neighbor'
    for index, (fraction, family) in enumerate(sorted(samples.items())):
        raw = (1 << 64) | fraction
        pm, iem = index&1, (index>>1)&1
        for rc in (0,3):
            cw=0x35f | rc<<10 | pm<<5 | iem<<7
            word,outcome=admission(raw,rc)
            direction=nearest_direction(raw,word) if rc==0 and word is not None else None
            yield dict(raw=f'{raw:020X}', pc=3, rc=rc, cw=f'{cw:04X}', family=family,
                       pm=pm,iem=iem, candidate=f'{word:020X}' if word is not None else None,
                       classification=outcome,direction=direction,repeat=index%164==0)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path)
    out=cli.parse_args().output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_f2xm1_full_masked.py','tools/probe_f2xm1_full_directed.py',
           'tools/probe_f2xm1_minimum_exponent.py','verification/f2xm1_full_masked_reference.py',
           'verification/f2xm1_full_directed_reference.py','verification/f2xm1_nearest_boundary_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    rows=[]
    counts={rc:Counter() for rc in (0,3)}
    for index, item in enumerate(json.loads(frozen),1):
        raw,rc=int(item['raw'],16),item['rc']
        result=capture(reference,item)
        if item['repeat']:
            assert capture(reference,item,True)==result
        sw=int(result['sw'],16)
        assert sw&0x3800==0x3800
        flags=sw&63
        assert result['events']==([] if item['pm'] or item['iem'] else ['f2xm1'])
        tally=counts[rc]
        tally[item['classification']]+=1
        if item['candidate'] is not None:
            low,high,bits,_=relative_bounds(raw)
            fraction=raw & FRACTION_MASK
            grid=1<<bits
            model=nearest_units if rc==0 else int.__floordiv__
            expected=int(item['candidate'],16)
            assert model(low*fraction,grid)==model(high*fraction,grid)==expected
            tally['agrees']+=result['result']==item['candidate'] and result['tag']=='BFFF' and flags==48
            if item['direction'] is not None:
                tally['known-C1']+=1
                tally['C1-agrees']+=item['direction']==(sw>>9&1)
        rows.append(dict(item,**result,flags=flags))
        if index%2048==0:
            print(index,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-f2xm1-full-masked-observations-v1',passed=True,native_capture=False,
                 cases=len(rows),counts=counts,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=reference[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(rows),counts=counts)))


if __name__=='__main__':
    main()
