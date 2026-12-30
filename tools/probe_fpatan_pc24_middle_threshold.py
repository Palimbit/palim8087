# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate the PC24 middle-range lost quotient bit around 4/3."""
import argparse,json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J


def plan():
    rng=Random(0x8087f345); scale=1<<26; threshold=4*scale//3
    for gap in (34,35,36,39,48,63):
        pairs={}
        for a in (J,J+1,5*J//4,3*J//2-1,*[rng.randrange(J,3*J//2) for _ in range(8)]):
            for q in range(threshold-6,threshold+7):
                if not q&1:continue
                b=((2*q+1)*a+scale)//(2*scale)
                if J<=b<2*J:pairs[a,b]='odd-cell-center'
            center=4*a//3
            for b in range(center-3,center+5):
                if J<=b<2*J:pairs[a,b]='4/3-neighbor'
            for q in (threshold-2,threshold,threshold+2):
                center=(q*a+scale-1)//scale
                for b in (center-1,center,center+1):
                    if J<=b<2*J:pairs[a,b]='cut-neighbor'
        for a,b in sorted(pairs):
            q=(b<<26)//a; x,y=normal(0,a-J),normal(-gap,b-J)
            variants={'raw':q,'ratio_ge_4_3':q&~1 if 3*b>=4*a else q,'q_ge_floor4_3':q&~1 if q>=threshold else q,'q_gt_floor4_3':q&~1 if q>threshold else q}
            yield dict(operation='fpatan',gap=gap,x=f'{x:020X}',y=f'{y:020X}',control='00FF',family=pairs[a,b],q=q,
                       predicted={k:f'{((16383-gap)<<64)|(v<<37):020X}' for k,v in variants.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--output',required=True,type=Path); a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'verification/fpatan_reduced_short_reference.py','tools/probe_fpatan_pc24_middle_threshold.py'); hashes=source_hashes(sources); out.mkdir(parents=True); frozen=canonical_json(list(plan())); (out/'plan.json').write_bytes(frozen); ref=load_reference(start=0x6d500,segment_gap=144); counts={}; results=[]
    for i,r in enumerate(json.loads(frozen)):
        seen=dict(r,**observe(ref,r)); c=counts.setdefault(r['gap'],Counter());c['n']+=1
        for mode,word in r['predicted'].items():c[mode]+=seen['result']==word
        results.append(seen)
        if (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(sources)==hashes; report=dict(schema='palim8087-fpatan-pc24-middle-threshold-v1',native_capture=False,rtl_changed=False,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results); (out/'result.json').write_bytes(canonical_json(report)+b'\n'); print({k:dict(v) for k,v in counts.items()},flush=True)
if __name__=='__main__':main()
