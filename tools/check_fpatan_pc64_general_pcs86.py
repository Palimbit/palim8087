# SPDX-License-Identifier: GPL-3.0-or-later
"""Index and replay the FPATAN PC64 common residue domain already present in P87ALL."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from fpatan_pc64_general_qualified_reference import evaluate


from check_fpatan_reduced_short_pcs86 import capture


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--manifest',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    data=json.loads(a.manifest.read_bytes()); assert data['suite_id']=='7C727934DB7EA379'; rows=[]; counts=Counter(); ref=load_reference(start=0x6d900,segment_gap=160)
    sources=('tools/check_fpatan_pc64_general_pcs86.py','tools/check_fpatan_reduced_short_pcs86.py','tools/probe_fptan_precision.py','tools/run_e8087_reference.py','verification/fpatan_pc64_general_qualified_reference.py'); hashes=source_hashes(sources)
    for module in data['modules']:
        for case in module.get('cases',[]):
            if case.get('compiled_code_le','').upper()!='D9F3' or len(case.get('stack80',[]))!=2: continue
            x,y=(int(w,16) for w in case['stack80']); cw=int(case['cw'],16); answer=evaluate(x,y) if cw>>8&3==3 and 15<=((x>>64)-(y>>64))<=30 else None
            if answer is None:continue
            assert cw&128; expected,c1=answer; row=dict(module=module['tag'],id=case['id'],name=case['name'],operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{cw:04X}',predicted=f'{expected:020X}',predicted_c1=c1,crc16=case['crc16']); obs=capture(ref,x,y,cw)
            assert obs['result']==row['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==(0x3820|int(c1)<<9),(row,obs)
            rows.append(dict(row,**obs)); counts[module['tag']]+=1; counts['P-masked' if cw&32 else 'P-unmasked']+=1
    assert len(rows)==56 and source_hashes(sources)==hashes
    report={'schema':'palim8087-fpatan-pc64-general-pcs86-existing-cases-v1','suite_id':data['suite_id'],'manifest_sha256':sha256(a.manifest.read_bytes()).hexdigest(),'linked_image_sha256':ref[1]['derived_image_sha256'],'native_capture':False,'cases':len(rows),'sources_sha256':hashes,'counts':counts,'results':rows}; out.write_bytes(canonical_json(report)+b'\n'); print('Existing DOS recipes',len(rows),dict(counts))
if __name__=='__main__':main()
