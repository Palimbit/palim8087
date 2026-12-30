# SPDX-License-Identifier: GPL-3.0-or-later
"""Check FPATAN at and below the minimum normal result in PC64."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from load_reference import decode_extended
from tangent_seed_reference import encode

J=1<<63
MINIMUM=Fraction(1,1<<16382)


def masked_reference(value,rc):
    unit=Fraction(1,1<<16445)
    frac,remainder=divmod(value,unit)
    if rc==0:
        frac+=int(2*remainder>unit or (2*remainder==unit and frac&1))
    elif rc==2:
        frac+=int(bool(remainder))
    return (1<<64)|frac if frac>=J else frac


def plan():
    rng=Random(0x8087_F302)
    gaps=(16381,16382,16383,16384,16385,16445,16446,16447,16448,16449,20000,32763,32764)
    for gap in gaps:
        a=2*J-1
        candidates={(J,J),(J+1,J),(J,J+1),(a,J),(J,a),(a,a)}
        candidates.update((J+rng.randrange(J),J+rng.randrange(J)) for _ in range(16))
        for xm,ym in sorted(candidates):
            power=rng.randint(gap-16382,16382)
            x,y=normal(power,xm-J),normal(power-gap,ym-J)
            ratio=decode_extended(y)/decode_extended(x)
            tiny=ratio<MINIMUM
            for rc,um in product(range(4),range(2)):
                cw=(0x3ff|rc<<10)&~(0 if um else 16)
                if not tiny:
                    expectation=encode(ratio,3,rc)
                elif um:
                    expectation=masked_reference(ratio,rc)
                else:
                    expectation=encode(ratio*(1<<24576),3,rc)
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=gap,rc=rc,um=um,
                           control=f'{cw:04X}',underflow=tiny,expected=f'{expectation:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*SOURCE_FILES,'tools/probe_fpatan_underflow.py'])
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    rows=[]
    counts=Counter()
    for index,row in enumerate(json.loads(frozen),1):
        reported=observe(ref,row)
        flags=int(reported['sw'],16)&63
        assert int(reported['sw'],16)&0x3800==0x3800
        if not row['underflow']:
            assert reported['result']==row['expected'] and reported['tag']=='3FFF' and flags==32
            scope='normal'
        elif not row['um']:
            assert reported['result']==row['expected'] and reported['tag']=='3FFF' and flags==48
            scope='wrapped-U/P'
        else:
            assert flags in (32,48) and reported['tag'] in ('7FFF','BFFF')
            scope='masked-underflow'
        counts[scope,reported['result']==row['expected'],flags,reported['tag']]+=1
        rows.append(dict(row,**reported,scope=scope))
        if index%480==0:
            print(index,len(rows),flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    summary=[dict(scope=scope,data_matches=match,flags=flags,tag=tag,count=n)
             for (scope,match,flags,tag),n in sorted(counts.items())]
    report=dict(schema='palim8087-fpatan-underflow-v1',passed=True,native_capture=False,
                plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,summary=summary,
                linked_image_sha256=ref[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
