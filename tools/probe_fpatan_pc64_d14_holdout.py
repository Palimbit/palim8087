# SPDX-License-Identifier: GPL-3.0-or-later
"""Directed independent holdout of d14 PC64 vectoring, prior to RTL selection."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_pc64_d14_vectoring_reference import J,MASK,vector,evaluate,C14,ANGLE
from fpatan_pc64_first_rotation_reference import residue

SEED=0x8087F3141


def angle_word(q,steps,even_square=False,even_product=False,raw_product=False):
    total=residue(q,even_square,even_product,raw_product)[2]+sum((C14<<1) if i==14 else ANGLE for i in steps)
    carry=total.bit_length()-67;v=(total+(4<<carry))>>(3+carry)
    if v==2*J:v=J;carry+=1
    return ((16383-16+carry)<<64)|v


def pair_for_q(q,steps,rng):
    # Invert the exact vectoring transform, then test the small neighborhood
    # with the rounded coordinate reference. Vary A to reach skipped cells.
    for _ in range(160):
        a=rng.randrange(J,2*J)
        if steps==(15,):
            num=a*((1<<95)+(q<<29));den=(1<<96)-q
        elif steps==(14,):
            num=a*((1<<95)+(q<<28));den=(1<<95)-q
        else:
            num=a*(3*(1<<95)+q*((1<<29)-1));den=(1<<96)-(1<<67)-3*q
        b0=num//den
        for b in range(max(J,b0-4),min(2*J,b0+5)):
            if vector(a,b)==(q,steps):return a,b
    return None


def plan():
    rng=Random(SEED);pairs={}
    for _ in range(512):
        a=rng.randrange(J+1,2*J);b=rng.randrange(J,a);pairs[a,b]='independent-i15'
        a=rng.randrange(J,2*J);b=rng.randrange(a,2*J);pairs[a,b]='independent-i14'
        a=rng.randrange(J,4*J//3);b=rng.randrange(3*a//2,2*J);pairs[a,b]='independent-both'
    for _ in range(128):
        for shift in (28,29):
            b=(rng.randrange(J,2*J)>>shift<<shift)+(1<<(shift-1))
            if shift==28:a=rng.randrange(J,b+1)&~1
            else:
                if b==2*J-1:continue
                a=rng.randrange(b+1,2*J)&~1
                if a<=b:continue
            for da,db in product(range(2),(-1,0,1)):
                if J<=a+da<2*J and J<=b+db<2*J and (b+db>=a+da)==(shift==28):pairs[a+da,b+db]='first-X-tie'
    for _ in range(128):
        a=rng.randrange(J,4*J//3)
        y0=rng.randrange((a+1)//2,2*J-a)
        y=(y0>>29<<29)+(1<<28)
        for d in (-1,0,1):
            b=a+y+d
            if J<=b<2*J and vector(a,b)[1]==(14,15):pairs[a,b]='second-X-tie'
    # Directed quotient tails archive: a raw Q seen at the d15 square
    # or product cut, mapped independently to each d14 path where reachable.
    for i in range(128):
        q=rng.randrange(1<<65,1<<66)
        for z in range(-4,5):
            for steps in ((15,),(14,),(14,15)):
                if (p:=pair_for_q(q+z,steps,rng)) is not None:pairs[p]='raw-Q-tail'
    for i,((a,b),family) in enumerate(sorted(pairs.items())):
        anchor=rng.choice((14-16382,16383,0,rng.randrange(-15000,15001)));x,y=normal(anchor,a-J),normal(anchor-14,b-J);rc=i%4
        q,steps=vector(a,b);v=evaluate(x,y);assert v and v[0]==angle_word(q,steps)
        yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=14,pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family,rotations=steps,raw_q=f'{q:017X}',predicted=f'{v[0]:020X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_pc64_d14_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_pc64_d14_vectoring_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(paths)
    rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71800,segment_gap=256);counts=Counter();results=[];fails=[]
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);seen=dict(r,**obs);good=obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820 and obs['result']==r['predicted'];key=','.join(map(str,r['rotations']))
        counts[key]+=1;counts[key+'-matches']+=good;counts[r['family']]+=1
        if not good:fails.append(seen)
        results.append(seen)
        if i%512==0:print(i,len(rows),flush=True)
    seeded=[];rng=Random(SEED+1)
    for steps,rc in product(((15,),(14,),(14,15)),range(4)):
        candidates=[r for r in results if tuple(r['rotations'])==steps and r['rc']==rc and r['result']==r['predicted']]
        for row in rng.sample(candidates,2):
            x,y=(int(row[k],16) for k in ('x','y'))
            for pm,iem,seed in product(range(2),repeat=3):
                req=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=int(row['result'],16),flags=32,expected_c1=0)
                obs=observe_seeded(ref,req);good=obs['fields_match'] and obs['c1_match'] and obs['events']==obs['expected_events'] and obs['sw']&0x3800==0x3800
                counts['seeded']+=1;counts['seeded-matches']+=good;seeded.append(dict(obs,rotations=steps))
                if not good:fails.append(obs)
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc64-d14-holdout-v1',passed=not fails,native_capture=False,sources_sha256=hashes,seed=SEED,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,seeded=seeded,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:3],flush=True)
if __name__=='__main__':main()
