# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast exact and inexact reduced-PC FPATAN with guarded E8087."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from load_reference import decode_extended
from fpatan_exact_reduced_reference import J, evaluate
from tangent_seed_reference import encode


def plan():
    rng = Random(0x8087_7153)
    for gap in (63,64,65,127,1024,8192,16381,16382):
        pairs={(J,J), (J,J+1), (J+1,J+1), (J+1,J), ((J<<1)-1,(J<<1)-1)}
        for numerator,shift in ((3,2),(5,2),(7,3),(0x800005,23),(0x1000005,24),(0x10000000000001,52),(0x40000000000001,54)):
            low,high=J>>shift,((J<<1)-1)>>shift
            for multiple in rng.sample(range(low,high+1), min(8,high-low+1)):
                fraction=multiple<<shift
                exact=multiple*numerator
                if J<=exact<J<<1:
                    pairs.update((fraction, neighbor) for neighbor in (exact-1,exact,exact+1) if J<=neighbor<J<<1)
        for _ in range(16):
            a,b=(rng.randrange(J,J<<1) for _ in range(2))
            pairs.add((a,b))
        for a,b in sorted(pairs):
            if gap==16382 and b<a:
                continue
            x=normal(0,a-J)
            y=normal(-gap,b-J)
            for pc,rc in product((0,2),range(4)):
                word=evaluate(x,y,pc,rc)
                yield dict(operation='fpatan',x=f'{x:020X}', y=f'{y:020X}',
                           control=f'{0xff|pc<<8|rc<<10:04X}',pc=pc,rc=rc,gap=gap,
                           exact=f'{word:020X}' if word is not None else None)


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output',required=True,type=Path)
    out=cli.parse_args().output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_fpatan_reduced_exact.py','verification/fpatan_exact_reduced_reference.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    counts={}
    results=[]
    for index,row in enumerate(json.loads(frozen),1):
        x,y,pc,rc=int(row['x'],16),int(row['y'],16),row['pc'],row['rc']
        ratio=decode_extended(y)/decode_extended(x)
        selected=encode(ratio,pc,rc)
        result=observe(ref,row)
        assert int(result['sw'],16)&0x383f==0x3820 and result['tag']=='3FFF'
        count=counts.setdefault(f'pc{pc}-gap{row["gap"]}',Counter())
        count['cases']+=1
        count['selected-PC-agrees']+=int(result['result'],16)==selected
        if row['exact'] is not None:
            count['exact-candidate']+=1
            count['exact-agrees']+=result['result']==row['exact']
        results.append(dict(row,**result,selected=f'{selected:020X}'))
        if index%2048==0:
            print(index,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    data=dict(schema='palim8087-fpatan-reduced-exact-observation-v1',passed=True,
              native_capture=False,counts=counts,cases=len(results),sources_sha256=hashes,
              plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],results=results)
    (out/'result.json').write_text(json.dumps(data,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),counts=counts)))


if __name__=='__main__':
    main()
