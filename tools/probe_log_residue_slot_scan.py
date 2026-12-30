# SPDX-License-Identifier: GPL-3.0-or-later
"""Locate the repeated numerator word independent of any hypothesized divisor."""
import argparse,json
from fractions import Fraction as F
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from load_reference import decode_extended
from probe_log_factor_transfers import reduce,fields
from probe_log_residue_inversion import capture,invert


def locate(v,delta):
    r,path=reduce(delta,'pc',67,'shift','truncate');e,n,*_=fields(r);cand=[]
    for w,steps in v.items():
        t1=next((t for t,s in steps if s==248),None)
        if t1 is None:continue
        t2=next((t for t,s in steps if s==224 and t>t1),None)
        t3=next((t for t,s in steps if s==200 and t2 is not None and t>t2),None)
        if t3 is None:continue
        cand.append((abs(w-n),w,t1,t2,t3))
    best=[]
    for diff,w,t1,t2,t3 in sorted(cand)[:5]:
        ms=[]
        if w&8191==0:
            for m in invert(w>>13,e):
                residue=F(m)*F(2)**(e-66);ms.append(dict(m=f'{m:017X}',delta_units=str((residue-r)*F(2)**(66-e))))
        best.append(dict(token=f'{w:020X}',delta_raw=str(w-n),low13=w&8191,steps=[t1,t2,t3],residues=ms))
    near=sorted((abs(w-n),w,t) for w,steps in v.items() for t,s in steps if s==248)[:5]
    return dict(predicted_n=f'{n:020X}',predicted_e=e,path=list(path),repeated=best,nearest=[dict(word=f'{w:020X}',delta_raw=str(w-n),step=t) for _,w,t in near])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prior','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    old=json.loads(a.prior.read_bytes());xs=[int(r['x'],16) for r in old['rows']];sources=(*SOURCE_FILES,'tools/probe_log_factor_transfers.py','tools/probe_log_residue_inversion.py','tools/probe_log_residue_slot_scan.py');hashes=source_hashes(sources);refs=[load_reference(start=0x75c00,segment_gap=160),load_reference(start=0x75e00,segment_gap=208)];rows=[];out.mkdir(parents=True)
    for x in xs:
        parts=[]
        for ref in refs:
            v,z=capture(ref,x);parts.append((locate(v,decode_extended(x)),z))
        assert parts[0]==parts[1];v,z=parts[0];rows.append(dict(x=f'{x:020X}',result=z,**v));print(f'{x:020X}',v['predicted_n'],[(r['token'],r['delta_raw'],r['low13'],r['residues']) for r in v['repeated'][:1]],flush=True)
    assert source_hashes(sources)==hashes
    report=dict(schema='palim8087-log-residue-slot-scan-v1',native_capture=False,numeric_data_only=True,rtl_changed=False,source_sha256=hashes,prior_sha256=sha256(a.prior.read_bytes()).hexdigest(),linked_images_sha256=[r[1]['derived_image_sha256'] for r in refs],rows=rows);(out/'result.json').write_bytes(canonical_json(report)+b'\n')
if __name__=='__main__':main()
