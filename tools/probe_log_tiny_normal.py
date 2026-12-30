# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze the tiny-coefficient prediction before observing E8087 normal products."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from check_log_precision_exception import observe
from log_tiny_normal_reference import J,evaluate


def plan():
    rng=Random(0x8087F360)
    for e in (-79,-80,-95,-127,-128,-129,-256,-1024,-8192,-16000,-16381,-16382):
        for i,m in enumerate((0,1,J-1,rng.randrange(J))):
            for sx,sy,pc,rc in product(range(2),range(2),(0,2,3),range(4)):
                x=normal(e,m,sx);yb=(2-e,3-e,32766,rng.randrange(3-e,32767))[i];y=normal(yb-16383,rng.randrange(J),sy);cw=0xff|pc<<8|rc<<10
                v=evaluate(x,y,cw);assert v is not None;w,flags,tag,c1=v;yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',exponent=e,pc=pc,rc=rc,control=f'{cw:04X}',predicted=f'{w:020X}',flags=flags,tag_expected=tag,c1=c1)
    # Independently distinguish PM/IEM in the extreme normal-product band.
    for e,pc,rc,sx,sy,(pm,iem) in product((-79,-1024,-16382),(0,2,3),range(4),range(2),range(2),((0,0),(0,1))):
        x=normal(e,rng.randrange(J),sx);yb=rng.randrange(3-e,32767);y=normal(yb-16383,rng.randrange(J),sy);cw=0x5f|pc<<8|rc<<10|pm<<5|iem<<7;w,flags,tag,c1=evaluate(x,y,cw)
        yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',exponent=e,pc=pc,rc=rc,control=f'{cw:04X}',predicted=f'{w:020X}',flags=flags,tag_expected=tag,c1=c1)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_log_tiny_normal.py','verification/log_tiny_normal_reference.py','tools/check_log_precision_exception.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x75200,segment_gap=256);results=[];bad=[];counts=Counter()
    for i,r in enumerate(rows):
        x,y,cw=(int(r[k],16) for k in ('x','y','control'));o=observe(ref,r['operation'],x,y,cw);good=o['result']==r['predicted'] and o['tag']==r['tag_expected'] and int(o['sw'],16)&0x3a3f==0x3800|r['flags']|r['c1']<<9 and o['events']==([] if cw&0xa0 else ['logarithm']);counts['total']+=1;counts['matched']+=good;counts[f'pc{r["pc"]}']+=1;counts[f'pc{r["pc"]}-match']+=good;results.append(dict(r,**o,matched=good))
        if not good:bad.append(results[-1])
        if (i+1)%384==0:print(i+1,'/',len(rows),'bad',len(bad),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-tiny-normal-v1',passed=not bad,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print([(r['exponent'],r['pc'],r['x'],r['y'],r['predicted'],r['result'],r['c1'],r['sw']) for r in bad[:8]],flush=True)
if __name__=='__main__':main()
