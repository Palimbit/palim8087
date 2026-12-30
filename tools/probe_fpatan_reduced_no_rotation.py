# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify the reduced no-rotation candidate with cell and square cuts."""
import argparse,json
from collections import Counter
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_no_rotation_reference import J,MASK,ceil,evaluate

SEED=0x8087F330

def invert(q,rng):
    # q=floor(B*2^66/A). Pick A within the feasible normal interval.
    if not 1<<65<=q<1<<67:return None
    lo=max(J,(J<<66)//(q+1));hi=min(2*J-1,((2*J-1)<<66)//q)
    if lo>hi:return None
    for _ in range(128):
        a=rng.randrange(lo,hi+1);b=(a*q)>>66
        for bv in range(max(J,b-1),min(2*J,b+3)):
            if (bv<<66)//a==q:return a,bv
    return None

def correction(q,d,low=11,high=36,den_mode='observed'):
    n=((q>>low)*(q>>high))>>(103-low-high+2*(d-15))
    den=12*J+(n if den_mode=='observed' else 0 if den_mode=='zero' else n<<6)
    return (q>>11)-ceil(n*(q>>11),den)

def plan():
    rng=Random(SEED);pairs={}
    for d in range(15,25):
        for _ in range(48):
            a=rng.randrange(J+1,2*J);b=rng.randrange(J,a if d==15 else 2*J)
            for pc in (0,2):pairs[d,a,b,pc]='random'
    def add(q,d,pc,family):
        if not 1<<65<q<(1<<66 if d==15 else 1<<67):return False
        p=invert(q,rng)
        if p is None or (d==15 and p[1]>=p[0]) or (d,*p,pc) in pairs:return False
        pairs[d,*p,pc]=family;return True
    for d in range(15,25):
        for cell in (1<<25,(1<<25)+1,0x5555554,0x5555555,0x5555556,0x5555557,(1<<26)-1,1<<26,(1<<26)+1,(1<<27)-1):
            for delta in (-2,-1,0,1,2):
                add((cell<<40)+delta,d,0,'PC24-cell')
        for _ in range(32):
            cell=rng.randrange(1<<25,1<<26 if d==15 else 1<<27)
            for delta in (-1,0,1):add((cell<<40)+delta,d,0,'PC24-cell')
    variants=((10,36,'observed'),(12,36,'observed'),(11,35,'observed'),(11,37,'observed'),(11,36,'zero'),(11,36,'full'))
    for d in range(15,25):
        lo0,hi0=1<<65,(1<<66 if d==15 else 1<<67)-1
        def loss(q,opts):return (q>>11)-correction(q,d,*opts)
        counts=Counter();base=(11,36,'observed')
        min_k=loss(lo0,base);max_k=loss(hi0,base)
        for _ in range(1300):
            k=rng.randrange(min_k,max_k+1)
            for opt in (base,*variants):
                lo,hi=lo0,hi0
                while lo<hi:
                    q=(lo+hi)//2
                    if loss(q,opt)<=k:lo=q+1
                    else:hi=q
                for delta in (-2048,-1,0,1,2048):
                    q=lo+delta
                    if not lo0<=q<=hi0:continue
                    v=correction(q,d,*base)>>3
                    diff=[opt for opt in variants if correction(q,d,*opt)>>3!=v]
                    if diff and any(counts[opt]<16 for opt in diff) and add(q,d,2,'PC53-square-cut'):
                        for opt in diff:counts[opt]+=1
            if all(counts[k]>=16 for k in variants):break
        print('gap',d,'cuts',dict(counts),flush=True)
    for i,((d,a,b,pc),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-d,b-J);rc=i%4
        v=evaluate(x,y,pc);assert v
        alt=dict(no_clear=evaluate(x,y,pc,clear=False)[0]) if pc==0 else {f'{l}/{h}/{den}':evaluate(x,y,pc,l,h,den_mode=den)[0] for l,h,den in variants}
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,gap=d,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}',family=family,predicted=f'{v[0]:020X}',alternatives={k:f'{w:020X}' for k,w in alt.items()})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_no_rotation.py','verification/fpatan_reduced_no_rotation_reference.py','verification/fpatan_reduced_vectoring_reference.py','verification/fpatan_pc64_fixed_vector_corrected_reference.py','verification/fpatan_pc64_first_rotation_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73000,segment_gap=256);counts=Counter();results=[];failures=[]
    for r in json.loads(a.archive.read_bytes())['results']:
        x,y=int(r['x'],16),int(r['y'],16);v=evaluate(x,y,r['pc'])
        if v is None:continue
        good=r['result']==f'{v[0]:020X}' and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
        counts['archive']+=1;counts['archive-match']+=good
        if not good:failures.append(dict(r,model=f'{v[0]:020X}'))
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['result']==r['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
        key=f'pc{r["pc"]}-{r["family"]}';counts[key]+=1;counts[key+'-match']+=good
        for name,w in r['alternatives'].items():counts[key+'/'+name]+=obs['result']==w
        results.append(dict(r,**obs))
        if not good:failures.append(dict(r,**obs))
        if i%512==0:print('scout',i,len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-reduced-no-rotation-scout-v1',passed=not failures,native_capture=False,rtl_enabled=False,source_sha256=hashes,archive_sha256=sha256(a.archive.read_bytes()).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(failures),flush=True)
if __name__=='__main__':main()
