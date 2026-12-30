# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe FPATAN special formats without FLD/FST normalizing them."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_round_c1_boundaries import PrecisionMachine,word,fp
J=1<<63
# E8087 format names are byte descriptions, not claims of defined ISA behavior.
WORDS={'normal':(0x3fff<<64|J,0),'half':(0x3ffe<<64|J|0x1234,0),'zero':(0,1),'infinity':(0x7fff<<64|J,2),'qnan':(0x7fff<<64|J|1<<62|0x1234,2),'snan':(0x7fff<<64|J|0x2345,2),'denormal':(1<<62|0x3456,2),'tiny-denormal':(1,2),'pseudo-denormal':(J|0x4567,2),'unnormal':(0x3ffe<<64|1<<62|0x5678,2),'pseudo-infinity':(0x7fff<<64,2),'pseudo-nan':(0x7fff<<64|1<<62|0x6789,2),'empty':(0x3fff<<64|J|0x789a,3)}

def plan():
    pairs=[('normal',v) for v in WORDS if v not in ('normal','half')]+[(v,'half') for v in WORDS if v not in ('normal','half')]
    pairs += [('zero','zero'),('infinity','infinity'),('qnan','snan'),('snan','qnan'),('qnan','qnan'),('snan','snan'),('denormal','denormal'),('unnormal','unnormal'),('empty','empty'),('normal','zero'),('zero','normal')]
    pairs=list(dict.fromkeys(pairs))
    for (xf,yf),pc,sx,sy in product(pairs,(0,2,3),range(2),range(2)):
        x,ta=WORDS[xf];y,tb=WORDS[yf]; cw=0xff|pc<<8
        yield dict(x_format=xf,y_format=yf,pc=pc,rc=0,x_sign=sx,y_sign=sy,x=f'{x|sx<<79:020X}',y=f'{y|sy<<79:020X}',x_tag=ta,y_tag=tb,cw=f'{cw:04X}')

def observe(ref,r):
    x,y,cw=(int(r[k],16) for k in ('x','y','cw'));tags=0x0fff|r['x_tag']<<12|r['y_tag']<<14;image=word(cw)+word(0x3200)+word(tags)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m=PrecisionMachine(ref);m.put(0x100,image);m.run(b'\xcd\xf6'+fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x200))
    before,after=m.get(0x300,94),m.get(0x200,94);sw=int.from_bytes(after[2:4],'little');tag=f'{int.from_bytes(after[4:6],"little"):04X}'
    return dict(before_exact=before[:6]==image[:6] and before[14:]==image[14:],before_sw=f'{int.from_bytes(before[2:4],"little"):04X}',before_tag=f'{int.from_bytes(before[4:6],"little"):04X}',result=f'{int.from_bytes(after[14:24],"little"):020X}',st1=f'{int.from_bytes(after[24:34],"little"):020X}',sw=f'{sw:04X}',tag=tag,top=sw>>11&7,events=m.events)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_special_scout.py','tools/probe_round_c1_boundaries.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x74800,segment_gap=256);results=[];bad=[]
    for i,r in enumerate(rows):
        try:results.append(dict(r,**observe(ref,r)))
        except Exception as e:bad.append(dict(r,error_type=type(e).__name__,error=str(e)[:500]))
        if (i+1)%100==0:print(i+1,'/',len(rows),flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-special-scout-v1',capture_completed=True,rtl_enabled=False,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],observed=len(results),failed_observations=len(bad),results=results,failures=bad);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print('observed',len(results),'failed',len(bad),flush=True)
if __name__=='__main__':main()
