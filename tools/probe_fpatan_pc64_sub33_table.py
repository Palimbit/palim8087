# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay measured PC64 cuts and independently sample their neighbors."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_sub33_thresholds import pair,classify
from fpatan_pc64_sub33_threshold_reference import J,MASK,CUT32,CUT31_SHIFT,evaluate

SEED=0x8087f336

def plan(seed):
    rng=Random(seed)
    groups={}
    for d,shift,cuts in ((32,0,CUT32),(31,1,CUT31_SHIFT)):
        pairs={}
        for _ in range(500):
            a,b=rng.randrange(J,2*J),rng.randrange(J,2*J)
            if (b<a)==shift:pairs[a,b]='random'
        for t,cut in enumerate(cuts):
            if cut>=2*J:continue
            for q in (cut-3,cut-2,cut-1,cut,cut+1,cut+2,cut+3):
                for _ in range(4):
                    p=pair(q,t,shift,rng)
                    if p is not None:pairs[p]='cut-neighbor'
        for a in (J,J+1,5*J//4,3*J//2,2*J-1):
            for b in (a-1,a,a+1,J,J+1,2*J-1):
                if J<=b<2*J and (b<a)==shift:pairs[a,b]='normalization'
        if d==32:
            for b in (3*J//2,3*J//2+1,3*J//2+2):pairs[J,b]='exact-missing-cell'
        groups[d,shift]=pairs
    for (d,shift),pairs in groups.items():
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
            x,y=normal(anchor,a-J),normal(anchor-d,b-J)
            for rc in (range(4) if family in ('exact-missing-cell','normalization') or i%53==0 else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,
                           control=f'{0x3ff|rc<<10:04X}',family=family)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','thresholds','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_sub33_thresholds.py','tools/probe_fpatan_pc64_sub33_table.py','verification/fpatan_pc64_sub33_threshold_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True)
    ref=load_reference(start=0x6fd20,segment_gap=256);fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen)
    counts=Counter();rows=[];failures=[]
    for source,items in [('scout',json.loads(a.scout.read_bytes())['results']),('thresholds',json.loads(a.thresholds.read_bytes())['results']),('fresh',fresh)]:
        for r in items:
            if r['pc']!=3:continue
            x,y=(int(r[k],16) for k in ('x','y'));p=evaluate(x,y)
            if p is None:continue
            seen=r if source!='fresh' else dict(r,**observe(ref,r))
            good=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820 and int(seen['result'],16)==p[0]
            counts[source]+=1;counts[source+'-matches']+=good
            row=dict(seen,source=source,predicted=f'{p[0]:020X}');rows.append(row)
            if not good:failures.append(row)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-sub33-table-v1',passed=not failures,native_capture=False,rtl_changed=False,seed=SEED,scout_sha256=sha256(a.scout.read_bytes()).hexdigest(),thresholds_sha256=sha256(a.thresholds.read_bytes()).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],sources_sha256=hashes,counts=counts,results=rows,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(counts),len(failures),failures[:3],flush=True)
if __name__=='__main__':main()
