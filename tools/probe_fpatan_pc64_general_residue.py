# SPDX-License-Identifier: GPL-3.0-or-later
"""Test the compact mixed-square Padé hypothesis below the measured cuts."""
import argparse,json
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
from random import Random
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_pc64_sub33_thresholds import pair
from fpatan_pc64_general_residue_reference import components,evaluate,J,MASK
from fpatan_pc64_sub33_threshold_reference import CUT32,CUT31_SHIFT
from fpatan_pc64_gap31_reference import CUTS

SEED=0x8087f33b

def plan(seed):
    rng=Random(seed)
    # Broad lower gaps and each raw-normalization order, plus near each
    # small-angle normalization breakpoint. No table fitting from these.
    for d in (30,29,28,27,26,24,20,17,16):
        pairs={}
        for _ in range(96):
            a,b=rng.randrange(J,2*J),rng.randrange(J,2*J)
            pairs[a,b]='random'
        for a in (J,J+1,5*J//4,3*J//2,2*J-3,2*J-2,2*J-1):
            for k in (0,1,2,3,8,32,128,512,2048,8192):
                for b in (a-k,a+k,J+k,2*J-1-k):
                    if J<=b<2*J:pairs[a,b]='normalization'
        for i,((a,b),family) in enumerate(sorted(pairs.items())):
            anchor=rng.choice((d-16382,16383,0,rng.randrange(-15000,15001)))
            x,y=normal(anchor,a-J),normal(anchor-d,b-J)
            for rc in (range(4) if family=='normalization' and i%13==0 else (i%4,)):
                yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=d,pc=3,rc=rc,
                           control=f'{0x3ff|rc<<10:04X}',family=family)

def cuts_agree():
    def delta(q,t,e,shift):
        coarse=q&~((1<<(30+shift))-1)
        q8=q*8+t;n=(q8*coarse*(1<<(65-2*e)))//(8*J*J)
        den=12*J+n;te=t&~1 if shift else t;off=2*int(bool(t&2)) if shift else t&1
        num=3*n*q8+(off-3*te-12)*den
        loss=-((-num)//(24*den))
        return max(0,loss) if shift else loss
    tests=[]
    for t,cuts in enumerate(CUTS):
        for index,cut in enumerate(cuts):tests.append((31,0,t,int(t<2)+index+1,cut))
    for t,cut in enumerate(CUT32):tests.append((32,0,t,0 if t>=6 else 1,cut))
    for t,cut in enumerate(CUT31_SHIFT):
        if cut<2*J:tests.append((32,1,t,1,cut))
    return [dict(e=e,shift=sh,tail=t,loss=k,cut=f'{c:016X}',matches=(delta(c-1,t,e,sh)<k<=delta(c,t,e,sh))) for e,sh,t,k,c in tests]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('gap31','gap32','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_general_residue.py','verification/fpatan_pc64_general_residue_reference.py','verification/fpatan_pc64_gap31_reference.py','verification/fpatan_pc64_sub33_threshold_reference.py')
    hashes=source_hashes(sources);out.mkdir(parents=True);cuts=cuts_agree();assert len(cuts)==50 and all(r['matches'] for r in cuts)
    fresh=list(plan(SEED));frozen=canonical_json(fresh);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x70400,segment_gap=256)
    counts=defaultdict(Counter);rows=[];fails=[]
    for source,items in [('archive31',json.loads(a.gap31.read_bytes())['results']),('archive32',json.loads(a.gap32.read_bytes())['results']),('fresh',fresh)]:
        for i,r in enumerate(items):
            x,y=(int(r[k],16) for k in ('x','y'));v=evaluate(x,y)
            if v is None:continue
            seen=r if source!='fresh' else dict(r,**observe(ref,r));aa,bb=x&MASK,y&MASK
            valid=seen['tag']=='3FFF' and int(seen['sw'],16)&0x3a3f==0x3820
            group=(source,r['gap'],int(bb<aa),r.get('family','archive'))
            c=counts[group];c['cases']+=1
            good=valid and int(seen['result'],16)==v[0];c['matches']+=good;c['valid']+=valid
            row=dict(seen,source=source,predicted=f'{v[0]:020X}');rows.append(row)
            if not good:fails.append(row)
            if source=='fresh' and (i+1)%512==0:print(i+1,flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-fpatan-pc64-general-residue-v1',native_capture=False,rtl_changed=False,seed=SEED,
                sources_sha256=hashes,cut_checks=cuts,plan_sha256=sha256(frozen).hexdigest(),
                prior_gap31_sha256=sha256(a.gap31.read_bytes()).hexdigest(),prior_gap32_sha256=sha256(a.gap32.read_bytes()).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],counts={'/'.join(map(str,k)):dict(v) for k,v in sorted(counts.items())},
                results=rows,failures=fails)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print('cases',len(rows),'matches',len(rows)-len(fails),'failures',len(fails),flush=True)
if __name__=='__main__':main()
