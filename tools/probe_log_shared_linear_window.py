# SPDX-License-Identifier: GPL-3.0-or-later
"""Find where both logarithms leave the common small-argument coefficient."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_coefficient_holdout import lattice
from probe_log_intermediate_coefficient import next_multiplier, J
from tangent_seed_reference import encode


def plan(coefficient):
    rng=Random(0x8087_B8AA)
    for exponent,sign,rc in product(range(-64,-45),range(2),range(4)):
        offset=Fraction(-1 if sign else 1,1<<-exponent)
        value=1+offset
        scaling=exponent_of(value)
        mantissa=value * (1 << (63-scaling))
        pairs=[('fyl2xp1',normal(exponent,0,sign))]
        if mantissa.denominator==1:
            pairs.append(('fyl2x', normal(scaling,int(mantissa)-J)))
        for i in range(3):
            multiplier=next_multiplier(coefficient,rng,rc) + i-1
            y_sign=(i+rc+sign)%2
            y=normal((-80,1,77)[i],multiplier-J,y_sign)
            magnitude=coefficient*abs(decode_extended(y))*abs(offset)
            result_sign=sign^y_sign
            expected=(result_sign<<79)|encode(magnitude,2,magnitude_rc(result_sign,rc))
            for op,x in pairs:
                yield dict(operation=op,x=f'{x:020X}',y=f'{y:020X}',control=f'{0x2ff|rc<<10:04X}',
                           exponent=exponent,sign=sign,predicted=f'{expected:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--coefficient',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw=args.coefficient.read_bytes()
    capture=json.loads(raw)
    assert source_hashes(capture['sources_sha256'])==capture['sources_sha256']
    coefficient=lattice(capture)
    files=(*SOURCE_FILES,'tools/probe_log_shared_linear_window.py','tools/probe_log_coefficient_holdout.py',
           'tools/probe_log_intermediate_coefficient.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan(coefficient)))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60a00,segment_gap=64)
    counts={}
    results=[]
    for row in json.loads(frozen):
        obs=observe(ref,row)
        assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
        entry=counts.setdefault(f"{row['exponent']}/{row['sign']}/{row['operation']}",Counter())
        entry['observations']+=1
        entry['matches']+=obs['result']==row['predicted']
        results.append(dict(row,**obs))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-linear-window-v1',native_capture=False,coefficient=str(coefficient),
                coefficient_capture_sha256=sha256(raw).hexdigest(),sources_sha256=hashes,
                plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],
                results=results,counts=counts)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    failing=sorted(int(key.split('/')[0]) for key,v in counts.items() if v['observations']!=v['matches'])
    print(len(results), 'first exponent with disagreement', min(failing,default=None),flush=True)


if __name__=='__main__':
    main()
