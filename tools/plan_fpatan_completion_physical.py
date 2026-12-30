# SPDX-License-Identifier: GPL-3.0-or-later
"""Consolidation plan: FPATAN sign/U, raw endpoints and out-of-range diagnostics."""
import argparse,json
from collections import defaultdict,Counter
from pathlib import Path
from random import Random
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:sha256(p.read_bytes()).hexdigest()

def paired(rows,group,limit):
    buckets=defaultdict(list)
    for r in rows:buckets[group(r)].append(r)
    rng=Random(0x8087F35F);keys=sorted(buckets,key=repr);rng.shuffle(keys);chosen=[]
    while keys and len(chosen)<limit:
        nxt=[]
        for k in keys:
            if len(chosen)==limit:break
            v=buckets[k];r=v.pop(rng.randrange(len(v)));chosen.append(r)
            if v:nxt.append(k)
        keys=nxt
    return chosen

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('raw','endpoints','u-c1','scout','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prev=ROOT/'evidence/fpatan-zero-y-physical-plan-20261208.json';pr=ROOT/'evidence/fpatan-zero-y-20261208.json';r=json.loads(pr.read_bytes());assert r['passed'] and sha(prev)==r['physical_plan']['sha256'];cr=ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json';c=json.loads(cr.read_bytes());manifest=Path(c['export'])/'manifest.json';assert sha(manifest)==c['archives']['manifest.json'];m=json.loads(manifest.read_bytes())
    previous={}
    def key(stack,cw,seed,tags):return tuple(stack),cw,seed,tuple(tags) if tags is not None else None
    for mod in m['modules']:
        for v in mod.get('cases',[]):
            if v.get('compiled_code_le')=='D9F3' and len(v.get('stack80',[]))==2:previous[key(v['stack80'],v['cw'],None,None)]=(mod['tag'],v['id'])
    for f in sorted((ROOT/'evidence').glob('fpatan*-physical-plan-*.json')):
        if f.resolve()==a.output.resolve():continue
        for v in json.loads(f.read_bytes()).get('rows',[]):
            if v.get('opcode_le')=='D9F3':previous[key(v['stack80'],v['cw'],v.get('prior_c1'),v.get('source_tags'))]=(f.name,v['id'])
    def old(n):
        ref=r['evidence'][n];p=Path(ref['path']);assert sha(p)==ref['sha256'];return p
    sign=old('sign-masks/result.json');reversed_cap=old('sign-order-scout/result.json');raw=json.loads(a.raw.read_bytes());ep=json.loads(a.endpoints.read_bytes());u=json.loads(a.u_c1.read_bytes());sc=json.loads(a.scout.read_bytes());assert raw['passed'] and ep['passed'] and u['passed'] and sc['capture_completed'];selected=[]
    def add(rows,family,seed=None,tags=False,diag=False):
        for v in rows:selected.append((v,family,v.get('prior_c1',seed),[v['x_tag'],v['y_tag']] if tags else None,diag))
    sr=json.loads(sign.read_bytes())['results'];add(paired([v for v in sr if v['x_sign'] or v['y_sign']],lambda v:(v['gap'],v['pc'],v['rc'],v['x_sign']^v['y_sign']),128),'signed-normal')
    add([v for v in u['results'] if v['c1']!=v['direct_increment']],'precarry-witness');add(paired([v for v in u['results'] if v['c1']==v['direct_increment']],lambda v:(v['gap'],v['rc']),32),'precarry-control')
    add(paired(raw['replayed']+raw['results'],lambda v:(v['gap'],v['pc'],v['um'],v['x_sign']^v['y_sign']),144),'raw-normalized',1,True)
    for fam in ('signed-zero','equal-raw'):
        add(paired([v for v in ep['results'] if v['family']==fam],lambda v:(v['pc'],v['rc'],int(v['x'],16)>>64&32767,v['pm']),96),fam,1,True)
    add(paired([v for v in json.loads(reversed_cap.read_bytes())['results'] if v['reverse']],lambda v:(v['gap'],v['pc'],v['rc']),32),'undefined-order',None,False,True)
    # Probe rather than infer a universal NaN/zero/empty/unnormal policy.
    def excluded(v):
        x,y=int(v['x'],16),int(v['y'],16);mask=(1<<79)-1;J=1<<63
        return 3 in (v['x_tag'],v['y_tag']) or not (x&((1<<64)-1)) or ((y&mask)>(x&mask)) or (not (x&y&J) and (x&mask)!=(y&mask) and (y&mask)!=0)
    add(paired([v for v in sc['results'] if excluded(v)],lambda v:(v['x_format'],v['y_format'],v['pc']),32),'undefined-raw',1,True,True)
    new=[];covered=[];seen=set();counts=Counter()
    for v,fam,seed,tags,diag in selected:
        cw=v.get('cw',v.get('control'));stack=[v['x'],v['y']];k=key(stack,cw,seed,tags)
        if k in seen:continue
        seen.add(k);row=dict(family=fam,precision={0:24,2:53,3:64}[v['pc']],opcode_le='D9F3',stack80=stack,cw=cw,prior_c1=seed,source_tags=tags,diagnostic_only=diag,expected_software80=v['result'],expected_software_status_defined=f'{int(v["sw"],16)&0x3a3f:04X}',expected_software_tag=v['tag'])
        if tags is not None:row['setup']='FRSTOR raw context; do not normalize with FLD'
        if 'events' in v:row['expected_software_events']=v['events']
        if k in previous:covered.append(dict(previous=list(previous[k]),**row))
        else:new.append(dict(id=f'FAC-{len(new)+1:03d}',**row,native_result=None));counts[fam]+=1
    report=dict(schema='palim8087-fpatan-completion-physical-plan-v1',capture_pending=True,added_to_dos_package=False,existing_campaign_id=m['suite_id'],existing_manifest_sha256=sha(manifest),existing_recipes=covered,status_mask_hex='3A3F',software_reference='E8087 1.3',inputs_sha256={n:sha(p) for n,p in [('raw',a.raw),('endpoints',a.endpoints),('u-c1',a.u_c1),('scout',a.scout),('signed',sign),('reversed',reversed_cap),('previous',prev),('planner',Path(__file__))]},rows=new,counts=counts,previous_plan=str(prev.relative_to(ROOT)).replace('\\','/'),note='Undefined-format rows are diagnostic observations, not a specification or assertion of native results. FRSTOR raw context required where indicated.')
    assert not a.output.exists();a.output.write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n');print('new',len(new),'covered',len(covered),'pending',2056+len(new),'counts',dict(counts),sha(a.output))
if __name__=='__main__':main()
