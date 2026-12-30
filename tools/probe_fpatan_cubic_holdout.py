# SPDX-License-Identifier: GPL-3.0-or-later
"""Hold out operands on both sides of the measured FPATAN cubic transitions."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from fpatan_pc53_band_reference import J, SCALE, QUOTIENT_CUTS, WORD_CUTS, expected
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def plan():
    rng=Random(0x8087_24D9)
    for gap,cuts in QUOTIENT_CUTS.items():
        for k,cut in enumerate(cuts,1):
            pairs={}
            for index in range(13):
                a=(J,J+1,J+827)[index] if index<3 else J+rng.randrange(J//80)
                for cell in (cut-2,cut-1,cut,cut+1):
                    bottom=ceil(Fraction((8*cell+k)*a,8*SCALE))
                    upper=ceil(Fraction((8*cell+k+1)*a,8*SCALE))
                    for b in (bottom-1,bottom,bottom+1,(bottom+upper)//2,upper-1,upper):
                        assert J<=b<2*J
                        pairs[a,b]='transition'
                for b in (a,a+1,2*J-1):
                    pairs[a,b]='control'
            for index,((a,b),family) in enumerate(sorted(pairs.items())):
                rc=index%4
                exponent=rng.choice((gap-16382,16383,0,rng.randrange(-7000,7001)))
                x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
                word,corr=expected(a,b,gap)
                cell,tail=divmod((8*b*SCALE)//a,8)
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,
                           control=f'{0x2ff|rc<<10:04X}',transition=k,correction=corr,
                           family=family,cell=cell,tail=tail,predicted=f'{word:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--transitions',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw=args.transitions.read_bytes()
    observations=json.loads(raw)
    assert source_hashes(observations['sources_sha256'])==observations['sources_sha256']
    for sample in observations['thresholds']:
        low,high=map(Fraction,sample['common'])
        cut=Fraction(WORD_CUTS[sample['gap']][sample['count']-1],J)
        assert low<cut<=high and sample['compatible']
    paths=(*SOURCE_FILES,'tools/probe_fpatan_cubic_holdout.py','tools/check_e8087_revision_controls.py',
           'verification/fpatan_pc53_band_reference.py')
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x61700,segment_gap=112),
          '1.1':hybrid_reference(intake,0x61800,80)}
    results=[]
    counts={}
    for index,row in enumerate(json.loads(frozen)):
        compared={}
        for revision,ref in refs.items():
            if revision=='1.1' and index%13:
                continue
            obs=observe(ref,row)
            correct=(obs['result']==row['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820)
            stats=counts.setdefault(f"{revision}/{row['gap']}/{row['transition']}",Counter())
            stats['cases']+=1
            stats['matches']+=correct
            compared[revision]=dict(obs,agrees=correct)
        results.append(dict(row,observations=compared))
        if (index+1)%512==0:
            print(index+1,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-cubic-holdout-v1',native_capture=False,counts=counts,
                sources_sha256=hashes,training_sha256=sha256(raw).hexdigest(),
                plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256={v:ref[1]['derived_image_sha256'] for v,ref in refs.items()},results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),counts,flush=True)


if __name__=='__main__':
    main()
