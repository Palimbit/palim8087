# SPDX-License-Identifier: GPL-3.0-or-later
"""Infer the PC53 logarithm coefficient on both sides of the -58 boundary."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_coefficient_holdout import lattice
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_rounding_order import coefficient_cell, intersection, on_grid


def operands(exponent, magnitude, negative):
    offset = Fraction(-1 if negative else 1,1<<-exponent) * magnitude
    offset_word = normal(exponent,int(magnitude*J)-J,negative)
    whole = 1 + offset
    anchor = exponent_of(whole)
    full_mantissa = whole * (1 << (63-anchor))
    whole_word = normal(anchor,int(full_mantissa)-J) if full_mantissa.denominator==1 else None
    return offset,offset_word,whole_word


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw=args.prior.read_bytes()
    old=json.loads(raw)
    assert source_hashes(old['sources_sha256'])==old['sources_sha256']
    linear=lattice(old)
    paths=(*SOURCE_FILES,'tools/probe_log_exponent58.py','tools/probe_log_coefficient_holdout.py',
           'tools/probe_log_intermediate_coefficient.py','tools/probe_log_rounding_order.py')
    hashes=source_hashes(paths)
    rng=Random(0x8087_58D0)
    ref=load_reference(start=0x60d00,segment_gap=96)
    receipts=[]
    results=[]
    totals=Counter()
    for exponent,negative,magnitude in product((-60,-59,-58,-57,-56,-55,-54,-52,-49,-46),(0,1),(Fraction(1),Fraction(3,2))):
        offset,raw_x,alternate=operands(exponent,magnitude,negative)
        low,high=sorted(abs(value) for value in log2_bounds(offset,offset=True))
        scale=1<<-exponent
        expected=(low+high)*scale/2
        unit=Fraction(2)**(exponent_of(expected)-63)
        cells=[(expected-512*unit,expected+512*unit,True,True)]
        coefficient=None
        for i in range(20):
            current=intersection(cells)
            if current is None:
                break
            rc=i%4
            sig=next_multiplier((current[0]+current[1])/2,rng,rc)
            y=normal((0,-29,54)[i%3],sig-J,(i//3)%2)
            row=dict(operation='fyl2xp1',x=f'{raw_x:020X}',y=f'{y:020X}',rc=rc,control=f'{0x2ff|rc<<10:04X}')
            obs=observe(ref,row)
            assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
            if i%5==0 and alternate is not None:
                matching=dict(row,operation='fyl2x',x=f'{alternate:020X}')
                second=observe(ref,matching)
                totals['equivalent_pairs']+=1
                totals['equivalent_mismatches']+=second!=obs
                results.append(dict(matching,**second))
            lo,hi,li,ui=coefficient_cell(int(obs['result'],16),y,2,rc,None)
            cells.append((lo*scale,hi*scale,li,ui))
            results.append(dict(row,**obs))
        coefficient=intersection(cells)
        lattice67=on_grid(coefficient,67)
        linear_prediction=linear*magnitude
        quadratic=linear_prediction*(1-offset/2)
        if coefficient is not None:
            lo,hi,li,ui=coefficient
            in_cell=lambda k: (k>lo or li and k==lo) and (k<hi or ui and k==hi)
            models={name:in_cell(v) for name,v in zip(('math','linear','quadratic'),(expected,linear_prediction,quadratic))}
            cell=[str(lo),str(hi),li,ui]
            shift=[float((b-linear_prediction)/unit) for b in (lo,hi)]
        else:
            cell,shift,models=None,None,{}
        totals['arguments']+=1
        totals['coefficient_possible']+=coefficient is not None
        totals['grid67_possible']+=lattice67
        for name,passed in models.items():
            totals[name]+=passed
        receipts.append(dict(exponent=exponent,negative=bool(negative),mantissa=str(magnitude),
                             model_matches=models,interval=cell,delta_linear_units=shift))
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-log-exponent58-v1',native_capture=False,prior_sha256=sha256(raw).hexdigest(),
                sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],
                totals=totals,arguments=receipts,results=results)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),dict(totals),flush=True)


if __name__=='__main__':
    main()
