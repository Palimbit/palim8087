# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent PC64 masked-U carry/C1 test across the gradual boundary."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_u_c1_reference import J,evaluate


def plan():
    rng=Random(0x8087F35A)
    for d in (16382,16383,16384,16385,16386,16387,16389,16405,16434,16444,16445,16446,16447,32765):
        for i in range(32 if d<=16386 else 8):
            a,b=J+rng.randrange(J),J+rng.randrange(J)
            if d==16382:a,b=max(a,b),min(a,b)
            ex=d-16382;ey=-16382;x,y=normal(ex,a-J),normal(ey,b-J)
            for rc in range(4):
                v,flags,tag,c1,inc=evaluate(x,y,rc);yield dict(operation='fpatan',gap=d,pc=3,rc=rc,x=f'{x:020X}',y=f'{y:020X}',control=f'{0x3ff|rc<<10:04X}',predicted=f'{v:020X}',flags=flags,tag_expected=tag,c1=c1,direct_increment=inc)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_pc64_u_c1.py','verification/fpatan_pc64_u_c1_reference.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen);ref=load_reference(start=0x74a00,segment_gap=256);counts=Counter();results=[];bad=[]
    for r in rows:
        o=observe(ref,r);good=o['result']==r['predicted'] and o['tag']==r['tag_expected'] and int(o['sw'],16)&0x3a3f==0x3800|r['flags']|r['c1']<<9;counts['total']+=1;counts['matched']+=good
        if r['c1']!=r['direct_increment']:counts['precarry_witness']+=1;counts['precarry_match']+=good
        results.append(dict(r,**o))
        if not good:bad.append(results[-1])
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-pc64-u-c1-v1',passed=not bad,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad,native_capture=False);(out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print(bad[:3],flush=True)
if __name__=='__main__':main()
