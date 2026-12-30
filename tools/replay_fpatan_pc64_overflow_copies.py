# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve the two ambiguous first-field observations by tracking final copies."""
import argparse,json
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_f2xm1_reference import ExponentialMachine,fp,word,real80,display80
from unicorn import UC_HOOK_MEM_WRITE


def trace(ref,row):
    _,new,old=row['first_overflow'];m=ExponentialMachine(ref);seen=[]
    def hook(uc,access,address,size,value,user):
        if m.phase!='f2xm1' or not 0x75220<=address<0x752a0:return
        low=address-8;buf=bytearray(uc.mem_read(low,17));off=address-low;buf[off:off+size]=value.to_bytes(size,'little')
        for pos in range(len(buf)-7):
            field=low+pos;v=int.from_bytes(buf[pos:pos+8],'little')
            if field in (0x75241,0x75242) and v in (new,old):
                key=field,v
                if not seen or seen[-1][1:]!=key:seen.append((m.instructions,*key))
    m.uc.hook_add(UC_HOOK_MEM_WRITE,hook);m.put(0x100,real80(row['x']));m.put(0x120,real80(row['y']));m.put(0x140,word(int(row['control'],16)))
    body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110);m.run(body);env=m.get(0x160,14)
    assert (display80(m.get(0x110,10)),f'{int.from_bytes(env[2:4],"little"):04X}',f'{int.from_bytes(env[4:6],"little"):04X}')==(row['result'],row['sw'],row['tag'])
    # The first field may hold both candidates during a transfer or another
    # operation. The second, divisor-copy field must contain only the new
    # word and occur after the ambiguous observations. No guest cycles claim.
    first=[(n,v) for n,p,v in seen if p==0x75241];copy=[(n,v) for n,p,v in seen if p==0x75242]
    good={v for n,v in first}=={new,old} and {v for n,v in copy}=={new} and max(n for n,v in first)<min(n for n,v in copy)
    return dict(row,copy_matches=good,timeline=[dict(guest_instructions=n,field=f'{p:05X}',word=f'{v:016X}') for n,p,v in seen])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--capture',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    data=json.loads(a.capture.read_bytes());rows=data['failures'];assert len(rows)==2 and {r['gap'] for r in rows}=={4,6}
    sources=(*SOURCE_FILES,'tools/replay_fpatan_pc64_overflow_copies.py');hashes=source_hashes(sources);ref=load_reference(start=0x71400,segment_gap=256);results=[trace(ref,r) for r in rows];assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-overflow-X-copy-replay-v1',passed=all(r['copy_matches'] for r in results),native_capture=False,source_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],input_sha256=sha256(a.capture.read_bytes()).hexdigest(),cases=len(rows),results=results)
    out.mkdir(parents=True);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(report['passed'],len(results),flush=True)
if __name__=='__main__':main()
