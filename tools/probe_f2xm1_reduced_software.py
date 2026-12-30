# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze and observe general-domain F2XM1 with the E8087 PC24/PC53 controls."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import (ROOT, SOURCE_FILES, TimedExponentialMachine,
    canonical_json, display80, fp, load_reference, real80, source_hashes, word)
from f2xm1_reconstruction_words_reference import packet
from f2xm1_reduced_software_reference import evaluate
from f2xm1_software_words_reference import factor_table
from probe_f2xm1_software_words import SOURCES as MODEL_SOURCES

J=1<<63


def requests():
    rng=Random(0x8087_F20C)
    words=set()
    for exponent in range(-63,0):
        significands=(J,) if exponent==-1 else (J,J+1,2*J-1,*(J+rng.randrange(J) for _ in range(6)))
        words.update(((exponent+16383)<<64)|sig for sig in significands)
    logs=dict(factor_table())
    paths=[(i,) for i in logs]
    paths.extend((i,j) for i,j in combinations(logs,2) if (3*i+j)%11==0)
    for indices in paths:
        center=packet(sum(logs[i] for i in indices))
        words.update(range(center-9,center+10))
    return sorted(words)


def observe(ref, angle, pc, rc):
    machine=TimedExponentialMachine(ref)
    control=0xff|(pc<<8)|(rc<<10)
    machine.put(0x100,real80(angle))
    machine.put(0x140,word(control))
    body=(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)
          +b'\xcd\xf2'+fp(0xd9,0xf0)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)
          +b'\xcd\xf4'+fp(0xdb,0x3e,0x110))
    machine.run(body)
    header=machine.get(0x160,14)
    status=int.from_bytes(header[2:4],'little')
    tag=int.from_bytes(header[4:6],'little')
    assert int.from_bytes(header[:2],'little')==control and not machine.events
    assert status&0x383f==0x3820 and tag==0x3fff
    return dict(observed=display80(machine.get(0x110,10)),sw=f'{status:04X}',tag=f'{tag:04X}',
                guest_steps=machine.boundaries[243]-machine.boundaries[242]-1)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new directory below build required')
    hashes=source_hashes([*SOURCE_FILES,*MODEL_SOURCES,'tools/probe_f2xm1_reduced_software.py',
                          'verification/f2xm1_reduced_software_reference.py'])
    equality=packet(dict(factor_table())[8])
    pure_thresholds={packet(c) for _,c in factor_table()}
    plan=[]
    for index,raw in enumerate(requests()):
        pcs=(0,2,3) if raw in pure_thresholds or abs(raw-equality)<=2 else (0,2)
        rcs=range(4) if index%7==0 or raw in pure_thresholds or abs(raw-equality)<=2 else (index%4,)
        for pc,rc in product(pcs,rcs):
            expected,factors=evaluate(raw,pc)
            plan.append(dict(raw=f'{raw:020X}',pc=pc,rc=rc,predicted=f'{expected:020X}',factors=factors))
    encoded=canonical_json(plan)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(encoded)
    ref=load_reference()
    rows=[]
    counters=Counter()
    for n,row in enumerate(plan,start=1):
        observed=observe(ref,row['raw'],row['pc'],row['rc'])
        rows.append(dict(row,**observed))
        counters[row['pc'],bool(row['factors']),row['predicted']==observed['observed']]+=1
        if n%480==0:
            print(f'{n}/{len(plan)}',flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==encoded
    summary=[dict(pc=pc,has_factors=f,matched=ok,rows=n) for (pc,f,ok),n in sorted(counters.items())]
    result=dict(schema='palim8087-f2xm1-reduced-software-v1',
                passed=all(row['matched'] for row in summary),plan_sha256=sha256(encoded).hexdigest(),
                source_git_lf_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],
                native_capture=False,binary_or_rom_redistributed=False,summary=summary,results=rows)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
