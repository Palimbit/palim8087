# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent rounding-cell and admission-edge tests at FPATAN gaps 24 and 25."""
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
from fpatan_pc53_24_25_reference import J, SCALE, PREFIX_SCALE, expected, thresholds
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def plan():
    rng=Random(0x8087_243E)
    for gap in (24,25):
        pairs={}
        for i in range(32):
            a=rng.randrange(J+4096,J+J//45) if i%2 else rng.randrange(J+4096,2*J-4096)
            b=rng.randrange(J+8192,2*J-8192)
            q=(b*SCALE)//a
            _,_,count=expected(a,b,gap)
            for t in (0,count,7):
                side=ceil(Fraction((8*q+t)*a,8*SCALE))
                for delta in (-2,-1,0,1,2):
                    if J<=side+delta<2*J:
                        pairs[a,side+delta]='rounding'
            # Bracket the band with neighbors outside it, forcing the
            # tentative quotient's eighth to be the one that would differ.
            for root in thresholds(gap):
                k=thresholds(gap).index(root)+1
                for prefix in (root-1,root,root+1,root+2):
                    center=(prefix*SCALE)//PREFIX_SCALE
                    for qedge in (center-2,center+2):
                        side=ceil(Fraction((8*qedge+k)*a,8*SCALE))
                        if J<=side<2*J:
                            pairs[a,side]='guard-edge'
        for offset in (0,1,2,2047,2048,2049,J-1):
            pairs[J,J+offset]='exact-cell'
            pairs[J+offset,J]='exact-cell'
        for i, ((a,b),family) in enumerate(sorted(pairs.items())):
            ex=rng.choice((gap-16382,0,16383,rng.randrange(-6000,9001)))
            rc=i%4
            x,y=normal(ex,a-J),normal(ex-gap,b-J)
            word,uncertain,count=expected(a,b,gap)
            yield dict(operation='fpatan',gap=gap,x=f'{x:020X}',y=f'{y:020X}',rc=rc,
                       control=f'{0x2ff|rc<<10:04X}',family=family,uncertain=uncertain,
                       coefficient=count,predicted=f'{word:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_24_25_holdout.py','tools/check_e8087_revision_controls.py',
           'verification/fpatan_pc53_24_25_reference.py','verification/fpatan_pc53_residue_reference.py')
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x60e00,segment_gap=80),
          '1.1':hybrid_reference(intake,0x60f00,112)}
    results=[]
    groups={}
    for i,row in enumerate(json.loads(frozen)):
        observations={}
        for version,ref in refs.items():
            if version=='1.1' and i%11:
                continue
            obs=observe(ref,row)
            match=(obs['result']==row['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820)
            stage=groups.setdefault(f"{version}/{row['gap']}/{row['family']}",Counter())
            stage['cases']+=1
            stage['guarded']+=row['uncertain']
            stage['matches']+=match
            stage['admitted_mismatch']+=not row['uncertain'] and not match
            observations[version]=dict(obs,agrees=match)
        results.append(dict(row,observations=observations))
        if (i+1)%512==0:
            print(i+1,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-24-25-holdout-v1',native_capture=False,sources_sha256=hashes,
                plan_sha256=sha256(frozen).hexdigest(),counts=groups,results=results,
                linked_image_sha256={name:ref[1]['derived_image_sha256'] for name,ref in refs.items()})
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),groups,flush=True)


if __name__=='__main__':
    main()
