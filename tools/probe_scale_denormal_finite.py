# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze finite FSCALE denormal observations and FPREM diagnostic controls."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from load_reference import encode_normal
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from run_e8087_reference import Machine, fp
from scale_denormal_finite_reference import evaluate
from scale_nan_remainder_c2_reference import image

J = 1 << 63
SIGN = 1 << 79


def row(family, a, b, tags, cw, top, cc, operation=0xfd):
    return dict(family=family, a=f'{a:020X}', b=f'{b:020X}', tags=tags,
                cw=f'{cw:04X}', top=top, cc=cc, operation=operation)


def plan():
    decimals = (1, Fraction(3, 2), 2, 63, 64, 500, 32765, Fraction(131063, 4))
    denormals = (1, (J >> 1) | 0x1851, J - 1)
    cfg = tuple(product((0, 2, 3), range(4), range(2)))
    for i, (n, d, sign) in enumerate(product(decimals, denormals, (0, SIGN))):
        for j, (pc, rc, dm) in enumerate(cfg):
            cw = 0xfd | dm<<1 | pc<<8 | rc<<10
            yield row('D-ST0-finite', d|sign, encode_normal(Fraction(n)), [2,0], cw, (i+j)%8, (3*i+j)%16)
    for i, (n, d, sign) in enumerate(product((-32768, -64, -1, 32766, 32767), denormals, (0,SIGN))):
        for dm in (0,1):
            yield row('D-ST0-edge', d|sign, encode_normal(Fraction(n)), [2,0], 0x3fd|dm<<1, i%8, (i+dm)%16)
    for i, (n, d, sign) in enumerate(product((1, -3, 32765), denormals, (0, SIGN))):
        for dm in (0,1):
            yield row('D-ST1-finite', encode_normal(Fraction(n)), d|sign, [0,2], 0x3fd|dm<<1, i%8, (i+dm)%16)
    for i, (a, tag) in enumerate(((1<<64,0),(32766<<64,0),(2<<64|1,0),(8<<64|1<<61,0),(1,2))):
        for sign, exp, um in product((0,SIGN), (1, 16383, 32767), (0,1)):
            yield row('FPREM-diagnostic',a|sign,exp<<64|J,[tag,2 if exp==32767 else 0],
                      0x3ef|um<<4,i%8,(i+um)%16,0xf8)


def observe(reference, request):
    a,b,cw=(int(request[k],16) for k in ('a','b','cw'))
    top=request['top']
    expected=image(a,b,*request['tags'],top,cw,request['cc'],0)
    machine=Machine(reference)
    machine.put(0x100,expected)
    machine.run(fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x200)+fp(0xdd,0x26,0x100)
                +fp(0xd9,request['operation'])+fp(0xdd,0x36,0x300))
    before,after=machine.get(0x200,94),machine.get(0x300,94)
    assert before[:6]==expected[:6] and before[14:]==expected[14:],request
    assert after[:2]==expected[:2] and after[24:]==expected[24:],request
    sw=int.from_bytes(after[2:4],'little')
    tag=int.from_bytes(after[4:6],'little')
    old=int.from_bytes(before[4:6],'little')
    assert sw>>11&7==top and (tag^old)&~(3<<(2*top))==0,request
    data=int.from_bytes(after[14:24],'little')
    return dict(result=f'{data:020X}',sw=f'{sw:04X}',tag=tag>>(2*top)&3,flags=sw&63)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    hashes=source_hashes((*SOURCE_FILES,'tools/probe_scale_denormal_finite.py',
                          'verification/scale_denormal_finite_reference.py',
                          'verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py'))
    requests=list(plan())
    frozen=canonical_json(requests)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x75f00,segment_gap=192)
    results,failures,counts=[],[],Counter()
    for request in requests:
        actual=observe(ref,request)
        counts[request['family']]+=1
        if request['operation']==0xfd:
            a,b,cw=(int(request[k],16) for k in ('a','b','cw'))
            want,tag,flags,code=evaluate(a,b,*request['tags'],cw)
            if code!=1:
                counts['masked-D-write' if code==0 else 'unmasked-D-retain']+=1
                if (f'{want:020X}',tag,flags)!=(actual['result'],actual['tag'],actual['flags']):
                    failures.append(dict(request,observed=actual))
        results.append(dict(request,observed=actual))
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fscale-denormal-finite-software-v1',passed=not failures,
                native_capture=False,plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],sources_sha256=hashes,
                counts=counts,results=results,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,len(failures),'disagreements',flush=True)


if __name__=='__main__':
    main()
