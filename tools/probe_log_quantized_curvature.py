# SPDX-License-Identifier: GPL-3.0-or-later
"""Cross-check the quantized term found in the positive dyadic PC53 log."""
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
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_coefficient_holdout import lattice
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from tangent_seed_reference import encode


def coefficient(base,exponent):
    # Count the admitted powers of the 3*2^-60 correction.
    units=Fraction(2)**(exponent+59)//3
    factor=base*(1-Fraction(3*units,1<<60))
    return Fraction(round(factor*(1<<66)),1<<66)


def plan(base):
    rng=Random(0x8087_58A2)
    for exponent,rc,sign in product(range(-59,-41),range(4),range(2)):
        delta,x,whole=operands(exponent,Fraction(1),0)
        current=coefficient(base,exponent)
        near=next_multiplier(current,rng,rc)
        y_min=-16381-exponent
        picks=((near-1,y_min),(near,-exponent),(near+1,16383),
               (rng.randrange(J,2*J),rng.randrange(y_min,16384)))
        for mi,ey in picks:
            assert J<=mi<2*J
            y=normal(ey,mi-J,sign)
            size=abs(decode_extended(y))*delta
            rounded=encode(size*current,2,magnitude_rc(sign,rc))|(sign<<79)
            old=encode(size*base,2,magnitude_rc(sign,rc))|(sign<<79)
            for operation,word in (('fyl2x',whole),('fyl2xp1',x)):
                yield dict(operation=operation,exponent=exponent,rc=rc,x=f'{word:020X}',y=f'{y:020X}',
                           control=f'{0x2ff|rc<<10:04X}',predicted=f'{rounded:020X}',linear=f'{old:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    data=args.prior.read_bytes()
    past=json.loads(data)
    assert source_hashes(past['sources_sha256'])==past['sources_sha256']
    files=(*SOURCE_FILES,'tools/probe_log_quantized_curvature.py','tools/probe_log_coefficient_holdout.py',
           'tools/probe_log_exponent58.py','tools/probe_log_intermediate_coefficient.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan(lattice(past))))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x61000,segment_gap=112),
          '1.1':hybrid_reference(intake,0x61100,80)}
    groups={}
    results=[]
    for i,row in enumerate(json.loads(frozen)):
        observations={}
        for revision,ref in refs.items():
            if revision=='1.1' and i%17:
                continue
            obs=observe(ref,row)
            normal_state=obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
            group=groups.setdefault(f"{revision}/{row['exponent']}/{row['operation']}",Counter())
            group['cases']+=1
            group['curvature_matches']+=normal_state and obs['result']==row['predicted']
            group['linear_matches']+=normal_state and obs['result']==row['linear']
            group['normal_state']+=normal_state
            observations[revision]=obs
        results.append(dict(row,observations=observations))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-positive-dyadic-curvature-v1',native_capture=False,
                prior_sha256=sha256(data).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),
                sources_sha256=hashes,counts=groups,results=results,
                linked_image_sha256={name:ref[1]['derived_image_sha256'] for name,ref in refs.items()})
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    for revision in refs:
        total=Counter()
        for key,value in groups.items():
            if key.startswith(revision+'/'):
                total.update(value)
        print(revision,dict(total),flush=True)


if __name__=='__main__':
    main()
