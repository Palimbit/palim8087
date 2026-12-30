# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise incoming C1, both P masks and IEM with the new short quotient."""
import argparse,json
from collections import defaultdict,Counter
from hashlib import sha256
from itertools import product
from random import Random
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,MASK,BITS,evaluate
from probe_round_c1_boundaries import observe,SOURCES


def main():
    cli=argparse.ArgumentParser(description=__doc__); cli.add_argument('--plan',required=True,type=Path); cli.add_argument('--output',required=True,type=Path); a=cli.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():cli.error('new build output required')
    groups=defaultdict(list)
    for r in json.loads(a.plan.read_bytes()):
        x,y=(int(r[k],16) for k in ('x','y')); pc,rc=r['pc'],r['rc']; left,right=x&MASK,y&MASK; _,tail=divmod(right<<BITS[pc],left)
        groups[(pc,rc,right<left,bool(tail))].append(r)
    # Three quarters has exact raw fixed quotient but normalizes down one bit.
    for pc,rc in product(BITS,range(4)):
        x=(16383<<64)|(3*J//2); y=((16383-64)<<64)|(9*J//8)
        groups[(pc,rc,True,False)].append(dict(x=f'{x:020X}',y=f'{y:020X}',pc=pc,rc=rc))
    assert len(groups)==32
    rng=Random(0x8087f3a5); plan=[]
    for g in sorted(groups):
        row=rng.choice(groups[g]); x,y=(int(row[k],16) for k in ('x','y')); pc,rc=row['pc'],row['rc']; result,c1=evaluate(x,y,pc,rc)
        for pm,iem,seed in product(range(2),repeat=3):
            plan.append(dict(kind='fpatan',group='P-unmasked' if pm==0 else 'P-masked',a=x,b=y,pc=pc,rc=rc,prior_c1=seed,pm=pm,iem=iem,
                             opcode=0xd9f3,memory_width=0,expected=result,flags=32,expected_c1=c1))
    out.mkdir(parents=True); frozen=canonical_json(plan); (out/'plan.json').write_bytes(frozen)
    sources=(*SOURCES,'tools/probe_fpatan_reduced_short_seeded.py','verification/fpatan_reduced_short_reference.py'); hashes=source_hashes(sources); ref=load_reference(start=0x6c210,segment_gap=128); results=[]; totals=Counter(); failures=[]
    for r in plan:
        seen=observe(ref,r); good=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800
        totals[r['group']]+=1; totals[r['group']+'-matches']+=good; results.append(seen)
        if not good:failures.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-reduced-short-seeded-v1',passed=not failures,original_chip_tested=False,linked_image_sha256=ref[1]['derived_image_sha256'],sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),totals=totals,failures=failures,rows=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n'); print(dict(totals),len(failures),failures[:2],flush=True); assert not failures

if __name__=='__main__':main()
