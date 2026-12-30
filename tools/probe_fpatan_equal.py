# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the exact X=Y endpoint separately from the strict FPATAN guard."""
import argparse,json
from collections import Counter
from pathlib import Path
from random import Random
from itertools import product
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded

J=1<<63
SEED=0x8087F333
def plan():
    rng=Random(SEED)
    pairs=[(-16382,J),(-16382,2*J-1),(16383,J),(16383,2*J-1),(0,J),(0,J+1),(0,2*J-1),(0,3*J//2)]
    pairs.extend((rng.randrange(-16000,16001),rng.randrange(J,2*J)) for _ in range(16))
    for (e,s),pc,rc in product(pairs,(0,2,3),range(4)):
        x=normal(e,s-J);yield dict(operation='fpatan',x=f'{x:020X}',y=f'{x:020X}',pc=pc,rc=rc,gap=0,control=f'{0xff|pc<<8|rc<<10:04X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_equal.py','tools/probe_round_c1_boundaries.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73400,segment_gap=256);results=[];counts=Counter();seeded=[]
    for r in rows:
        obs=observe(ref,r);results.append(dict(r,**obs));counts[(r['pc'],obs['result'],obs['sw'],obs['tag'])]+=1
    # An exact angle is still inexact as an 80-bit binary number. Check
    # whether software publishes P and C1 consistently under seeded controls.
    rng=Random(SEED+1)
    for pc,rc in product((0,2,3),range(4)):
        choices=[r for r in results if r['pc']==pc and r['rc']==rc]
        r=rng.choice(choices);x=int(r['x'],16)
        for pm,iem,seed in product(range(2),repeat=3):
            req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=x,pc=pc,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(r['result'],16),flags=int(r['sw'],16)&63,expected_c1=int(r['sw'],16)>>9&1)
            obs=observe_seeded(ref,req);seeded.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    groups=[dict(pc=pc,result=v,status=sw,tag=tag,count=n) for (pc,v,sw,tag),n in sorted(counts.items())]
    seeded_ok=sum(r['fields_match'] and r['c1_match'] and r['events']==r['expected_events'] and r['sw']&0x3800==0x3800 for r in seeded)
    report=dict(schema='palim8087-fpatan-equal-scout-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],groups=groups,seeded_matched=seeded_ok,results=results,seeded=seeded)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(groups,'seeded',seeded_ok,len(seeded),flush=True)
if __name__=='__main__':main()
