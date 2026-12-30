# SPDX-License-Identifier: GPL-3.0-or-later
"""Probe activation of PC24 and discriminate PC53 residue correction grids."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_first_rotation_cuts import operands,first_square
from fpatan_reduced_vectoring_reference import J,vector,candidates,pack_residue,residue,ceil

SEED=0x8087F321


def plan():
    rng=Random(SEED);pairs={}
    def add(q,pc,family):
        if not 0<=q<1<<66:return False
        p=operands(q,rng)
        if p is None or vector(*p,15)[0]!=q or (*p,pc) in pairs:return False
        pairs[*p,pc]=(q,family);return True
    # Find the first active correction: preserve both neighbors of square
    # thresholds, and cover the intermediate range rather than fit one cut.
    for power in range(36):
        n=1<<power
        for v in (max(1,n-1),n,n+1):
            q=first_square(v)
            for delta in (-2,-1,0,1,2):add(q+delta,0,'PC24-square-activation')
    for k in range(13,25):
        for _ in range(8):
            q=rng.randrange(1<<k,1<<(k+1))<<40
            for delta in (-1,0,1):add(q+delta,0,'PC24-cell-activation')
    # Find transitions of each hypothesized correction directly. At least
    # one residual octant boundary must be visible in the final word.
    names=('square64','square53','square53-cubic','pc64-correction')
    def correction(q,name):
        n,k,_=residue(q);q55=q>>11;n53=n>>6
        return dict(square64=ceil(n*q55,64*(12*J+n)),square53=ceil(n53*q55,12*J+n53),
                    **{'square53-cubic':ceil(n53*q55,12*J),'pc64-correction':ceil(k,1<<17)})[name]
    counts=Counter()
    for _ in range(3000):
        target=rng.randrange(1,174763)
        for name in names:
            lo,hi=0,(1<<66)-1
            while lo<hi:
                q=(lo+hi)//2
                if correction(q,name)<=target:lo=q+1
                else:hi=q
            for delta in (-2048,-1,0,1,2048):
                q=lo+delta
                if q<0 or q>=1<<66:continue
                vs=candidates(q,(15,),2)
                families=[n for n in names[1:] if vs[n]!=vs[names[0]]]
                if not families or all(counts[f]>=96 for f in families):continue
                if add(q,2,'PC53-grid-cut'):
                    for f in families:counts[f]+=1
        if min(counts[n] for n in names[1:])>=96:break
    for i,((a,b,pc),(q,family)) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((-16367,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-15,b-J);rc=i%4
        predictions=candidates(q,(15,),pc);n,k,_=residue(q);cell=q>>40
        if pc==0:
            for shift in range(17):
                predictions[f'square-active-{shift}']=pack_residue((cell-int(cell>0 and n>>shift!=0))<<41,(15,))
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,pc=pc,rc=rc,
                   control=f'{0xff|pc<<8|rc<<10:04X}',family=family,n=n,raw_q=f'{q:017X}',
                   predictions={k:f'{v:020X}' for k,v in predictions.items()})


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_vectoring_cuts.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x72600,segment_gap=256);counts={};results=[]
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820;c=counts.setdefault(r['family'],Counter());c['cases']+=1;c['status']+=good
        for k,w in r['predictions'].items():c[k]+=good and obs['result']==w
        results.append(dict(r,**obs))
        if i%256==0:print(i,len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-vectoring-cuts-v1',native_capture=False,rtl_enabled=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(json.dumps(counts),flush=True)
if __name__=='__main__':main()
