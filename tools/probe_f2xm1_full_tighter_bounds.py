# SPDX-License-Identifier: GPL-3.0-or-later
"""Test tighter PC64 masked F2XM1 bounds before selecting RTL changes."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_directed_conditions import observe
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_division_exact_reference import DIVISORS, INTEGER_BIT
from f2xm1_full_directed_reference import LOWER, QUANTUM, UPPER
from f2xm1_full_masked_reference import admission as previous
from f2xm1_full_narrow_reference import NARROW_LOWER, selection

TIGHT_LOW, TIGHT_HIGH = NARROW_LOWER, UPPER


def plan(seed):
    rng = Random(seed)
    fractions=set(range(INTEGER_BIT, INTEGER_BIT+768))
    # Near the minimum fraction the interval narrows below half of a PC64 unit.
    for upper in (INTEGER_BIT + (1<<57), INTEGER_BIT + (1<<58), DIVISORS[0]):
        fractions.update(rng.sample(range(INTEGER_BIT, upper), 4096))
        units = rng.sample(range(INTEGER_BIT*TIGHT_HIGH//QUANTUM+1, upper*TIGHT_LOW//QUANTUM),384)
        for unit in units:
            for offset in (0, QUANTUM//4, QUANTUM//2, 3*QUANTUM//4):
                for edge in (LOWER, TIGHT_LOW, TIGHT_HIGH):
                    center=(unit*QUANTUM+offset)//edge
                    fractions.update(range(center-1,center+3))
    groups=defaultdict(list)
    for fraction in sorted(fractions):
        if not INTEGER_BIT <= fraction < DIVISORS[0]:
            continue
        raw=(1<<64)|fraction
        for rc in range(4):
            before,_=previous(raw,rc)
            after,direction=selection(raw,rc)
            if before is not None:
                assert before==after, (raw,rc,before,after)
            if after is None:
                group='ambiguous'
            elif rc==0 and after&1:
                group='new-odd-nearest'
            elif rc in (0,2) and direction is not None:
                group=f'new-known-c1-{direction}'
            else:
                group='new-word' if before is None else 'previous-word'
            groups[rc,group].append((raw,before,after,direction))
    for (rc,group), rows in sorted(groups.items()):
        for raw,before,after,direction in rng.sample(rows,min(len(rows),128)):
            yield dict(raw=f'{raw:020X}',pc=3,rc=rc,cw=f'{0x3ff|rc<<10:04X}',group=group,
                       old=None if before is None else f'{before:020X}',
                       candidate=None if after is None else f'{after:020X}',
                       candidate_c1=direction, pool_size=len(rows))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path)
    cli.add_argument('--seed',default=0x8087_4A64,type=lambda value:int(value,0))
    args=cli.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_f2xm1_full_tighter_bounds.py','tools/probe_f2xm1_directed_conditions.py',
           'verification/f2xm1_full_directed_reference.py','verification/f2xm1_full_masked_reference.py',
           'verification/f2xm1_nearest_boundary_reference.py','verification/f2xm1_tiny_interval_reference.py',
           'verification/f2xm1_full_narrow_reference.py','verification/f2xm1_division_exact_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan(args.seed)))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    counts=defaultdict(Counter)
    results=[]
    for index,row in enumerate(json.loads(frozen),1):
        current=counts[f"RC{row['rc']}-{row['group']}"]
        current['sampled']+=1
        current['pool_size']=row['pool_size']
        outputs=[observe(ref,row,c1) for c1 in (0,1)]
        assert outputs[0]==outputs[1]
        observed=outputs[0]
        if row['candidate'] is not None:
            current['word-agrees']+=observed['result']==row['candidate']
            current['flags-and-tag-agree']+=observed['flags']==(48 if row['rc'] in (0,3) else 32) and observed['tags']=='BFFF'
        if row['candidate_c1'] is not None:
            current['C1-agrees']+=observed['c1']==row['candidate_c1']
        results.append(dict(row,observed=observed))
        if index%256==0:
            print(index,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-f2xm1-pc64-tighter-bounds-v1',passed=True,native_capture=False,
                 qualifies_RTL=False,coefficient_bounds=[f'{TIGHT_LOW:018X}',f'{TIGHT_HIGH:018X}'],
                 cases=len(results),runs=2*len(results),counts=counts,sources_sha256=hashes,random_seed=args.seed,
                 linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),results=results)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),counts=counts)))


if __name__=='__main__':
    main()
