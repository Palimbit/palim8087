# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the one-bit FPATAN residual correction with independent quotient boundaries."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from math import isqrt
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from fpatan_pc53_residue_reference import cube_floor, model
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J = 1 << 63
SCALE = 1 << 52


def plan():
    rng = Random(0x8087_258C)
    for gap in range(24,32):
        subjects={}
        for index in range(11):
            a=(J+8193*rng.randrange(1024) if index<5 else rng.randrange(J+8192,2*J-8192))|1
            for target in (Fraction(9,16),Fraction(7,10),Fraction(3,4),Fraction(1),Fraction(7,5),
                           Fraction(23,16),Fraction(29,16),Fraction(31,16)):
                expected_sig=int(a*target)
                if not J<=expected_sig<2*J:
                    continue
                q=int(expected_sig*SCALE//a)
                edge=Fraction((8*q+1)*a,8*SCALE)
                for delta in (-1,0,1,31):
                    b=int(edge)+delta
                    if J<=b<2*J:
                        subjects[a,b]='eighth-boundary'
                b=(q*a + SCALE - 1)//SCALE
                if J<=b<2*J:
                    subjects[a,b]='cell-base'
            if gap in (29,30):
                a=J+rng.randrange(J//4) if gap==30 else 3*J//2+rng.randrange(J//2)
                b=isqrt(2*a*a if gap==30 else a*a//2)
                for difference in (-8193,-2048,-2,-1,0,1,2,2048,8193):
                    if J<=b+difference<2*J:
                        subjects[a,b+difference]='square-boundary'
        if gap in (24,25):
            for index in range(6):
                a = J+rng.randrange(J//32)
                for k in (range(1,6) if gap==24 else (4,)):
                    root = cube_floor(Fraction(3*k*a**3,2))
                    for delta in (-(1<<26),-(1<<25),-131072,-1,0,1,131072,1<<25,1<<26):
                        if J<=root+delta<2*J:
                            subjects[a,root+delta]='cube-boundary'
        for a,b in ((J,J),(J+1,J),(J,J+1),(2*J-1,J),(J,2*J-1),(2*J-1,2*J-1)):
            subjects[a,b]='significand-edge'
        for index,((a,b),family) in enumerate(sorted(subjects.items())):
            rc=index%4
            exponent=rng.choice((gap-16382,0,16383))
            x,y=normal(exponent,a-J),normal(exponent-gap,b-J)
            word,uncertain,correction=model(a,b,gap)
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,
                       control=f'{0x2ff | rc << 10:04X}',family=family,
                       predicted=f'{word:020X}',uncertain=uncertain,correction=correction)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    paths = (*SOURCE_FILES, 'tools/probe_fpatan_eighth_correction.py','tools/check_e8087_revision_controls.py',
             'verification/fpatan_pc53_residue_reference.py')
    hashes = source_hashes(paths)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x60400,segment_gap=64),
          '1.1':hybrid_reference(intake,0x60500,80)}
    groups={}
    results=[]
    for index,row in enumerate(json.loads(frozen),1):
        observed={}
        for version,ref in refs.items():
            if version=='1.1' and index%7:
                continue
            obs=observe(ref,row)
            match=(obs['result']==row['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820)
            stats=groups.setdefault(f"{version}/{row['gap']}/{row['family']}",Counter())
            stats['cases']+=1
            stats['matches']+=match
            stats['guarded']+=row['uncertain']
            stats['admitted_mismatch']+=not match and not row['uncertain']
            observed[version]=dict(obs,agrees=match)
        results.append(dict(row,observations=observed))
        if index%512==0:
            print(index,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc53-eighth-correction-v1',native_capture=False,
                sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256={k:v[1]['derived_image_sha256'] for k,v in refs.items()},
                counts=groups,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),groups,flush=True)


if __name__=='__main__':
    main()
