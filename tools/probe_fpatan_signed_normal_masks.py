# SPDX-License-Identifier: GPL-3.0-or-later
"""Seeded mask and interruption contrasts for the signed-normal FPATAN rule."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import PrecisionMachine,word,fp
from fpatan_reduced_short_reference import J
from fpatan_signed_normal_reference import partner,transform_positive


def plan():
    rng=Random(0x8087F358)
    for d in (63,64,16382,32765):
        a,b=J+rng.randrange(J),J+rng.randrange(J)
        if d>=16382:a,b=max(a,b),min(a,b)
        ex=max(0,d-16382);ey=ex-d;x,y=normal(ex,a-J),normal(ey,b-J)
        for pc,rc,sx,sy,ctl in product((0,2,3),range(4),range(2),range(2),((1,1,1,0),(1,0,0,1),(0,1,0,1),(0,0,1,0))):
            um,pm,iem,seed=ctl;pr,ps=partner(d,sx,sy,rc);cw=0x4f|um<<4|pm<<5|iem<<7|pc<<8|rc<<10
            yield dict(gap=d,pc=pc,rc=rc,x_sign=sx,y_sign=sy,um=um,pm=pm,iem=iem,prior_c1=seed,cw=f'{cw:04X}',x=f'{x|sx<<79:020X}',y=f'{y|sy<<79:020X}',partner_rc=pr,predicted_sign=ps)


def observe(ref,r):
    x,y,cw=(int(r[k],16) for k in ('x','y','cw'));image=word(cw)+word(0x3000|r['prior_c1']<<9)+word(0x0fff)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref);m.put(0x100,image);m.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before,after=m.get(0x300,94),m.get(0x200,94);assert before[:6]==image[:6] and before[14:]==image[14:]
    return dict(result=f'{int.from_bytes(after[14:24],"little"):020X}',sw=f'{int.from_bytes(after[2:4],"little"):04X}',tag=f'{int.from_bytes(after[4:6],"little"):04X}',events=m.events)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_signed_normal_masks.py','tools/probe_round_c1_boundaries.py','verification/fpatan_signed_normal_reference.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x74600,segment_gap=256)
    results=[dict(r,**observe(ref,r)) for r in rows];key=lambda r,rc:(r['gap'],r['pc'],rc,r['um'],r['pm'],r['iem'],r['prior_c1']);base={key(r,r['rc']):r for r in results if not (r['x_sign'] or r['y_sign'])};counts=Counter();bad=[]
    for r in results:
        b=base[key(r,r['partner_rc'])];q=transform_positive(b,r['gap'],r['x_sign'],r['y_sign'],r['rc']);q['events']=b['events'];good=all(r[k]==v for k,v in q.items());counts['seeded']+=1;counts['seeded-match']+=good
        if not good:bad.append(dict(r,predicted=q))
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-signed-normal-masks-v1',passed=not bad,rtl_enabled=False,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print([(r['gap'],r['pc'],r['cw'],r['x_sign'],r['y_sign'],r['result'],r['predicted']) for r in bad[:5]],flush=True)
if __name__=='__main__':main()
