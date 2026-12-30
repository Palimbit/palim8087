# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe E8087's pending flags across FNSTENV without running WAIT."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from pathlib import Path

from build_storage import is_build_output
from context_reference import pack_environment
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes
from probe_fptan_precision import PrecisionMachine
from run_e8087_reference import fp, load_reference


def words(data):
    return [int.from_bytes(data[n:n+2],'little') for n in range(0,len(data),2)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    out.mkdir(parents=True)
    files=[*SOURCE_FILES,'tools/probe_fnstenv_pending_e8087.py','verification/context_reference.py']
    hashes=source_hashes(files)
    reference=load_reference(start=0x60010,segment_gap=64)
    plan=[]
    for flag,unmask,seed_ir,iem in product(range(6),range(2),range(2),range(2)):
        cw=(0x37f | (iem << 7)) & ~(unmask << flag)
        sw=(1 << flag) | (0x8080 if seed_ir else 0) | 0x1500
        plan.append(dict(flag=flag,unmask=unmask,iem=iem,seed_ir=seed_ir,cw=cw,sw=sw))
    frozen=canonical_json(plan)
    (out/'plan.json').write_bytes(frozen)
    rows=[]
    counts=Counter()
    for row in plan:
        cw,sw=row['cw'],row['sw']
        env=pack_environment(cw,sw,0xffff,0x63456,0x7c0,0x23456)
        m=PrecisionMachine(reference)
        m.put(0x100,env)
        m.put(0x160,bytes([0xaa])*14)
        body=(b'\xcd\xf6'+fp(0xd9,0x26,0x100)+fp(0xdd,0x3e,0x140)+b'\xcd\xf2'
              +fp(0xd9,0x36,0x160)+b'\xcd\xf3'+fp(0xdd,0x3e,0x150)+fp(0xd9,0x3e,0x152))
        m.run(body)
        saved=words(m.get(0x160,14))
        before=words(m.get(0x140,2))[0]
        after=words(m.get(0x150,2))[0]
        masked=words(m.get(0x152,2))[0]
        assert saved[0]==cw and saved[1]==before and masked==(cw|63)
        counts['ran']+=1
        if before&0x8080:
            counts['pending_before']+=1
            counts['pending_retained']+=int(after&0x8080==before&0x8080)
        rows.append(dict(row,snapshot=saved,pre_sw=before,post_sw=after,post_cw=masked,events=m.events))
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fnstenv-e8087-pending-v1', native_capture=False,
                 conclusions_scope='saved and live software words only',
                 counts=counts,sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                 linked_image_sha256=reference[1]['derived_image_sha256'],results=rows)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(counts))


if __name__=='__main__':
    main()
