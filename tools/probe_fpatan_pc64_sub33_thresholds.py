# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate PC64 FPATAN residue transitions without assuming exact cubic rounding."""
import argparse,json
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J,MASK

SEED=0x8087f335
DOMAINS=((32,0),(31,1))

def classify(r):
    x,y=(int(r[k],16) for k in ('x','y'));a,b=x&MASK,y&MASK
    d=r['gap'];shift=int(b<a)
    q8=(b<<(66+shift))//a;q,tail=divmod(q8,8)
    v=int(r['result'],16);exp=16383-d-shift
    assert r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
    if v>>64!=exp:return None
    return d,shift,q,tail,(v&MASK)-q

def pair(q,tail,shift,rng):
    q8=q*8+tail;scale=1<<(66+shift)
    low=max(J,(J*scale)//(q8+1))
    high=min(2*J-1,((2*J-1)*scale)//q8+1)
    for _ in range(4096):
        a=rng.randrange(low,high+1);b=(q8*a+scale-1)//scale
        if J<=b<2*J and int(b<a)==shift and (b*scale)//a==q8:
            return a,b
    return None

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_sub33_thresholds.py','verification/fpatan_reduced_short_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True)
    original=json.loads(a.scout.read_bytes());data=defaultdict(dict);counts=Counter();results=[];transitions=[]
    for r in original['results']:
        if r['pc']!=3:continue
        item=classify(r)
        if not item:continue
        d,sh,q,t,delta=item
        if (d,sh) not in DOMAINS:continue
        cell=data[d,sh,t];assert q not in cell or cell[q]==delta
        cell[q]=delta
    ref=load_reference(start=0x6fc40,segment_gap=256);rng=Random(SEED)
    def sample(d,sh,q,t,rc=0):
        operands=pair(q,t,sh,rng)
        if operands is None:counts['unsampled-cells']+=1;return None
        aa,bb=operands;anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
        x,y=normal(anchor,aa-J),normal(anchor-d,bb-J)
        row=dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',chosen_cell=f'{q:016X}',tail=t)
        obs=dict(row,**observe(ref,row));results.append(obs);v=classify(obs)
        assert v and v[:4]==(d,sh,q,t),v
        return v[-1]
    for (d,sh,t),cells in sorted(data.items()):
        items=sorted(cells.items());before=items[0];found=[]
        for after in items[1:]:
            if after[1]==before[1]:before=after;continue
            assert after[1]==before[1]-1,(d,sh,t,before,after)
            found.append((before,after));before=after
        for (lo,lval),(hi,hval) in found:
            start=(lo,hi);consistent=True;reason=None
            while hi-lo>1:
                mid=(lo+hi)//2;v=None
                for cell in [mid,*[mid+sgn*k for k in range(1,17) for sgn in (-1,1)]]:
                    if lo<cell<hi:
                        v=sample(d,sh,cell,t)
                        if v is not None:mid=cell;break
                if v is None:consistent=False;reason='no sampled pair in remaining interior';break
                if v==lval:lo=mid
                elif v==hval:hi=mid
                else:consistent=False;reason=f'unexpected delta {v}';break
            checks=[]
            if hi-lo<=33:
                for q,expected in ((lo,lval),(hi,hval)):
                    for rc in range(4):
                        v=sample(d,sh,q,t,rc);checks.append(v)
                        if v!=expected:consistent=False;reason='denominator or RC changes cell'
            entry=dict(gap=d,normalize=sh,tail=t,before=lval,after=hval,initial_lo=f'{start[0]:016X}',initial_hi=f'{start[1]:016X}',last_before=f'{lo:016X}',first_after=f'{hi:016X}',checked=checks,resolved=consistent and hi-lo==1,reason=reason)
            transitions.append(entry);counts['resolved' if entry['resolved'] else 'unresolved']+=1
            print(entry,flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-sub33-thresholds-v1',native_capture=False,rtl_changed=False,seed=SEED,sources_sha256=hashes,scout_sha256=sha256(a.scout.read_bytes()).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],obs=len(results),counts=counts,transitions=transitions,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print('thresholds',dict(counts),'observations',len(results))
if __name__=='__main__':main()
