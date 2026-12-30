# SPDX-License-Identifier: GPL-3.0-or-later
"""Index and compare P87ALL PC24 middle FPATAN cases without regenerating DOS media."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from check_fpatan_reduced_short_pcs86 import capture
from fpatan_pc24_middle_reference import evaluate

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',required=True,type=Path);p.add_argument('--output',required=True,type=Path);p.add_argument('--min-gap',type=int,choices=(33,34),default=34);a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    data=json.loads(a.manifest.read_bytes());assert data['suite_id']=='7C727934DB7EA379';ref=load_reference(start=0x6e410,segment_gap=128);rows=[];counts=Counter();files=('tools/check_fpatan_pc24_middle_pcs86.py','tools/check_fpatan_reduced_short_pcs86.py','verification/fpatan_pc24_middle_reference.py');hashes=source_hashes(files)
    for module in data['modules']:
        for case in module.get('cases',[]):
            if case.get('compiled_code_le','').upper()!='D9F3' or len(case.get('stack80',[]))!=2:continue
            x,y=(int(w,16) for w in case['stack80']);cw=int(case['cw'],16);v=evaluate(x,y)
            if cw>>8&3 or v is None or (x>>64)-(y>>64)<a.min_gap:continue
            assert cw&128; expected,c1=v; assert not c1
            obs=capture(ref,x,y,cw);assert int(obs['result'],16)==expected and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820
            rows.append(dict(module=module['tag'],id=case['id'],name=case['name'],control=f'{cw:04X}',x=f'{x:020X}',y=f'{y:020X}',crc16=case['crc16'],**obs));counts[module['tag']]+=1;counts['P-masked' if cw&32 else 'P-unmasked']+=1
    assert len(rows)==(96 if a.min_gap==33 else 72) and source_hashes(files)==hashes;out.write_bytes(canonical_json(dict(schema='palim8087-fpatan-middle-pcs86-existing-v1',suite_id=data['suite_id'],manifest_sha256=sha256(a.manifest.read_bytes()).hexdigest(),linked_image_sha256=ref[1]['derived_image_sha256'],native_capture=False,min_gap=a.min_gap,sources_sha256=hashes,cases=len(rows),counts=counts,results=rows))+b'\n');print(len(rows),dict(counts))
if __name__=='__main__':main()
