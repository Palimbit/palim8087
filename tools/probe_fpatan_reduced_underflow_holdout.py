# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent ties, promotion, directed-zero and seeded controls of reduced FPATAN U."""
import argparse,json
from collections import Counter
from itertools import product
from fractions import Fraction
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import PrecisionMachine,word,fp
from fpatan_reduced_underflow_reference import J,evaluate

SEED=0x8087F343

def plan():
    rng=Random(SEED)
    for pc,precision in ((0,24),(2,53)):
        base=precision+16381
        for d in sorted(set((16382,16383,16384,16385,16390,base-8,base-3,base-2,base-1,base,base+1,base+2,base+3,16445,20000,32765))):
            pairs={}
            for a in (J,J+1,5*J//4,3*J//2,2*J-1):
                for b in (J,J+1,a-1,a,a+1,2*J-1):
                    if J<=b<2*J:pairs[a,b]='boundary'
            e=base-d
            if e>=-1:
                # Exact half-cell and neighbors on both parities. Choose A
                # divisible by the denominator of the half-cell when possible.
                scale=Fraction(2)**e
                lo=max(0,int(scale/2)-1);hi=int(scale*2)+1
                qs={lo,lo+1,max(lo,hi-1),hi,int(scale),int(scale)+1}
                if hi>lo:
                    for _ in range(6):qs.add(rng.randrange(lo,hi+1))
                for a in (J,5*J//4,3*J//2):
                    for q in qs:
                        center=Fraction(2*q+1,2)*a/scale;b=center.numerator//center.denominator
                        for delta in (-1,0,1):
                            if J<=b+delta<2*J:pairs[a,b+delta]='exact-tie' if delta==0 and center==b else 'tie-neighbor'
            # Keep the sample bounded but retain exact even/odd ties.
            pool=list(pairs.items());fixed=[p for p in pool if p[1]=='exact-tie'];others=[p for p in pool if p[1]!='exact-tie']
            rng.shuffle(others);pool=fixed[:24]+others[:24]
            for (a,b),family in pool:
                if d==16382 and b>=a:continue
                anchor=rng.choice((d-16382,16383,rng.randrange(d-16382,16384)));x,y=normal(anchor,a-J),normal(anchor-d,b-J)
                for rc,um in product(range(4),range(2)):
                    pred=evaluate(x,y,pc,rc,um);alt=evaluate(x,y,pc,rc,um,True);assert pred
                    v,flags,tag,c1=pred
                    yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',pc=pc,gap=d,rc=rc,um=um,control=f'{(0xff if um else 0xef)|pc<<8|rc<<10:04X}',family=family,predicted=f'{v:020X}',flags=flags,tag_expected=tag,c1=c1,even=f'{alt[0]:020X}')

def seeded_observe(ref,r):
    x,y=int(r['x'],16),int(r['y'],16);cw=(0x4f|r['um']<<4|r['pc']<<8|r['rc']<<10|r['pm']<<5|r['iem']<<7)
    image=word(cw)+word(0x3000|r['prior_c1']<<9)+word(0xfff)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref);m.put(0x100,image)
    m.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before,after=m.get(0x300,94),m.get(0x200,94)
    assert before[:6]==image[:6] and before[14:]==image[14:]
    sw=int.from_bytes(after[2:4],'little');actual=int.from_bytes(after[14:24],'little');tag=f'{int.from_bytes(after[4:6],"little"):04X}'
    expected_events=['fptan'] if not r['iem'] and r['flags']&~cw&63 else []
    good=actual==int(r['predicted'],16) and tag==r['tag_expected'] and sw&0x3a3f==0x3800|r['flags']|r['c1']<<9 and m.events==expected_events
    return dict(r,cw=f'{cw:04X}',result=f'{actual:020X}',sw=f'{sw:04X}',tag=tag,events=m.events,expected_events=expected_events,matched=good)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scout',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_reduced_underflow_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_underflow_reference.py','verification/fpatan_reduced_short_reference.py')
    hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x73800,segment_gap=256);counts=Counter();results=[];failures=[];seeded=[]
    raw=a.scout.read_bytes()
    for r in json.loads(raw)['results']:
        v=evaluate(int(r['x'],16),int(r['y'],16),r['pc'],r['rc'],r['um'])
        if v is None:continue
        w,flags,tag,c1=v;good=r['result']==f'{w:020X}' and r['tag']==tag and int(r['sw'],16)&0x3a3f==0x3800|flags|c1<<9
        counts['replayed']+=1;counts['replayed-match']+=good
        if not good:failures.append(dict(r,model=f'{w:020X}'))
    for i,r in enumerate(rows,1):
        obs=observe(ref,r);good=obs['result']==r['predicted'] and obs['tag']==r['tag_expected'] and int(obs['sw'],16)&0x3a3f==0x3800|r['flags']|r['c1']<<9
        key=f'pc{r["pc"]}/um{r["um"]}';counts[key]+=1;counts[key+'-match']+=good
        if r['even']!=r['predicted']:counts['ties-discriminating']+=1;counts['ties-half-up-match']+=good;counts['ties-even-match']+=obs['result']==r['even']
        results.append(dict(r,**obs))
        if not good:failures.append(dict(r,**obs))
        if i%1024==0:print(i,len(rows),flush=True)
    rng=Random(SEED+1)
    for pc in (0,2):
        for um in (0,1):
            for rc in range(4):
                pool=[r for r in results if r['pc']==pc and r['um']==um and r['rc']==rc]
                # Include zero/nonzero/pseudo-promotion and ordinary wrapped
                # outcomes when applicable, then vary both exception masks.
                groups={}
                for r in pool:groups.setdefault((r['tag_expected'],r['predicted']=='00008000000000000000'),[]).append(r)
                for group in groups.values():
                    r=rng.choice(group)
                    for pm,iem,seed in product(range(2),repeat=3):
                        obs=seeded_observe(ref,dict(r,pm=pm,iem=iem,prior_c1=seed))
                        counts['seeded']+=1;counts['seeded-match']+=obs['matched'];seeded.append(obs)
                        if not obs['matched']:failures.append(obs)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-reduced-fpatan-underflow-holdout-v1',passed=not failures,native_capture=False,rtl_enabled=False,source_sha256=hashes,scout_sha256=sha256(raw).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,seeded=seeded,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(failures),flush=True)
    if failures:raise SystemExit(1)
if __name__=='__main__':main()
