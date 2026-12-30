# SPDX-License-Identifier: GPL-3.0-or-later
"""Check whether one intermediate logarithm can explain multiple Y and PC."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc, possible_coefficient

J=1 << 63


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prior',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    prior_data=args.prior.read_bytes()
    prior=json.loads(prior_data)
    assert source_hashes(prior['sources_sha256'])==prior['sources_sha256']
    inputs={}
    for row in prior['results']:
        if row['family']!='historical':
            key=row['operation'],row['x']
            inputs[key]=inputs.get(key,False) or row['result']!=row['math']
    subjects=[key for key,disagree in sorted(inputs.items()) if disagree]
    subjects.extend([key for key,disagree in sorted(inputs.items()) if not disagree][::5])
    multiplier=(normal(0,0),normal(60,0),normal(-23,0,1),normal(-2,J//3),normal(5,J//7,1))
    plan=[dict(operation=op,x=x,y=f'{y:020X}',pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}')
          for (op,x),pc,y,rc in product(subjects,(0,2,3),multiplier,range(4))]
    frozen=canonical_json(plan)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    paths=[*SOURCE_FILES,'tools/probe_fyl2xp1_unit_factor.py','tools/probe_log_multiplier_intervals.py']
    hashes=source_hashes(paths)
    reference=load_reference()
    cells={}
    results=[]
    for request in plan:
        op,x,pc,rc=(request[k] for k in ('operation','x','pc','rc'))
        observed=observe(reference,request)
        y=int(request['y'],16)
        value=int(observed['result'],16)
        low,high=possible_coefficient(value,abs(decode_extended(y)),pc,magnitude_rc(value>>79,rc))
        cells.setdefault((op,x,pc),[]).append((low,high))
        results.append(dict(request,**observed))
    intervals={key:(max(lo for lo,_ in values),min(hi for _,hi in values)) for key,values in cells.items()}
    counts=Counter()
    summaries=[]
    for op,x in subjects:
        scoped=[intervals[op,x,pc] for pc in (0,2,3)]
        pc_compatible=[lo<=hi for lo,hi in scoped]
        common=max(lo for lo,_ in scoped)<=min(hi for _,hi in scoped)
        counts['single_PC_intersections']+=sum(pc_compatible)
        counts['common_PC_intersections']+=int(common)
        summaries.append(dict(operation=op,x=x,common=common,
                              intervals=[(str(lo),str(hi)) for lo,hi in scoped]))
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-log-multiplier-intervals-v1',native_capture=False,
                 subjects=len(subjects),observations=len(plan),counts=counts,
                 prior_sha256=sha256(prior_data).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=reference[1]['derived_image_sha256'],sources_sha256=hashes,
                 intervals=summaries,results=results)
    (out/'result.json').write_bytes(canonical_json(receipt)+b'\n')
    print(len(subjects),len(plan),dict(counts),flush=True)


if __name__=='__main__':
    main()
