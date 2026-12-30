# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe fifteen numeric CORDIC constants in the guarded E8087 runner.

No ROM, code, or memory dump is exported. This instrument watches only a
known nine-byte numeric scratch field during exact dyadic FPATAN requests.
The independent interval-derived table bounds candidate words.
"""
import argparse,json
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,fp,word,real80,display80
from fpatan_pc64_fixed_vector_reference import C,J
from unicorn import UC_HOOK_MEM_WRITE

ANGLE_FIELD=0x75241 # numeric scratch in start=0x71400, gap=256 layout


def trace(ref,i,x,y,cw):
    m=ExponentialMachine(ref);seen=set();expect=C[i]>>3
    def hook(uc,access,address,size,value,user):
        start=ANGLE_FIELD-1
        if m.phase!='f2xm1' or not start<=address<start+9:return
        data=bytearray(uc.mem_read(start,9))
        for j,v in enumerate(value.to_bytes(size,'little')):
            o=address+j-start
            if 0<=o<9:data[o]=v
        sig=int.from_bytes(data[1:],'little')
        if abs(sig-expect)<=1:seen.add((sig<<3)|(data[0]>>5))
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(f'{x:020X}'));m.put(0x120,real80(f'{y:020X}'));m.put(0x140,word(cw))
    body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110);m.run(body)
    raw=m.get(0x160,14);sw=int.from_bytes(raw[2:4],'little');tag=int.from_bytes(raw[4:6],'little');result=int(display80(m.get(0x110,10)),16)
    assert sw&0x3a3f==0x3820 and tag==0x3fff and not m.events
    assert len(seen)==1,(i,x,y,cw,seen);v=seen.pop();assert abs(v-C[i])<=1,(i,v,C[i])
    assert result==((16383-i-1)<<64)|((v+4)>>3),(i,x,y,cw,result,v)
    return dict(index=i,x=f'{x:020X}',y=f'{y:020X}',control=f'{cw:04X}',word=f'{v:017X}',interval_or_tail=f'{C[i]:017X}',result=f'{result:020X}',sw=f'{sw:04X}',tag=f'{tag:04X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    paths=(*SOURCE_FILES,'tools/probe_fpatan_pc64_vector_constants.py','verification/fpatan_pc64_fixed_vector_reference.py','verification/fpatan_pc64_first_rotation_reference.py');hashes=source_hashes(paths)
    plan=[]
    for i,sig,rc in product(range(1,16),(J,J+1,3*J//2,2*J-1),range(4)):
        anchor=(i-16382,0,16383,1024)[rc];x,y=normal(anchor,sig-J),normal(anchor-i,sig-J);plan.append((i,x,y,0x3ff|rc<<10))
    frozen=canonical_json(plan);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256);rows=[];table={}
    for i,x,y,cw in plan:
        seen=trace(ref,i,x,y,cw);rows.append(seen)
        if i in table:assert table[i]==seen['word']
        else:table[i]=seen['word']
    assert source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc64-vector-constants-v1',passed=True,native_capture=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],plan_sha256=sha256(frozen).hexdigest(),counts=len(rows),observed_table={str(k):v for k,v in table.items()},interval_differences={str(k):int(v,16)-C[k] for k,v in table.items()},results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['interval_differences'],len(rows),flush=True)
if __name__=='__main__':main()
