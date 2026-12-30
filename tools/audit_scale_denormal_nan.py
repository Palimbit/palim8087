# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit frozen corpus delta and reuse of existing input-only PCS86 campaign."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='0af4913f621de8f7812facac524cb7069dde87ed'
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--prior-fixtures',type=Path,required=True);p.add_argument('--current-fixtures',type=Path,required=True)
 p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build result required')
 old,new=a.prior_fixtures,a.current_fixtures
 receipts=[]
 for folder,is_old in [(old,True),(new,False)]:
  raw=(folder/'result.json').read_bytes();d=json.loads(raw);assert d['passed']
  receipts.append(sha(raw))
  for s,h in d['sources_sha256'].items():
   frozen=(folder/'source'/s).read_bytes();assert sha(frozen)==h
   if s.startswith('rtl/'):
    wanted=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+s],cwd=ROOT) if is_old else (ROOT/s).read_bytes()
    assert frozen.replace(b'\r\n',b'\n')==wanted.replace(b'\r\n',b'\n'),s
  for f,key in [('scale.hex','vector_sha256'),('scale-slice.hex','sequence_sha256')]:assert sha((folder/f).read_bytes())==d[key]
 assert (old/'scale.hex').read_bytes()==(new/'scale.hex').read_bytes()
 before=[int(x,16) for x in (old/'scale-slice.hex').read_text().splitlines()]
 after=[int(x,16) for x in (new/'scale-slice.hex').read_text().splitlines()];assert len(before)==len(after)==12320
 changed=[]
 for i,(x,y) in enumerate(zip(before,after)):
  assert x>>89==y>>89,'input changed'
  if x==y:continue
  assert x&1 and not y&1 and y>>7&3==2 and y>>1&63==3
  aa=y>>173;bb=y>>93&((1<<80)-1);result=y>>9&((1<<80)-1)
  dn=lambda v:(v&((1<<79)-1)) in [1] # literal pre-existing corpus member
  nan=lambda v:(v&((1<<79)-1))==0x7fffc000000000000123
  assert (dn(aa) and nan(bb) and result==bb) or (nan(aa) and dn(bb) and result==aa)
  changed.append(i)
 assert len(changed)==32
 sys.path.insert(0,str(ROOT/'verification'));from nan_c2_observations import observations
 expected={(g,n):(im,op) for g,n,im,op in observations()};raw=a.manifest.read_bytes();m=json.loads(raw)
 assert m['suite_id']=='3B663234FE6D85E5' and m['expected_rows']==37743
 actual={(c['group'],c['name']):c for mod in m['modules'] for c in mod.get('cases',[]) if c['group'] in ['SNN','RC2']}
 assert actual.keys()==expected.keys() and len(actual)==7680
 dn_rows=[]
 for key,(im,op) in expected.items():
  c=actual[key];assert c['memory_le']==im.hex().upper() and c['code']==['dd26','@mem_in+0','9b',op]
  if key[0]=='SNN' and ('-case120' in key[1] or '-case121' in key[1]):
   assert im[:2]==int(c['cw'],16).to_bytes(2,'little') and int(c['cw'],16)&128
   dn_rows.append(dict(id=c['id'],name=c['name'],context_sha256=sha(im),compiled_code_sha256=sha(bytes.fromhex(c['compiled_code_le']))))
 assert len(dn_rows)==96
 suite=a.manifest.parent
 for name,meta in m['files'].items():assert sha((suite/'DOS'/name).read_bytes())==meta['sha256']
 export=json.loads((ROOT/'evidence/scale-infinity-native-export.json').read_bytes())
 for name,h in export['files_sha256'].items():assert sha((Path(export['directory'])/name).read_bytes())==h
 sources=['tools/audit_scale_denormal_nan.py','verification/nan_c2_observations.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py']
 d=dict(schema='palim8087-scale-denormal-nan-delta-v1',passed=True,base_commit=BASE,prior_and_current_fixture_receipts_sha256=receipts,
  primitive_vectors_identical=77856,slice_inputs_identical=len(before),changed_slice_indices=changed,only_delta='32 previously excluded coherent canonical D/NaN rows now return exact NaN and D+I with D masked',
  suite_id=m['suite_id'],manifest_sha256=sha(raw),existing_input_cases_identical=7680,existing_D_NaN_cases=dn_rows,native_export_unchanged=export['files_sha256'],
  source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False,
  native_verdict='INCONCLUSIVE',limits='Existing96 native D/NaN rows are IEM1,IC0,PC24/53/64,allRC,bothI/D masks,bothorders,NAN and smallest positive denormal. Not all RTL payload/sign/IC cases; no original result or timing observed. Existing compiled collector and seven-byte quiet-restore WAIT recipe preserved.')
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,primitive=77856,changed=32,existing_native_D_NaN=96,package_unchanged=True)))
if __name__=='__main__':main()
