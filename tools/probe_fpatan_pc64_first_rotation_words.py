# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe numerical scratch words of the already-qualified E8087 1.3 runner.

This is a development instrument for one linked layout, not a disassembler
or an oracle of original microarchitecture. Do not export code or memory
images: retain only the three numeric words at the first constant transfer.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, fp, word, real80, display80
from unicorn import UC_HOOK_MEM_WRITE

J = 1<<63
C = 0xfffffffeaaaaaaad
# Scratch addresses identified by numeric-word matches in the guarded layout
# start=0x71400, gap=256. They are not instruction addresses.
RES, ANGLE = 0x75229, 0x75241


def trace(reference,row):
    machine = ExponentialMachine(reference)
    seen = []
    def hook(uc,access,address,size,value,user):
        if machine.phase!='f2xm1' or not ANGLE-1 <= address < ANGLE+8 or seen:
            return
        data = bytearray(uc.mem_read(ANGLE-1,9))
        for i,byte in enumerate(value.to_bytes(size,'little')):
            offset = address+i-(ANGLE-1)
            if 0<=offset<9:
                data[offset] = byte
        if int.from_bytes(data[1:],'little')==C and data[0]==0xe0:
            residual = bytes(uc.mem_read(RES-1,9))
            seen.append(dict(angle_word=f'{C:016X}',angle_tail=data[0],
                             aligned_residue=f'{int.from_bytes(residual[1:],"little"):016X}',
                             aligned_tail=residual[0]))
    machine.uc.hook_add(UC_HOOK_MEM_WRITE,hook)
    machine.put(0x100,real80(row['x']))
    machine.put(0x120,real80(row['y']))
    machine.put(0x140,word(int(row['control'],16)))
    body=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)
          +b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)
          +b'\xcd\xf4'+fp(0xdb,0x3e,0x110))
    machine.run(body)
    result=display80(machine.get(0x110,10))
    env=machine.get(0x160,14)
    assert result==row['result'] and f'{int.from_bytes(env[2:4],"little"):04X}'==row['sw']
    assert f'{int.from_bytes(env[4:6],"little"):04X}'==row['tag'] and not machine.events
    return dict(row,words=seen[0] if seen else None)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output below build required')
    raw=args.capture.read_bytes();data=json.loads(raw)
    assert not data['native_capture'] and source_hashes(data['sources_sha256'])==data['sources_sha256']
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_first_rotation_words.py')
    hashes=source_hashes(sources)
    groups={}
    for row in data['results']:
        a,b=(int(row[k],16)&(2*J-1) for k in ('x','y'))
        groups.setdefault((row['family'],(b-a).bit_length()),[]).append(row)
    rng=Random(0x8087F316)
    # All random samples plus five independent samples from each residual
    # scale/family. Reuse the frozen capture, not the software predictions.
    choices=[r for k,rows in sorted(groups.items()) for r in
             (rows if k[0]=='random' else rng.sample(rows,min(len(rows),5)))]
    frozen=canonical_json(choices);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x71400,segment_gap=256)
    assert ref[1]['derived_image_sha256']==data['linked_image_sha256']
    results=[]
    for i,r in enumerate(choices,1):
        results.append(trace(ref,r))
        if i%256==0:print(f'{i}/{len(choices)}',flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    counts=Counter('matched' if r['words'] else 'not-observed' for r in results)
    report=dict(schema='palim8087-fpatan-pc64-first-rotation-words-v1',native_capture=False,
                sources_sha256=hashes,capture_sha256=sha256(raw).hexdigest(),plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(len(results),counts,flush=True)


if __name__=='__main__':main()
