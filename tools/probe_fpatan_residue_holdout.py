# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent FPATAN validation at the measured fixed-point square boundary."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from math import ceil
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from fpatan_pc53_correction_reference import J, SQUARE_CUTOFF, correction
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def plan():
    rng=Random(0x8087_32AC)
    offsets=(0,Fraction(1,32),Fraction(1,8),Fraction(3,16),Fraction(1,4),Fraction(3,4),Fraction(127,128))
    for gap in range(26,31):
        pairs={}
        divisors=[J,J+1,3*J//2,3*J//2+1,2*J-1]
        divisors.extend(rng.randrange(J,2*J) for _ in range(12))
        for a in divisors:
            b=rng.randrange(J+8192,2*J-8192)
            cell=(b << 52)//a
            for offset,delta in product(offsets,(-1,0,1)):
                candidate=int((Fraction(cell)+offset)*a/(1<<52)) + delta
                if J<=candidate<2*J and (candidate << 52)//a in (cell-1,cell,cell+1):
                    pairs[a,candidate]='quotient-octant'
            if gap in (29,30):
                critical=ceil(SQUARE_CUTOFF*a/(1<<(30-gap)))
                for delta in (-(1<<22),-16384,-257,-16,-2,-1,0,1,2,16,257,16384,1<<22):
                    if J<=critical+delta<2*J:
                        pairs[a,critical+delta]='square-word'
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            rc=i%4
            exponent=rng.choice((gap-16382,-293,16383))
            x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
            expected,active,borrow=correction(a,b,gap)
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,
                       control=f'{0x2ff | rc<<10:04X}',family=family,
                       predicted=f'{expected:020X}',active=active,borrow=borrow)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_residue_holdout.py','tools/check_e8087_revision_controls.py',
           'verification/fpatan_pc53_correction_reference.py')
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x60800,segment_gap=112),
          '1.1':hybrid_reference(intake,0x60900,64)}
    totals={}
    results=[]
    for i,row in enumerate(json.loads(frozen)):
        observed={}
        for version,ref in refs.items():
            if version=='1.1' and i%13:
                continue
            result=observe(ref,row)
            match=(result['result']==row['predicted'] and result['tag']=='3FFF'
                   and int(result['sw'],16)&0x383f==0x3820)
            counter=totals.setdefault(f"{version}/{row['gap']}",Counter())
            counter['cases']+=1
            counter['matches']+=match
            counter['square-word']+=row['family']=='square-word'
            observed[version]=dict(result,agrees=match)
        results.append(dict(row,observations=observed))
        if (i+1)%512==0:
            print(i+1,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-fpatan-pc53-residue-holdout-v1',native_capture=False,
                 sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256={v:r[1]['derived_image_sha256'] for v,r in refs.items()},
                 totals=totals,results=results)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(len(results),totals,flush=True)


if __name__=='__main__':
    main()
