# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh samples of all eight quotient tails in the PC64 gap-33 residual path."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from itertools import product
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import observe as observe_seeded
from fpatan_reduced_short_reference import J,MASK
from tangent_seed_reference import encode
from fractions import Fraction as F

CUT=0xb504f334
SEED=0x8087f36c

def evaluate(a,b):
    assert a<=b<2*J
    if (b<<31)<CUT*a:return encode(F(b,a<<33),3,0)
    q=(b<<66)//a; return ((16383-33)<<64)|((q>>3)+int((q&7)>=6))

def plan(seed):
    rng=Random(seed); pairs={}
    # Every octant in seven regions, with a wider random fraction in each.
    for lo,hi in ((100,120),(120,141),(142,150),(150,160),(160,170),(170,180),(180,190),(190,199)):
        bins=defaultdict(list); attempts=0
        while any(len(bins[i])<12 for i in range(8)) and attempts<100000:
            attempts+=1;a=rng.randrange(J,min(2*J,200*J//hi));minb=max(a,(lo*a+99)//100);maxb=min(2*J-1,(hi*a-1)//100)
            if minb>maxb:continue
            b=rng.randrange(minb,maxb+1);q=(b<<66)//a;t=q&7
            if len(bins[t])<12:bins[t].append((a,b));pairs[a,b]=f'ratio-{lo}-{hi}-tail{t}'
        assert all(len(bins[i])==12 for i in range(8))
    for i in range(28):
        a=(J,J+1,5*J//4)[i] if i<3 else rng.randrange(J,5*J//4); center=(CUT*a+(1<<31)-1)>>31
        for b in range(center-12,center+13):pairs[a,b]='cut-neighbor'
    for ix,((a,b),family) in enumerate(sorted(pairs.items())):
        e=rng.choice((33-16382,16383,0,rng.randrange(-10000,10001)));x,y=normal(e,a-J),normal(e-33,b-J)
        for rc in (range(4) if ix%31==0 else (ix%4,)):
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{0x3ff|rc<<10:04X}',pc=3,rc=rc,gap=33,family=family,predicted=f'{evaluate(a,b):020X}')

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scout',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_gap33_holdout.py','tools/probe_round_c1_boundaries.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources);out.mkdir(parents=True);fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x6f200,segment_gap=224);counts=Counter(); results=[]; failures=[];groups=defaultdict(list)
    scout=json.loads(a.scout.read_bytes())['results'];
    for group,rows in [('scout',scout),('fresh',fresh)]:
        for i,r in enumerate(rows):
            x,y=(int(r[k],16) for k in ('x','y'));expected=evaluate(x&MASK,y&MASK);seen=r if group=='scout' else dict(r,**observe(ref,r));ok=int(seen['result'],16)==expected and seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820;counts[group]+=1;counts[group+'-matches']+=ok;result=dict(seen,predicted=f'{expected:020X}',source=group);results.append(result)
            if not ok:failures.append(result)
            if group=='fresh':
                aa,bb=x&MASK,y&MASK;groups[((bb<<31)>=CUT*aa,((bb<<66)//aa)&7,int(r['control'],16)>>10&3)].append(r)
                if (i+1)%512==0:print(i+1,flush=True)
    seeded=[];rng=Random(SEED+1)
    if not failures:
        for g in sorted(groups):
            r=rng.choice(groups[g]);x,y=(int(r[k],16) for k in ('x','y'));rc=int(r['control'],16)>>10&3
            for pm,iem,seed in product(range(2),repeat=3):
                row=dict(kind='fpatan',group='P-unmasked' if not pm else 'P-masked',a=x,b=y,pc=3,rc=rc,prior_c1=seed,pm=pm,iem=iem,opcode=0xd9f3,memory_width=0,expected=evaluate(x&MASK,y&MASK),flags=32,expected_c1=0);seen=observe_seeded(ref,row);ok=seen['fields_match'] and seen['c1_match'] and seen['events']==seen['expected_events'] and seen['sw']&0x3800==0x3800;counts['seeded']+=1;counts['seeded-matches']+=ok;seeded.append(seen)
                if not ok:failures.append(seen)
    assert source_hashes(sources)==hashes;report=dict(schema='palim8087-fpatan-pc64-gap33-holdout-v1',passed=not failures,native_capture=False,sources_sha256=hashes,scout_sha256=sha256(a.scout.read_bytes()).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,seeded=seeded,failures=failures);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(failures),failures[:3],flush=True)
if __name__=='__main__':main()
