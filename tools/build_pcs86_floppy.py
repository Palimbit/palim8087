# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a complete PCS 86 campaign with bounded 1.44 MB floppy volumes."""
import argparse,os
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

import build_8087_suite as suite
from probe_suite_cases import Case
from scale_nan_remainder_c2_reference import image

ROOT = Path(__file__).resolve().parents[1]
CAPACITY = 2847*512

def extra_cases():
    seen = set()
    for path in sorted((ROOT/'evidence').glob('*physical-plan*.json')):
        plan = json.loads(path.read_bytes())
        for row in plan.get('rows', []):
            op = row.get('opcode_le')
            if not op:
                raise ValueError('missing opcode '+path.name)
            cw = int(row['cw'], 16)
            if 'memory_le' in row:
                memory = bytes.fromhex(row['memory_le'])
            else:
                values = [int(x,16) for x in row['stack80']]
                top = 6 if len(values)>1 else 7
                tags = row.get('source_tags')
                if tags is None:
                    tags = [1 if (x&((1<<79)-1))==0 else
                            2 if (x>>64&32767) in (0,32767) else 0 for x in values]
                cc = (2 if row.get('prior_c1') else 0)
                status = int(row.get('initial_sw', f'{top<<11|cc<<8:04X}'),16)
                top = status>>11&7
                cc = (status>>11&8)|(status>>8&7)
                memory = image(values[0],values[1] if len(values)>1 else 0,
                               tags[0],tags[1] if len(tags)>1 else 3,top,cw,cc,0)
            # The physical collector observes exceptions with IEM set.
            # Native IRQ routing is outside this DOS transport campaign.
            cw|=0x80
            memory=cw.to_bytes(2,'little')+memory[2:]
            key = op,memory
            if key in seen:
                continue
            seen.add(key)
            body=['dd26','@mem_in+0','9b',op]
            capture=0
            if op.upper()=='DF36':
                body.append('@mem_out+0')
                capture=10
            yield Case('DSK', path.stem+'-'+str(row.get('id',len(seen))),
                       body,memory=memory,cw=cw,capture=capture,
                       note='raw observation from '+path.name+'; IEM1 for bounded capture; native answer pending')

    scouts=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fprem-quotient-dpre-20261214/build')
    for filename in ("quotient-scout.jsonl","dpre-scout.jsonl"):
        for line in (scouts/filename).read_bytes().splitlines():
            row=json.loads(line)
            a,b,cw=(int(row[k],16) for k in ("a","b","cw"))
            memory=image(a,b,*row["tags"],row["top"],cw,row["cc"],0)
            key="D9F8",memory
            if key in seen:continue
            seen.add(key)
            yield Case("DSK",filename+"-"+str(len(seen)),
                       ["dd26","@mem_in+0","9b","d9 f8"],memory=memory,cw=cw,
                       note="FPREM quotient or D prior software question; chip answer unknown")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    output=args.output.resolve()
    from build_storage import is_build_output
    if not is_build_output(output,ROOT) or output.exists():
        parser.error('new build output required')
    original=suite.campaign
    additions=list(extra_cases())
    def combined():
        cases=original()
        keys={(tuple(x.code),x.memory,x.cw) for x in cases}
        for c in additions:
            k=tuple(c.code),c.memory,c.cw
            if k not in keys:
                cases.append(c);keys.add(k)
        return cases
    suite.campaign=combined
    suite.MAX_MODULE_CASES=128
    oldquiet=suite.quiet_restore_wait
    suite.quiet_restore_wait=lambda c: (c.group=='DSK' and len(c.memory)==94 and
        c.code[:3]==['dd26','@mem_in+0','9b'] and c.cw==int.from_bytes(c.memory[:2],'little')
        and not int.from_bytes(c.memory[2:4],'little')&0x8080) or oldquiet(c)
    saved=sys.argv
    sys.argv=[saved[0],'--output',str(output)]
    try:suite.main()
    finally:sys.argv=saved
if __name__=='__main__':
    main()
