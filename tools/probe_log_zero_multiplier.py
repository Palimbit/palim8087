# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the signed zero and P in FYL2X/FYL2XP1 with zero Y."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
from math import isqrt
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from log_zero_reference import evaluate

J=1<<63


def request_plan():
    rng=Random(0x8087_00F9)
    exact_domain_end=(16381<<64)|((1<<65)-isqrt(1<<129)-1)
    powers=(normal(e,0) for e in (-16382,-1024,-65,-1,0,1,12,16382))
    x_for_log=set(powers)
    x_for_log.update(normal(e,f) for e,f in product(
        (-16382,-128,-63,-27,-2,-1,0,1,2,29,64,1024,16382),(1,J-1)))
    x_for_log.update(normal(rng.randrange(-16382,16383),rng.randrange(1,J)) for _ in range(12))
    x_for_log1p={normal(e,f,s) for e,f,s in product(
        (-16382,-512,-65,-64,-63,-32,-16,-3),(0,J-1),(0,1))}
    x_for_log1p.update((s<<79)|(exact_domain_end-d) for d,s in product(range(4),range(2)))
    for operation,inputs in (('fyl2x',x_for_log),('fyl2xp1',x_for_log1p)):
        for x,y,pc,rc in product(sorted(inputs),(0,1<<79),(0,2,3),range(4)):
            value,flags=evaluate(operation,x,y,pc)
            yield dict(operation=operation,x=f'{x:020X}',y=f'{y:020X}',
                       control=f'{0xff|(pc<<8)|(rc<<10):04X}',expected=f'{value:020X}',expected_flags=flags)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*SOURCE_FILES,'tools/probe_log_zero_multiplier.py','verification/log_zero_reference.py'])
    plan=list(request_plan())
    data=canonical_json(plan)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(data)
    ref=load_reference()
    results=[]
    stats=Counter()
    for index,row in enumerate(plan,start=1):
        actual=observe(ref,row)
        word=actual['result']
        flags=int(actual['sw'],16)&63
        ok=(word==row['expected'] and flags==row['expected_flags']
            and int(actual['sw'],16)&0x3800==0x3800 and actual['tag']=='7FFF')
        stats[row['operation'],flags,ok]+=1
        results.append(dict(row,**actual))
        if index%480==0:
            print(f'{index}/{len(plan)}',flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==data
    summary=[dict(operation=op,flags=flags,matches=ok,rows=n) for (op,flags,ok),n in sorted(stats.items())]
    report=dict(schema='palim8087-log-zero-multiplier-v1',passed=all(row['matches'] for row in summary),
        native_capture=False,plan_sha256=sha256(data).hexdigest(),sources_sha256=hashes,
        linked_image_sha256=ref[1]['derived_image_sha256'],summary=summary,results=results)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
