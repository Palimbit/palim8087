# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge the inferred dyadic FYL2XP1 coefficient at product boundaries."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from tangent_seed_reference import encode

J=1 << 63


def lattice(prior):
    groups=prior['common'].values()
    lower=max(Fraction(v['interval'][0]) for v in groups)
    upper=min(Fraction(v['interval'][1]) for v in groups)
    scale=1 << 66
    word=lower*scale // 1 + 1
    assert lower < Fraction(word,scale) < upper < Fraction(word+1,scale)
    return Fraction(word,scale)


def requests(coefficient):
    rng=Random(0x8087_F9CA)
    for exponent, sign, fraction, rc in product(
        (-16382,-16380,-12031,-2001,-129,-97,-70,-67,-66,-65,-64),
        (0,1), (0,1,2,J-1), (0,1,2,3),
    ):
        x=normal(exponent,fraction,sign)
        center=rng.randrange(J + J//8,2*J-J//8)
        unit=Fraction(2)**(exponent_of(center*coefficient)-52)
        boundary=(center*coefficient//unit+(Fraction(1,2) if rc==0 else 0))*unit
        edge=int(boundary/coefficient)
        for index,sig in enumerate((edge,edge+1,rng.randrange(J,2*J))):
            e_bottom=max(-16382,-16381-exponent)
            ey=(e_bottom, -exponent if -exponent<=16383 else 16383, rng.randrange(e_bottom,16384))[index]
            sy=(index^sign^(rc&1))&1
            y=normal(ey,sig-J,sy)
            value=coefficient*Fraction(2)**exponent*abs(decode_extended(y))
            negative=sign^sy
            result=(negative<<79)|encode(value,2,magnitude_rc(negative,rc))
            yield dict(operation='fyl2xp1', x=f'{x:020X}', y=f'{y:020X}', exponent=exponent,
                       control=f'{0x2ff | rc << 10:04X}', sign=sign, family=fraction,
                       edge=index!=2, predicted=f'{result:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw=args.prior.read_bytes()
    prior=json.loads(raw)
    assert not prior['native_capture'] and source_hashes(prior['sources_sha256'])==prior['sources_sha256']
    coefficient=lattice(prior)
    paths=(*SOURCE_FILES,'tools/probe_log_coefficient_holdout.py','tools/check_e8087_revision_controls.py')
    hashes=source_hashes(paths)
    frozen=canonical_json(list(requests(coefficient)))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x60640,segment_gap=96),
          '1.1':hybrid_reference(intake,0x60670,64)}
    results=[]
    groups={}
    for i,row in enumerate(json.loads(frozen)):
        observations={}
        for version, reference in refs.items():
            if version=='1.1' and i%11:
                continue
            obs=observe(reference,row)
            normal_response=obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
            group=groups.setdefault(f"{version}/{row['exponent']}/{row['family']}",Counter())
            group['observations']+=1
            group['matches']+=normal_response and obs['result']==row['predicted']
            group['nonstandard_state']+=not normal_response
            observations[version]=obs
        results.append(dict(row,observations=observations))
        if (i+1)%256==0:
            print(i+1,flush=True)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-coefficient-holdout-v1',native_capture=False,
                coefficient=str(coefficient), prior_sha256=sha256(raw).hexdigest(),
                plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                linked_image_sha256={key:ref[1]['derived_image_sha256'] for key,ref in refs.items()},
                groups=groups, results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),len(groups),flush=True)


if __name__=='__main__':
    main()
