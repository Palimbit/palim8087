# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze a small zero-Y physical campaign delta without rewriting P87ALL."""
from pathlib import Path
from hashlib import sha256
import argparse,json

ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('masks','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prior=ROOT/'evidence/fpatan-reduced-underflow-20261208.json';r=json.loads(prior.read_bytes());assert r['passed'];prev=ROOT/'evidence/fpatan-reduced-underflow-physical-plan-20261208.json';pv=json.loads(prev.read_bytes());assert sha(prev)==r['physical_plan']['sha256']
    campaign_receipt=ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json';c=json.loads(campaign_receipt.read_bytes());manifest=Path(c['export'])/'manifest.json';assert sha(manifest)==c['archives']['manifest.json']==pv['existing_manifest_sha256'];m=json.loads(manifest.read_bytes());assert m['suite_id']==pv['existing_campaign_id'];
    existing={}
    for mod in m['modules']:
        for v in mod.get('cases',[]):
            if v.get('compiled_code_le')=='D9F3' and len(v.get('stack80',[]))==2:existing[(tuple(v['stack80']),v['cw'],None)]=(mod['tag'],v['id'])
    # Also detect overlap with not-yet-consolidated deltas.
    pending={}
    for f in sorted((ROOT/'evidence').glob('fpatan*-physical-plan-*.json')):
        if f.resolve()==a.output.resolve():continue
        for v in json.loads(f.read_bytes()).get('rows',[]):
            if v.get('opcode_le')=='D9F3':pending[(tuple(v['stack80']),v['cw'],v.get('prior_c1'))]=(f.name,v['id'])
    ref=r['evidence']['zero-holdout/result.json'];hold=Path(ref['path']);assert sha(hold)==ref['sha256'];mask=json.loads(a.masks.read_bytes());assert mask['passed'];selected=[];seen=set()
    for v in json.loads(hold.read_bytes())['results']:
        if v['x_bias'] in (1,15,16,63,64,16381,16382,32766) and int(v['x'],16)&((1<<64)-1)==1<<63:selected.append((v,None,'endpoint'))
    for v in mask['results']:
        if v['x_bias'] in (16,64,16382):selected.append((v,v['prior_c1'],'mask-edge'))
    assert len(selected)==336
    new=[];covered=[]
    for v,seed,family in selected:
        cw=v.get('cw',v.get('control'));key=((v['x'],v['y']),cw,seed);assert key not in seen;seen.add(key)
        row=dict(family=family,precision={0:24,2:53,3:64}[v['pc']],x_bias=v['x_bias'],opcode_le='D9F3',stack80=list(key[0]),cw=cw,prior_c1=seed,expected_software80=v['result'],expected_software_status_defined=f'{int(v["sw"],16)&0x3a3f:04X}',expected_software_tag=v['tag'])
        if seed is not None:row['expected_software_events']=v['expected_events']
        if key in existing:covered.append(dict(module=existing[key][0],case_id=existing[key][1],**row))
        elif key in pending:covered.append(dict(plan=pending[key][0],case_id=pending[key][1],**row))
        else:new.append(dict(id=f'FZY-{len(new)+1:03d}',**row,native_result=None))
    report=dict(schema='palim8087-fpatan-zero-y-physical-plan-v1',capture_pending=True,added_to_dos_package=False,existing_campaign_id=m['suite_id'],existing_manifest_sha256=sha(manifest),existing_recipes=covered,status_mask_hex='3A3F',software_reference='E8087 1.3',inputs_sha256={'masks':sha(a.masks),'holdout':sha(hold),'prior':sha(prior),'planner':sha(Path(__file__))},rows=new,previous_plan=str(prev.relative_to(ROOT)).replace('\\','/'),note='Canonical positive X and signed zero Y across PC/RC, exponent and sign branches, seeded PM/IEM/C1. No original-chip results.')
    assert not a.output.exists();a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n');print('new',len(new),'covered',len(covered),'pending',1720+len(new),sha(a.output))
if __name__=='__main__':main()
