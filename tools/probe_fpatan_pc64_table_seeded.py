# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify all observed PC64 table regions with PM/IEM/C1 seeded states."""
import argparse,json
from collections import defaultdict,Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_pc64_sub33_threshold_reference import J,MASK,CUT32,CUT31_SHIFT,evaluate

SEED=0x8087f337

def fields(x,y):
    a,b=x&MASK,y&MASK;d=(x>>64)-(y>>64);shift=b<a
    q8,remainder=divmod(b<<(66+shift),a);q,t=divmod(q8,8)
    cuts=CUT32 if d==32 else CUT31_SHIFT
    jam=t|bool(remainder)
    delta=int(d==32 and t>=6)-int(q>=cuts[t])
    jam_delta=int(d==32 and jam>=6)-int(q>=cuts[jam])
    return d,t,int(q>=cuts[t]),delta,delta!=jam_delta

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--table',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    prev=json.loads((ROOT/'evidence/fpatan-sub33-20261204.json').read_bytes())
    raw=a.table.read_bytes();assert sha256(raw).hexdigest()==prev['evidence']['pc64-table/result.json']['sha256']
    table=json.loads(raw);assert table['passed'] and len(table['results'])==4389
    sources=('tools/probe_fpatan_pc64_table_seeded.py','tools/probe_round_c1_boundaries.py','verification/fpatan_pc64_sub33_threshold_reference.py','tools/run_e8087_reference.py')
    hashes=source_hashes(sources);groups=defaultdict(list);sensitive=[]
    for r in table['results']:
        x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y)
        assert v==(int(r['result'],16),False)
        d,t,branch,delta,diff=fields(x,y)
        groups[d,t,branch,r['rc']].append(r)
        if diff:sensitive.append(r)
    assert sensitive
    rng=Random(SEED);ref=load_reference(start=0x6fe20,segment_gap=256)
    out.mkdir(parents=True);seeded=[];failures=[]
    for group,rows in sorted(groups.items()):
        # Where possible select a witness distinguishing the raw low bit from sticky.
        pick=[r for r in rows if fields(int(r['x'],16),int(r['y'],16))[-1]]
        r=rng.choice(pick or rows);x,y=(int(r[k],16) for k in ('x','y'));rc=r['rc']
        for pm,iem,seed in product(range(2),repeat=3):
            row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,
                     pc=3,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,
                     expected=int(r['result'],16),flags=32,expected_c1=0)
            obs=observe_seeded(ref,row);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
            seeded.append(obs)
            if not good:failures.append(obs)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-table-seeded-v1',passed=not failures,native_capture=False,
                table_sha256=sha256(raw).hexdigest(),sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],
                groups=len(groups),cases=len(seeded),matches=len(seeded)-len(failures),raw_vs_jammed_witnesses=len(sensitive),
                sensitive=sensitive,seeded=seeded,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print('groups',len(groups),'seeded',len(seeded),'raw vs jam',len(sensitive),'failures',len(failures),flush=True)
if __name__=='__main__':main()
