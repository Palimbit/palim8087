# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze FBSTP midpoint probes with the same exact low quotient residue."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fbstp_fractional_reference import BINARY_MODULUS,DECIMAL_MODULUS,packed_bcd
from probe_fbstp_midpoints import CANONICALIZE,capture
from load_reference import encode_normal

PERIOD=5**18


def plan():
    rng=Random(0x5E18251)
    for exponent in range(48,60):
        bits=exponent-46
        span=1<<bits
        inverse=pow(2,bits-61,PERIOD)
        threshold=1<<max(exponent-52,0)
        counts={threshold//2,threshold-1,threshold,threshold+1,threshold*3//2,
                2*threshold-1,2*threshold,2*threshold+1}
        phases={Fraction(1,n) for n in (65536,4096,256,64,8)}
        cells={(0,phase) for phase in phases}
        cells.update((k,Fraction(phase,16)) for k,phase in product(counts,(1,8,15)) if 0<=k<span)
        for tail,phase in sorted(cells):
            residue=int((tail+phase)*PERIOD/span)
            first=residue*inverse%PERIOD
            lo=-(-((1<<exponent)-first)//PERIOD)
            hi=(min(1<<(exponent+1),DECIMAL_MODULUS)-1-first)//PERIOD
            if lo>hi:
                continue
            ranks={lo,hi,*[lo+(hi-lo)*offset//7 for offset in range(1,7)],rng.randint(lo,hi)}
            for rank in sorted(ranks):
                decimal=first+rank*PERIOD
                quotient,remainder=divmod(decimal*BINARY_MODULUS,DECIMAL_MODULUS)
                assert quotient%span==tail
                raw=encode_normal(Fraction(2*decimal-1,2))
                expected=packed_bcd(raw)
                assert expected is not None
                yield dict(angle=f'{raw:020X}',control='03FF',integer=decimal,exponent=exponent,
                           tail=tail,phase=str(phase),remainder=remainder,predicted=f'{expected:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=[*CANONICALIZE,'tools/probe_fbstp_periodic_cells.py','verification/fbstp_fractional_reference.py']
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    rows=[]
    counts=Counter()
    cells={}
    for index,row in enumerate(json.loads(frozen),1):
        actual=capture(reference,row)
        assert int(actual['sw'],16)&63==0
        predicted=row['predicted']
        increment=actual['bcd']!=predicted
        counts[row['exponent'],increment]+=1
        key=(row['exponent'],row['tail'],row['phase'])
        assert increment==cells.setdefault(key,increment)
        rows.append(dict(row,**actual))
        if index%512==0:
            print(index,flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    summary=[dict(exponent=e,matches=counts[e,False],differences=counts[e,True])
             for e in sorted({key[0] for key in counts})]
    report=dict(schema='palim8087-fbstp-periodic-cells-v1',native_capture=False,
                plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=reference[1]['derived_image_sha256'],
                equivalent_residue_groups=len(cells),summary=summary,results=rows)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
