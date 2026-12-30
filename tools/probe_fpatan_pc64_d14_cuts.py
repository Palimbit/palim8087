# SPDX-License-Identifier: GPL-3.0-or-later
"""Discriminate square/product controls and the last reconstruction grid in d14."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_d14_holdout import angle_word,pair_for_q,vector,J,C14,ANGLE
from fpatan_pc64_first_rotation_reference import residue
from probe_fpatan_pc64_first_rotation_cuts import first_square,floor_square

SEED=0x8087F3142


def stepwise(q):
    # Negative hypothesis: round the intermediate i=15 sum to 64 bits
    # before adding the i=14 constant, rather than preserving its GRS.
    low=residue(q)[2]+ANGLE
    scale=16 if low>=1<<67 else 8
    low=(low+scale//2)//scale*scale
    total=low+(C14<<1);carry=total.bit_length()-67
    word=(total+(4<<carry))>>(3+carry)
    if word==2*J:word=J;carry+=1
    return ((16383-16+carry)<<64)|word


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prior-cuts',type=Path,action='append',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_d14_cuts.py','tools/probe_fpatan_pc64_d14_holdout.py','tools/probe_fpatan_pc64_first_rotation_cuts.py','verification/fpatan_pc64_d14_vectoring_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(sources)
    rng=Random(SEED);targets=[]
    for f in a.prior_cuts:
        cap=json.loads(f.read_bytes());targets.extend((int(r['raw_q'],16),r['family']) for r in cap['results'])
    groups=Counter();rows=[];seen=set()
    def add(q,family,steps):
        key=family,steps
        if groups[key]>=48:return
        v=angle_word(q,steps)
        other=stepwise(q) if family=='reconstruction' else angle_word(q,steps,even_square=family=='square',raw_product=family=='product')
        if v==other:return
        pair=pair_for_q(q,steps,rng)
        if pair is None or pair in seen:return
        seen.add(pair);groups[key]+=1;aa,bb=pair;anchor=rng.choice((14-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,aa-J),normal(anchor-14,bb-J);rc=len(rows)%4
        rows.append(dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=14,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=steps,raw_q=f'{q:017X}',predicted=f'{v:020X}',alternate=f'{other:020X}'))
    # The previous cuts only distinguish the i15 final grid. Generate
    # additional exact square/product transitions for the other grids.
    for q,family in targets:
        for steps in ((15,),(14,),(14,15)):add(q,family,steps)
    for _ in range(40000):
        n=rng.randrange(1,1<<35);lo=first_square(n);hi=first_square(n+1)-1
        if lo>=1<<66:continue
        if lo&1 and floor_square(lo)==n:
            for steps in ((15,),(14,),(14,15)):add(lo,'square',steps)
        if hi>=lo:
            den=12*J+n;k0=(3*n*lo+den)//(3*den);k1=(3*n*hi+den)//(3*den)
            for k in range(k0,k1+1):
                q=((3*k-1)*den)//(3*n)+1
                if lo<=q<=hi and q&1:
                    for steps in ((15,),(14,),(14,15)):add(q,'product',steps)
        if len(groups)==6 and all(n>=48 for n in groups.values()):break
    assert len(groups)==6 and all(n>=32 for n in groups.values()),groups
    for _ in range(4000):
        add(rng.randrange(1<<66),'reconstruction',(14,15))
        if groups['reconstruction',(14,15)]>=48:break
    assert groups['reconstruction',(14,15)]>=32,groups
    frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71800,segment_gap=256);counts=Counter();results=[];fails=[]
    for row in rows:
        obs=observe(ref,row);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==row['predicted'];key=row['family']+'/'+','.join(map(str,row['rotations']))
        counts[key]+=1;counts[key+'-matches']+=good;counts[key+'-alternate']+=obs['result']==row['alternate'];results.append(dict(row,**obs))
        if not good:fails.append(dict(row,**obs))
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-d14-cuts-v1',passed=not fails,native_capture=False,sources_sha256=hashes,inputs_sha256={str(f):sha256(f.read_bytes()).hexdigest() for f in a.prior_cuts},linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,plan_sha256=sha256(frozen).hexdigest(),results=results,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
