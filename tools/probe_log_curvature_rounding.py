# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure the final internal bit of the positive dyadic log coefficient."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_coefficient_holdout import lattice
from probe_log_intermediate_coefficient import J, next_multiplier
from probe_log_quantized_curvature import coefficient
from probe_log_rounding_order import coefficient_cell, intersection, round_grid


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    data=args.prior.read_bytes()
    training=json.loads(data)
    assert source_hashes(training['sources_sha256'])==training['sources_sha256']
    base=lattice(training)
    sources=(*SOURCE_FILES,'tools/probe_log_curvature_rounding.py','tools/probe_log_quantized_curvature.py',
             'tools/probe_log_intermediate_coefficient.py','tools/probe_log_rounding_order.py',
             'tools/probe_log_coefficient_holdout.py')
    hashes=source_hashes(sources)
    ref=load_reference(start=0x61200,segment_gap=96)
    rng=Random(0x8087_58D3)
    results=[]
    measured=[]
    histogram=Counter()
    for ex in range(-60,-41):
        target=coefficient(base,ex)
        base_scale=1<<-ex
        unit=Fraction(1,1<<66)
        cells=[(target-8*unit,target+8*unit,True,True)]
        x=normal(ex,0)
        for i in range(20):
            interval=intersection(cells)
            if interval is None:
                break
            rc=i%4
            sig=next_multiplier((interval[0]+interval[1])/2,rng,rc)
            y=normal((-50,0,47)[i%3],sig-J,(i//3)%2)
            request=dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',rc=rc,control=f'{0x2ff|rc<<10:04X}')
            observed=observe(ref,request)
            assert observed['tag']=='3FFF' and int(observed['sw'],16)&0x383f==0x3820
            l,h,cl,ch=coefficient_cell(int(observed['result'],16),y,2,rc,None)
            cells.append((l*base_scale,h*base_scale,cl,ch))
            results.append(dict(request,**observed))
        interval=intersection(cells)
        if interval is None:
            measurement=dict(exponent=ex,compatible=False)
        else:
            lo,hi=round_grid(*interval,67)
            error=int((lo-target)/unit) if lo==hi else None
            histogram[str(error)]+=1
            measurement=dict(exponent=ex,compatible=True,delta_67=error,
                             interval=[str(interval[0]),str(interval[1]),interval[2],interval[3]])
        measured.append(measurement)
    assert source_hashes(sources)==hashes
    result=dict(schema='palim8087-log-curvature-rounding-v1',native_capture=False,sources_sha256=hashes,
                linked_image_sha256=ref[1]['derived_image_sha256'],prior_sha256=sha256(data).hexdigest(),
                histogram=histogram,measurements=measured,results=results)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(result)+b'\n')
    print(len(results),dict(histogram),[(r['exponent'],r.get('delta_67')) for r in measured],flush=True)


if __name__=='__main__':
    main()
