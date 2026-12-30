# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare wide exponent reduced-PC FPATAN with frozen and fresh E8087."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from itertools import product
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,MASK,BITS,evaluate

SEED=0x8087f3c1


def predictions(row):
    raw_x,raw_y,cw=(int(row[k],16) for k in ('x','y','control'))
    result=evaluate(raw_x,raw_y,(cw>>8)&3,(cw>>10)&3)
    if result is None:return None
    word,c1=result
    return dict(predicted=f'{word:020X}',predicted_c1=c1)


def plan():
    rng=Random(SEED)
    gaps=(64,65,66,67,91,128,511,2047,8191,16380,16381,16382)
    for gap,pc in product(gaps,BITS):
        bits=BITS[pc]; pairs={}
        for a in (J,J+1,J+2,2*J-1):
            for b in (a-1,a,a+1,J,2*J-1):
                if J<=b<2*J:pairs[a,b]='equal/boundary'
        # Neighbors of raw fixed-quotient grid, including a selected quotient
        # exactly at a cut when the operands permit it.
        for i in range(10):
            a=rng.randrange(J,2*J); cut=rng.randrange(1<<(bits-1),2<<bits)
            b0=(cut*a+(1<<bits)-1)>>bits
            for b in range(b0-2,b0+3):
                if J<=b<2*J:pairs[a,b]='fixed-cut-neighbor'
        for i in range(16):pairs[rng.randrange(J,2*J),rng.randrange(J,2*J)]='random'
        # Exact quotients with nonzero bits outside the standard PC grid.
        for a in (J,J+(J>>1),J+(J>>2)):
            for cut in (1<<bits,(1<<bits)+1,(1<<bits)+3):
                n=cut*a
                if n%(1<<bits)==0 and J<=n>>bits<2*J:pairs[a,n>>bits]='exact-grid'
        for idx,((a,b),family) in enumerate(sorted(pairs.items())):
            if gap==16382 and b<a:continue
            bias=(gap+1,32766,rng.randrange(gap+1,32767))[idx%3]
            x=normal(bias-16383,a-J); y=normal(bias-gap-16383,b-J)
            for rc in range(4):
                row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|pc<<8|rc<<10:04X}',
                         pc=pc,rc=rc,gap=gap,family=family)
                yield dict(row,**predictions(row))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','absolute','output'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('use a new build directory')
    old=json.loads((ROOT/'evidence/fpatan-reduced-exact-20261118.json').read_bytes()); assert sha256(a.archive.read_bytes()).hexdigest()==old['software']['report_sha256']; assert sha256(a.absolute.read_bytes()).hexdigest()==old['absolute_exponent_repeat']['report_sha256']
    files=(*SOURCE_FILES,'tools/probe_fpatan_reduced_short.py','verification/fpatan_reduced_short_reference.py'); hashes=source_hashes(files)
    archives=[]
    for file in (a.archive,a.absolute):
        rows=json.loads(file.read_bytes())['results']; archives += [dict(r,**predictions(r)) for r in rows if predictions(r) is not None]
    fresh=list(plan()); frozen=canonical_json(fresh); out.mkdir(parents=True); (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x6bf10,segment_gap=96); totals=Counter(); failures=[]; results=[]
    for label,rows in [('archive',archives),('fresh',fresh)]:
        for i,row in enumerate(rows):
            seen=row if label=='archive' else dict(row,**observe(ref,row)); pc=(int(row['control'],16)>>8)&3
            ok=seen['result']==row['predicted'] and seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==(0x3820|int(row['predicted_c1'])<<9)
            totals[label]+=1; totals[label+'-pc'+str(pc)]+=1; totals[label+'-matches']+=ok; totals[label+'-C1-set']+=row['predicted_c1']
            if not ok:failures.append(dict(seen,source=label))
            results.append(dict(seen,source=label))
            if label=='fresh' and (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-reduced-short-reference-v1',passed=not failures,native_capture=False,seed=SEED,
                sources_sha256=hashes,archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),absolute_sha256=sha256(a.absolute.read_bytes()).hexdigest(),
                plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],totals=totals,failures=failures,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n'); print(dict(totals),len(failures),failures[:3],flush=True); assert not failures

if __name__=='__main__':main()
