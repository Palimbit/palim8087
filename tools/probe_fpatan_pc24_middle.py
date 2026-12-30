# SPDX-License-Identifier: GPL-3.0-or-later
"""Scout the non-directed PC24 FPATAN range immediately below short divide."""
import argparse,json
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J


def plan():
    rng=Random(0x8087f324)
    for gap in range(31,64):
        pairs={(J,J),(J+1,J),(J,J+1),(2*J-1,2*J-2),(3*J//2,9*J//8)}
        for i in range(8):pairs.add((rng.randrange(J,2*J),rng.randrange(J,2*J)))
        for i in range(5):
            a=rng.randrange(J,2*J); q=rng.randrange(1<<25,1<<27); b0=(q*a+(1<<26)-1)>>26
            for b in (b0-1,b0,b0+1):
                if J<=b<2*J:pairs.add((a,b))
        for i,(a,b) in enumerate(sorted(pairs)):
            shift=b<a; q=(b<<26)//a; result=((16383-gap-shift)<<64)|(q<<(37+shift))
            exp=rng.randrange(-6000,6001); x=normal(exp,a-J); y=normal(exp-gap,b-J)
            for rc in range(4):yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|rc<<10:04X}',gap=gap,rc=rc,predicted=f'{result:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output',required=True,type=Path); a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'verification/fpatan_reduced_short_reference.py','tools/probe_fpatan_pc24_middle.py'); hashes=source_hashes(sources); out.mkdir(parents=True); frozen=canonical_json(list(plan())); (out/'plan.json').write_bytes(frozen); reference=load_reference(start=0x6d100,segment_gap=112); summary=defaultdict(Counter); results=[]
    for i,r in enumerate(json.loads(frozen)):
        seen=dict(r,**observe(reference,r)); valid=seen['result']==r['predicted'] and seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
        c=summary[str(r['gap'])];c['cases']+=1;c['matches']+=valid; results.append(dict(seen,match=valid))
        if (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(sources)==hashes; report=dict(schema='palim8087-fpatan-pc24-middle-scout-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=reference[1]['derived_image_sha256'],summary=summary,results=results); (out/'result.json').write_bytes(canonical_json(report)+b'\n'); print({k:dict(v) for k,v in summary.items()},flush=True)

if __name__=='__main__':main()
