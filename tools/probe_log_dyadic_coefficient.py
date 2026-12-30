# SPDX-License-Identifier: GPL-3.0-or-later
"""Test a shared linear coefficient in the very small logarithm domain."""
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
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_rounding_order import coefficient_cell, intersection, on_grid


def subjects():
    for sign, exponent, fraction in product(range(2),(-16370,-4096,-512,-128,-96,-66,-64,-63,-62,-59), (0,1)):
        x1 = normal(exponent,fraction,sign)
        yield 'fyl2xp1', x1, exponent, sign, fraction
        step = decode_extended(x1)
        if fraction or exponent < (-64 if sign else -63):
            continue
        argument = 1+step
        window = exponent_of(argument)
        significand = argument * (1 << (63-window))
        if significand.denominator==1:
            x=normal(window,int(significand)-J)
            yield 'fyl2x', x, exponent, sign, fraction


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'tools/probe_log_dyadic_coefficient.py','tools/probe_log_intermediate_coefficient.py',
           'tools/probe_log_rounding_order.py')
    hashes=source_hashes(paths)
    reference=load_reference(start=0x60600,segment_gap=80)
    rng=Random(0x8087_67FA)
    results=[]
    details=[]
    groups={}
    for operation,x,ex,sign,fraction in subjects():
        value=decode_extended(x)
        x1=value if operation=='fyl2xp1' else value-1
        lo,hi=sorted(abs(v) for v in log2_bounds(x1,offset=True))
        # Store a normalized coefficient, to compare across argument exponents.
        scale=Fraction(2)**-ex
        center=(lo+hi)*scale/2
        unit=Fraction(2)**(exponent_of(center)-63)
        cells=[(center-512*unit,center+512*unit,True,True)]
        for index in range(18):
            rc=index%4
            c=intersection(cells)
            if c is None:
                break
            sig=next_multiplier((c[0]+c[1])/2,rng,rc)
            y=normal((0,7,-3)[index%3],sig-J,(index//3)%2)
            row=dict(operation=operation,x=f'{x:020X}',y=f'{y:020X}',rc=rc,control=f'{0x2ff|rc<<10:04X}')
            obs=observe(reference,row)
            assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x383f==0x3820
            a,b,ai,bi=coefficient_cell(int(obs['result'],16),y,2,rc,None)
            cells.append((a*scale,b*scale,ai,bi))
            results.append(dict(row,**obs))
        c=intersection(cells)
        if c is not None and ex<=-66:
            groups.setdefault((operation,sign,fraction),[]).append(c)
        details.append(dict(operation=operation,x=f'{x:020X}',exponent=ex,sign=sign,fraction=fraction,
                            interval=[str(c[0]),str(c[1]),c[2],c[3]] if c else None,
                            grid67=on_grid(c,67)))
    common={}
    for group,cells in sorted(groups.items()):
        c=intersection(cells)
        common['/'.join(map(str,group))]=dict(count=len(cells),compatible=c is not None,grid67=on_grid(c,67),
            interval=[str(c[0]),str(c[1]),c[2],c[3]] if c else None)
    totals=Counter(compatible=sum(r['interval'] is not None for r in details),arguments=len(details),
                   observations=len(results),on_grid67=sum(r['grid67'] for r in details))
    assert source_hashes(paths)==hashes
    report=dict(schema='palim8087-dyadic-log-coefficient-v1',native_capture=False,sources_sha256=hashes,
                linked_image_sha256=reference[1]['derived_image_sha256'],totals=totals, common=common,
                results=results,details=details)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(totals),common,flush=True)


if __name__=='__main__':
    main()
