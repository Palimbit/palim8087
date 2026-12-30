# SPDX-License-Identifier: GPL-3.0-or-later
"""Scout signed and reversed normal FPATAN operands; no RTL support claimed."""
import argparse,json
from collections import Counter
from itertools import product
from pathlib import Path
from random import Random
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES,normal,observe
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_reduced_short_reference import J


def plan():
    rng=Random(0x8087F356)
    for d in (0,1,14,15,16,23,24,33,63,64,65,1024,16382):
        a,b=J+rng.randrange(J),J+rng.randrange(J)
        if d==0 and b>=a:a,b=max(a,b),min(a,b)
        x,y=normal(0,a-J),normal(-d,b-J)
        for pc,rc,rev,sx,sy in product((0,2,3),range(4),range(2),range(2),range(2)):
            # Full sign matrix in the qualified magnitude order; reversed
            # order at only the first two gaps and both 64/65 boundaries.
            if rev and d not in (0,1,64,65):continue
            u,v=(y,x) if rev else (x,y)
            yield dict(operation='fpatan',group=f'd{d}',gap=d,reverse=rev,x_sign=sx,y_sign=sy,x=f'{u|sx<<79:020X}',y=f'{v|sy<<79:020X}',pc=pc,rc=rc,control=f'{0xff|pc<<8|rc<<10:04X}')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_sign_order.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x74200,segment_gap=256);results=[];failures=[];base={};counts=Counter()
    for r in rows:
        try:obs=observe(ref,r)
        except Exception as e:
            failures.append(dict(r,error=str(e)[:500],error_type=type(e).__name__));continue
        result=dict(r,**obs);results.append(result);key=(r['gap'],r['reverse'],r['pc'],r['rc']);case=(r['reverse'],r['x_sign'],r['y_sign'])
        counts[f'observed/{case}']+=1
        if not r['x_sign'] and not r['y_sign']:base[key]=obs
        if key in base:
            q=base[key];v=int(obs['result'],16);w=int(q['result'],16)
            for name,good in [('same',v==w),('magnitude',v&((1<<79)-1)==w&((1<<79)-1)),('signed-y',v==((w&((1<<79)-1))|r['y_sign']<<79)),('status-tag',obs['sw']==q['sw'] and obs['tag']==q['tag'])]:counts[f'{name}/{case}']+=good
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-sign-order-scout-v1',capture_completed=True,rtl_enabled=False,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,observed=len(results),failed_observations=len(failures),results=results,failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print('observed',len(results),'failed',len(failures), counts,flush=True)
if __name__=='__main__':main()
