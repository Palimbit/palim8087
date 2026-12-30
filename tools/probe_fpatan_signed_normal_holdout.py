# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh significands and precision/rounding boundaries for FPATAN sign wrapper."""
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
from fpatan_signed_normal_reference import partner,transform_positive


def plan():
    rng=Random(0x8087F357)
    for d in (0,1,15,32,62,63,64,65,66,16381,16382,16383,16405,16434,16446,32765):
        for order in (0,1):
            a,b=sorted((J+rng.randrange(J),J+rng.randrange(J)))
            if order==0:a,b=b,a
            if d==0 and order: b=a
            ex=max(0,d-16382);ey=ex-d;x,y=normal(ex,a-J),normal(ey,b-J)
            for pc,rc,sx,sy in product((0,2,3),range(4),range(2),range(2)):
                r,sign=partner(d,sx,sy,rc)
                yield dict(operation='fpatan',group=f'd{d}/o{order}',gap=d,order=order,x_sign=sx,y_sign=sy,x=f'{x|sx<<79:020X}',y=f'{y|sy<<79:020X}',pc=pc,rc=rc,partner_rc=r,predicted_sign=sign,control=f'{0xff|pc<<8|rc<<10:04X}')


def check(rows,scope):
    baselines={(r['gap'],r.get('order',0),r['pc'],r['rc']):r for r in rows if not (r['x_sign'] or r['y_sign'])};counts=Counter();bad=[]
    for r in rows:
        k=(r['gap'],r.get('order',0),r['pc'],partner(r['gap'],r['x_sign'],r['y_sign'],r['rc'])[0]);pred=transform_positive(baselines[k],r['gap'],r['x_sign'],r['y_sign'],r['rc']);valid=all(r[q]==v for q,v in pred.items())
        counts[scope]+=1;counts[scope+'-match']+=valid
        if not valid:bad.append(dict(r,prediction=pred))
    return counts,bad


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('output','scout'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    sources=(*SOURCE_FILES,'tools/probe_fpatan_signed_normal_holdout.py','verification/fpatan_signed_normal_reference.py','verification/fpatan_reduced_short_reference.py');hashes=source_hashes(sources);rows=list(plan());frozen=canonical_json(rows);out.mkdir(parents=True);(out/'plan.json').write_bytes(frozen)
    old=a.scout.read_bytes();scout=json.loads(old);assert scout['capture_completed'];prior=[r for r in scout['results'] if not r['reverse']];counts,bad=check(prior,'scout');ref=load_reference(start=0x74400,segment_gap=256);results=[]
    for r in rows:results.append(dict(r,**observe(ref,r)))
    c,b=check(results,'fresh');counts.update(c);bad+=b
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fpatan-signed-normal-holdout-v1',passed=not bad,rtl_enabled=False,native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),scout_sha256=sha256(old).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results,failures=bad)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n');print(counts,'failures',len(bad),flush=True)
    if bad:print([(r['gap'],r.get('order'),r['pc'],r['rc'],r['x_sign'],r['y_sign'],r['result'],r['prediction']) for r in bad[:5]],flush=True)
if __name__=='__main__':main()
