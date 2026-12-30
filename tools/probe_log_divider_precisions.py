# SPDX-License-Identifier: GPL-3.0-or-later
"""Identify the PC-dependent log division widths from software numeric transfers."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from load_reference import decode_extended
from log_precision_reference import fields
from probe_binary_transcendentals import SOURCE_FILES, normal
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, display80, fp, real80, word
from probe_log_precision import WITNESSES
from unicorn import UC_HOOK_MEM_WRITE


def observe_projection(reference, x, pc, candidates):
    machine = ExponentialMachine(reference)
    segment, size = reference[2]
    base = segment * 16
    written = {}
    projected = {}
    targets = set().union(*[set(chain) for chain in candidates.values()])

    def write(_, access, address, width, value, user):
        if machine.phase != 'f2xm1' or not base <= address < base + size:
            return
        start = address - base
        for index in range(width):
            written[start + index] = (value >> (8 * index)) & 255
        for slot in range(max(0,start-9), min(size-9,start+width)):
            if slot & 1:
                continue
            values = [written.get(slot+index) for index in range(10)]
            if None in values:
                continue
            raw = int.from_bytes(bytes(values), 'little')
            if raw in targets:
                if not projected.get(raw) or projected[raw][-1] != machine.instructions:
                    projected.setdefault(raw, []).append(machine.instructions)

    machine.uc.hook_add(UC_HOOK_MEM_WRITE, write)
    machine.put(0x100, real80(f'{x:020X}'))
    machine.put(0x120, real80('3FFF8000000000000000'))
    machine.put(0x140, word(0xff|pc<<8))
    machine.run(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)
                +b'\xcd\xf2'+fp(0xd9,0xf9)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)
                +b'\xcd\xf4'+fp(0xdb,0x3e,0x110))
    assert not machine.events
    matched = []
    for name, chain in candidates.items():
        after = 0
        for value in chain:
            after = next((step for step in projected.get(value, ()) if step > after), None)
            if after is None:
                break
        if after is not None:
            matched.append(name)
    return matched,display80(machine.get(0x110,10))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=(*SOURCE_FILES,'tools/probe_log_divider_precisions.py','tools/probe_log_precision.py',
           'verification/log_precision_reference.py','verification/log_pc53_reference.py')
    hashes=source_hashes(files)
    refs=[load_reference(start=0x8a600,segment_gap=96),load_reference(start=0x90400,segment_gap=176)]
    rng=Random(0x8087_265)
    offsets=list(WITNESSES)
    offsets.extend(normal(e,rng.getrandbits(63),s) for e,s in product((-73,-64,-56,-48,-38,-32),range(2)))
    results=[]
    scores={pc:Counter() for pc in (0,3)}
    for x,pc in product(offsets,(0,3)):
        offset=decode_extended(x)
        recips=range(23,32) if pc==0 else range(62,69)
        quotients=range(24,34) if pc==0 else range(62,69)
        candidates={}
        for r,q in product(recips,quotients):
            _,n,p,c=fields(offset,r,q)
            for shift in (78,79):
                raw=int(c*(1<<shift))
                if 0<raw<1<<80:
                    candidates[f'{r}-{q}-{shift}']=(int(n*(1<<78)),int(p*(1<<80)),raw)
        outputs=[observe_projection(ref,x,pc,candidates) for ref in refs]
        assert outputs[0]==outputs[1], [f'{x:020X}',pc,outputs]
        matched,result=outputs[0]
        modes=sorted({'-'.join(name.split('-')[:2]) for name in matched})
        scores[pc].update(modes)
        results.append(dict(x=f'{x:020X}',pc=pc,result=result,modes=modes))
    assert source_hashes(hashes)==hashes
    report=dict(schema='palim8087-log-divider-precisions-v1',native_capture=False,sources_sha256=hashes,
                linked_image_sha256=[ref[1]['derived_image_sha256'] for ref in refs],scores=scores,results=results)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print({pc:score.most_common(18) for pc,score in scores.items()},flush=True)


if __name__=='__main__':
    main()
