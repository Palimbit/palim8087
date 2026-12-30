# SPDX-License-Identifier: GPL-3.0-or-later
"""Infer PC53 log coefficient cells for signed and non-dyadic significands."""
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
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_coefficient_holdout import lattice
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_rounding_order import coefficient_cell, intersection, round_grid


def samples():
    rng=Random(0x8087_58AA)
    seeds=(0,1,(1<<62)-1,1<<62,(1<<62)+1,J-1)
    for exponent in (-70,-60,-58,-57,-55,-52,-48,-44,-36,-32):
        parts=set(seeds)|{rng.randrange(J)}
        if exponent>=-60:
            mask=(1<<(-exponent))-1
            parts.add(rng.randrange(J)&~mask)
        for negative,mantissa in product((0,1),sorted(parts)):
            yield exponent,negative,Fraction(J+mantissa,J)


def in_cell(value, interval):
    lo,hi,li,ui=interval
    return (value>lo or value==lo and li) and (value<hi or value==hi and ui)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    raw=args.prior.read_bytes()
    training=json.loads(raw)
    assert source_hashes(training['sources_sha256'])==training['sources_sha256']
    base=lattice(training)
    paths=(*SOURCE_FILES,'tools/probe_log_signed_significands.py','tools/probe_log_exponent58.py',
           'tools/probe_log_intermediate_coefficient.py','tools/probe_log_rounding_order.py',
           'tools/probe_log_coefficient_holdout.py')
    hashes=source_hashes(paths)
    rng=Random(0x8087_581A)
    ref=load_reference(start=0x61600,segment_gap=96)
    results,subjects=[],[]
    stats=Counter()
    for index,(exponent,negative,magnitude) in enumerate(samples()):
        offset, x, alternate=operands(exponent,magnitude,negative)
        scale=1<<-exponent
        low,high=sorted(map(abs,log2_bounds(offset,offset=True)))
        nominal=(low+high)*scale/2
        unit=Fraction(2)**(exponent_of(nominal)-63)
        cells=[(nominal-1024*unit,nominal+1024*unit,True,True)]
        for i in range(17):
            narrowed=intersection(cells)
            if narrowed is None:
                break
            rc=i%4
            y=normal((-29,54,0)[i%3],next_multiplier((narrowed[0]+narrowed[1])/2,rng,rc)-J,(i//3)%2)
            row=dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',rc=rc,control=f'{0x2ff|rc<<10:04X}')
            obs=observe(ref,row)
            assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
            if alternate is not None and i in (0,5,11,16):
                record=dict(row,operation='fyl2x',x=f'{alternate:020X}')
                observed=observe(ref,record)
                stats['equivalent_pairs']+=1
                stats['equivalent_differences']+=observed!=obs
                results.append(dict(record,**observed))
            lo,hi,li,ui=coefficient_cell(int(obs['result'],16),y,2,rc,None)
            cells.append((lo*scale,hi*scale,li,ui))
            results.append(dict(row,**obs))
        interval=intersection(cells)
        stats['arguments']+=1
        stats['compatible']+=interval is not None
        subject=dict(exponent=exponent,negative=bool(negative),magnitude=str(magnitude),
                     x=f'{x:020X}',alternate=f'{alternate:020X}' if alternate is not None else None)
        if interval is not None:
            left,right=round_grid(*interval,67)
            measured=left if left==right else None
            stats['single_grid67']+=measured is not None
            linear=base*magnitude
            center=(interval[0]+interval[1])/2
            # Express the difference in units of the observed dyadic term.
            step=base*24*unit
            count=round((center-linear)/step)
            remainder=center-linear-count*step
            stats['integer_steps_within_one_ulp']+=abs(remainder)<unit
            stats['linear_agrees']+=in_cell(linear,interval)
            subject.update(coefficient=str(measured) if measured is not None else None,
                           interval=[str(interval[0]),str(interval[1]),*interval[2:]],
                           count=count,remaining_ulp=float(remainder/unit))
        subjects.append(subject)
        if (index+1)%32==0:
            print(index+1,flush=True)
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-log-signed-significands-v1', native_capture=False,
                prior_sha256=sha256(raw).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=ref[1]['derived_image_sha256'],counts=stats,
                subjects=subjects,results=results)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),dict(stats),flush=True)


if __name__=='__main__':
    main()
