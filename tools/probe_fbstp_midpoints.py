# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure E8087 FBSTP around decimal midpoints and the 18-digit boundary."""
import argparse
from collections import Counter
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, fp, word, real80, display80

from f2xm1_reference import rank
from load_reference import decode_extended, encode_normal

J = 1 << 63
MAXIMUM = 10**18-1
CANONICALIZE = (
    'tools/probe_fbstp_midpoints.py','tools/build_storage.py','tools/run_e8087_reference.py',
    'tools/probe_fptan_precision.py','tools/probe_f2xm1_reference.py','tools/probe_f2xm1_neighborhood.py',
    'tools/link_omf16.py','verification/load_reference.py','verification/f2xm1_reference.py',
)


def input_grid():
    magnitudes = {0,1,2,3,7,8,9,10,11,12,15,16,17,31,127,255,4095,65535,
                  2**31-1,2**40-1,2**48-1,2**57-1,MAXIMUM-1,MAXIMUM}
    marked={}
    for n in magnitudes:
        centered=rank(encode_normal(F(2*n+1,2)))
        for i in [-32,-8,-4,-2,-1,0,1,2,4,8,32]:
            q,r=divmod(centered+i,J)
            raw=(q<<64)|(J+r)
            marked[raw]=dict(center_integer=n,center_offset=i)
    return marked


def from_bcd(raw):
    if raw >> 72 & 0x7F:
        return None
    magnitude=0
    for digit in reversed(range(18)):
        nibble=raw>>(4*digit)&15
        if nibble>9:
            return None
        magnitude=magnitude*10+nibble
    return magnitude


def capture(reference,row):
    machine=ExponentialMachine(reference)
    cw=int(row['control'],16)
    machine.put(0x100,real80(row['angle']))
    machine.put(0x110,bytes((0xA5,))*10)
    machine.put(0x140,word(cw))
    body=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'
          +fp(0xdf,0x36,0x110)+b'\xcd\xf3'+fp(0xd9,0x36,0x160))
    machine.run(body)
    env=machine.get(0x160,14)
    assert int.from_bytes(env[:2],'little')==cw and not machine.events
    raw=int(display80(machine.get(0x110,10)),16)
    return dict(bcd=f'{raw:020X}',magnitude=from_bcd(raw),sign=raw>>79,
                sw=f'{int.from_bytes(env[2:4],"little"):04X}',
                tag=f'{int.from_bytes(env[4:6],"little"):04X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output directory under build required')
    plan=[]
    for raw, metadata in sorted(input_grid().items()):
        value=decode_extended(raw)
        whole=value//1
        tail=value-whole
        for sign in (0,1):
            for rc in range(4):
                plan.append(dict(angle=f'{raw|(sign<<79):020X}',control=f'{0x03FF|(rc<<10):04X}',
                                 chop=int(whole),nearest_strict=int(whole)+(tail>F(1,2)),
                                 nearest_even=int(whole)+(tail>F(1,2) or (tail==F(1,2) and bool(whole&1))),
                                 nearest_away=int(whole)+(tail>=F(1,2)),**metadata))
    hashes=source_hashes(CANONICALIZE)
    encoded=canonical_json(plan)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(encoded)
    print(f'{len(plan)} midpoint cases frozen',flush=True)
    reference=load_reference()
    summary=Counter()
    rows=[]
    for index,row in enumerate(plan,start=1):
        observed=capture(reference,row)
        rc=(int(row['control'],16)>>10)&3
        for rule in ('chop','nearest_strict','nearest_even','nearest_away'):
            want=row[rule] if row[rule]<=MAXIMUM else None
            summary[rc,rule,want==observed['magnitude']]+=1
        rows.append(dict(row,**observed))
        if index%500==0:
            print(f'{index}/{len(plan)}',flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==encoded
    result=dict(schema='palim8087-fbstp-software-midpoints-v1',passed=True,
                plan_sha256=hashlib.sha256(encoded).hexdigest(),
                sources_sha256=hashes,linked_image_sha256=reference[1]['derived_image_sha256'],
                native_capture=False,rtl_changed=False,
                summary=[dict(rc=rc,rule=rule,agrees=mark,cases=n) for (rc,rule,mark),n in sorted(summary.items())],
                results=rows)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(result['summary']),flush=True)


if __name__ == '__main__':
    main()
