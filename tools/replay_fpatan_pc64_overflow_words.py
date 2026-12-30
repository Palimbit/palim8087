# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the numeric X transfer witnesses with a wider write-observer window.

The first probe watched only the exact field address; it missed a completed
word following adjacent writes. Keep the failed observer receipts and only
record candidate numerical words at the two known scratch field alignments.
"""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,fp,word,real80,display80
from unicorn import UC_HOOK_MEM_WRITE

FIELDS={0x75241,0x75242}


def trace(ref,row):
    _,new,old=row['first_overflow'];assert new!=old
    m=ExponentialMachine(ref);seen=set()
    def hook(uc,access,address,size,value,user):
        if m.phase!='f2xm1' or not 0x75220<=address<0x752a0:return
        # Read the small local overlapping window; never retain raw memory.
        low=address-8;buf=bytearray(uc.mem_read(low,17));off=address-low;buf[off:off+size]=value.to_bytes(size,'little')
        for pos in range(len(buf)-7):
            field=low+pos
            if field not in FIELDS:continue
            v=int.from_bytes(buf[pos:pos+8],'little')
            if v in (new,old):seen.add((field,v))
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(row['x']));m.put(0x120,real80(row['y']));m.put(0x140,word(int(row['control'],16)))
    body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110);m.run(body);env=m.get(0x160,14)
    result=display80(m.get(0x110,10));sw=f'{int.from_bytes(env[2:4],"little"):04X}';tag=f'{int.from_bytes(env[4:6],"little"):04X}'
    assert (result,sw,tag)==(row['result'],row['sw'],row['tag'])
    return dict(row,wide_matches={v for _,v in seen}=={new},observed_words=[dict(field=f'{p:05X}',word=f'{v:016X}') for p,v in sorted(seen)])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,action='append',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/replay_fpatan_pc64_overflow_words.py');hashes=source_hashes(sources)
    rows=[];inputs=[]
    for f in a.capture:
        c=json.loads(f.read_bytes());selected=[r for r in c['results'] if r['family']=='overrun-trace'];assert selected
        inputs.append(dict(path=str(f),sha256=sha256(f.read_bytes()).hexdigest(),cases=len(selected)));rows+=selected
    ref=load_reference(start=0x71400,segment_gap=256);results=[];counts=Counter();fails=[]
    for row in rows:
        seen=trace(ref,row);key=str(row['gap']);counts[key]+=1;counts[key+'-matches']+=seen['wide_matches'];results.append(seen)
        if not seen['wide_matches']:fails.append(seen)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-overflow-X-word-replay-v1',passed=not fails,native_capture=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],inputs=inputs,cases=len(rows),counts=counts,results=results,failures=fails)
    out.mkdir(parents=True);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(dict(counts),len(fails),fails[:2],flush=True)
if __name__=='__main__':main()
