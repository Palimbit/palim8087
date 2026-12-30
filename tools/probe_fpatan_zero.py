# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe zero Y at the FPATAN endpoint, without enabling special formats."""
import argparse,json
from collections import Counter
from itertools import product
from random import Random
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J

SEED=0x8087F352

def plan():
    rng=Random(SEED)
    pairs=[(-16382,J),(-16382,2*J-1),(-16381,J),(-16380,J+1),(-1,J),(0,J),(1,2*J-1),(16383,J),(16383,2*J-1)]
    pairs.extend((rng.randrange(-16381,16383),rng.randrange(J,2*J)) for _ in range(7))
    for (e,s),pc,rc,sign in product(pairs,(0,2,3),range(4),range(2)):
        x=normal(e,s-J);y=sign<<79
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc,sign_zero=sign,x_power=e,control=f'{0xff|pc<<8|rc<<10:04X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_zero.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73a00,segment_gap=256);results=[];counts=Counter()
    for r in rows:
        obs=observe(ref,r);results.append(dict(r,**obs));counts[(r['pc'],r['sign_zero'],obs['result'],obs['sw'],obs['tag'])]+=1
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    grouped=[dict(pc=pc,sign_zero=s,result=w,status=sw,tag=t,count=n) for (pc,s,w,sw,t),n in sorted(counts.items())]
    report=dict(schema='palim8087-fpatan-zero-scout-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],groups=grouped,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(grouped,flush=True)
if __name__=='__main__':main()
