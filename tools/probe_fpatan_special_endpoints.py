# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent signed-X zero-Y and equal raw endpoint captures."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fpatan_special_scout import observe,J
from fpatan_special_endpoint_reference import zero_y,equal_raw


def plan():
    rng=Random(0x8087F35C)
    for e,pc,rc,sy,(pm,iem) in product((1,15,16,63,64,65,16381,16382,32766),(0,2,3),range(4),range(2),((1,1),(0,0))):
        x=(1<<79)|(e<<64)|J|rng.randrange(J);y=sy<<79;cw=0x5f|pm<<5|iem<<7|pc<<8|rc<<10;v,flags,tag,c1=zero_y(x,y)
        yield dict(family='signed-zero',pc=pc,rc=rc,pm=pm,iem=iem,x=f'{x:020X}',y=f'{y:020X}',x_tag=0,y_tag=1,cw=f'{cw:04X}',predicted=f'{v:020X}',flags=flags,tag_expected=tag,c1=c1)
    for (e,tag,sig),pc,rc,sx,sy,(pm,iem) in product(((0,2,1),(0,2,J-1),(0,2,J|0x123),(1,0,1),(0x3ffe,0,J-1),(0x3ffe,2,J-1),(0x7fff,2,1),(0x7fff,2,J),(0x7fff,2,J|0x12345678),(0x7fff,2,2*J-1)),(0,2,3),range(4),range(2),range(2),((1,1),(0,0))):
        x=(sx<<79)|(e<<64)|sig;y=(sy<<79)|(e<<64)|sig;cw=0x5f|pm<<5|iem<<7|pc<<8|rc<<10;v,flags,t,c1=equal_raw(x,y,tag,tag)
        yield dict(family='equal-raw',pc=pc,rc=rc,pm=pm,iem=iem,x=f'{x:020X}',y=f'{y:020X}',x_tag=tag,y_tag=tag,cw=f'{cw:04X}',predicted=f'{v:020X}',flags=flags,tag_expected=t,c1=c1)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_special_scout.py','tools/probe_fpatan_special_endpoints.py','verification/fpatan_special_endpoint_reference.py','tools/probe_round_c1_boundaries.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x74e00,segment_gap=256);results=[];bad=[];counts=Counter()
    for r in rows:
        o=observe(ref,r);good=o['before_exact'] and o['result']==r['predicted'] and o['tag']==r['tag_expected'] and int(o['sw'],16)&0x3a3f==0x3820 and o['events']==([] if r['pm'] or r['iem'] else ['fptan']);t=r['family'];counts[t]+=1;counts[t+'-match']+=good;results.append(dict(r,**o,matched=good))
        if not good:bad.append(results[-1])
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-special-endpoints-v1',passed=not bad,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad,native_capture=False);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print([(v['family'],v['x'],v['y'],v['pc'],v['cw'],v['result'],v['sw'],v['tag']) for v in bad[:5]],flush=True)
if __name__=='__main__':main()
