# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze zero-Y precision mask, IEM and seeded C1 tests for E8087 1.3."""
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
from fpatan_zero_v2_reference import J,evaluate


def plan():
    rng=Random(0x8087F355)
    # Cover each exponent/sign branch, three PCs, both PM/IEM and prior C1,
    # distribute four RC modes over distinct independently seeded operands.
    for e,pc,sign,pm,iem,seed in product((1,15,16,63,64,16381,16382,32766),(0,2,3),range(2),range(2),range(2),range(2)):
        rc=rng.randrange(4);x=normal(e-16383,rng.randrange(J));y=sign<<79
        cw=0xff|(pc<<8)|(rc<<10);cw=(cw&~0xa0)|pm<<5|iem<<7
        v,flags,tag,c1=evaluate(x,y)
        yield dict(x=f'{x:020X}',y=f'{y:020X}',x_bias=e,pc=pc,rc=rc,pm=pm,iem=iem,prior_c1=seed,cw=f'{cw:04X}',predicted=f'{v:020X}',flags=flags,tag_expected=tag,c1=c1)


def observe(ref,r):
    x,y,cw=(int(r[k],16) for k in ('x','y','cw'))
    image=word(cw)+word(0x3000|r['prior_c1']<<9)+word(0x4fff)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref);m.put(0x100,image)
    m.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before,after=m.get(0x300,94),m.get(0x200,94)
    assert before[:6]==image[:6] and before[14:]==image[14:]
    sw=int.from_bytes(after[2:4],'little');actual=int.from_bytes(after[14:24],'little');tag=f'{int.from_bytes(after[4:6],"little"):04X}'
    expected_events=['fptan'] if not r['iem'] and not r['pm'] else []
    good=actual==int(r['predicted'],16) and tag==r['tag_expected'] and sw&0x3a3f==0x3820 and m.events==expected_events
    return dict(r,result=f'{actual:020X}',sw=f'{sw:04X}',tag=tag,events=m.events,expected_events=expected_events,matched=good)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_zero_masks.py','tools/probe_round_c1_boundaries.py','verification/fpatan_zero_v2_reference.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources)
    rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x74000,segment_gap=256);results=[];counts=Counter()
    for r in rows:
        obs=observe(ref,r);results.append(obs);counts['seeded']+=1;counts['matched']+=obs['matched']
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-zero-mask-v1',passed=counts['seeded']==counts['matched'],original_chip_tested=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,flush=True)
    if not report['passed']:print([r for r in results if not r['matched']][:3]);raise SystemExit(1)
if __name__=='__main__':main()
