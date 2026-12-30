# SPDX-License-Identifier: GPL-3.0-or-later
"""Index and replay the new short FPATAN domain already present in P87ALL."""
import argparse,json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT,canonical_json,load_reference,source_hashes
from probe_fptan_precision import PrecisionMachine,fp,word
from fpatan_reduced_short_reference import evaluate


def capture(ref,x,y,cw):
    m=PrecisionMachine(ref)
    image=word(cw)+word(0x3000)+word(0xfff)+bytes(8)+x.to_bytes(10,'little')+y.to_bytes(10,'little')+bytes(60)
    m.put(0x100,image)
    body=b'\xcd\xf6'+fp(0xdd,0x26,0x100)+b'\xcd\xf2'+fp(0xd9,0xf3)+b'\xcd\xf3'+fp(0xdd,0x36,0x200)
    m.run(body)
    raw=m.get(0x200,94)
    assert int.from_bytes(raw[:2],'little')==cw and not m.events
    return dict(result=f'{int.from_bytes(raw[14:24],"little"):020X}',sw=f'{int.from_bytes(raw[2:4],"little"):04X}',tag=f'{int.from_bytes(raw[4:6],"little"):04X}')


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--manifest',type=Path,required=True); p.add_argument('--output',type=Path,required=True); a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    data=json.loads(a.manifest.read_bytes()); assert data['suite_id']=='7C727934DB7EA379'; rows=[]; counts=Counter(); ref=load_reference(start=0x6d900,segment_gap=160)
    sources=('tools/check_fpatan_reduced_short_pcs86.py','tools/probe_fptan_precision.py','tools/run_e8087_reference.py','verification/fpatan_reduced_short_reference.py'); hashes=source_hashes(sources)
    for module in data['modules']:
        for case in module.get('cases',[]):
            if case.get('compiled_code_le','').upper()!='D9F3' or len(case.get('stack80',[]))!=2: continue
            x,y=(int(w,16) for w in case['stack80']); cw=int(case['cw'],16); answer=evaluate(x,y,(cw>>8)&3,(cw>>10)&3)
            if answer is None:continue
            assert cw&128; expected,c1=answer; row=dict(module=module['tag'],id=case['id'],name=case['name'],operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',control=f'{cw:04X}',predicted=f'{expected:020X}',predicted_c1=c1,crc16=case['crc16']); obs=capture(ref,x,y,cw)
            assert obs['result']==row['predicted'] and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==(0x3820|int(c1)<<9),(row,obs)
            rows.append(dict(row,**obs)); counts[module['tag']]+=1; counts['P-masked' if cw&32 else 'P-unmasked']+=1
    assert len(rows)==168 and source_hashes(sources)==hashes
    report={'schema':'palim8087-fpatan-reduced-short-pcs86-existing-cases-v1','suite_id':data['suite_id'],'manifest_sha256':sha256(a.manifest.read_bytes()).hexdigest(),'linked_image_sha256':ref[1]['derived_image_sha256'],'native_capture':False,'cases':len(rows),'sources_sha256':hashes,'counts':counts,'results':rows}; out.write_bytes(canonical_json(report)+b'\n'); print('Existing DOS recipes',len(rows),dict(counts))
if __name__=='__main__':main()
