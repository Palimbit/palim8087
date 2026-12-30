# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate raw compiled FPREM inputs and bounded CPU LOOP recipes; never numerical answers."""
import argparse,copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sha=lambda b:hashlib.sha256(b).hexdigest()

def verify(m):
 sys.path.insert(0,str(ROOT/'verification'));from remainder_partial_observations import observations
 expected={name:(im,steps) for name,im,steps in observations()};assert len(expected)==1008
 cases=[c for mod in m['modules'] for c in mod.get('cases',[]) if c['group']=='RMP'];assert len(cases)==1008
 assert {c['name'] for c in cases}==expected.keys();rows=[]
 for c in cases:
  im,steps=expected[c['name']];cw=int.from_bytes(im[:2],'little');sw=int.from_bytes(im[2:4],'little')
  assert len(im)==94 and c['memory_le']==im.hex().upper() and c['cw']==f'{cw:04X}'
  assert cw&255==255 and not sw&0x8080 and not sw&63 and not c['timing'] and c['capture']==0 and c['stack80']==[]
  assert 1<=steps<=522 and c['code']==['dd26','@mem_in+0','b9'+steps.to_bytes(2,'little').hex(),'9b','d9 f8','e2 fb']
  b=bytes.fromhex(c['compiled_code_le']);assert len(b)==12 and b[:2]==bytes.fromhex('dd26') and b[4:]==bytes.fromhex('b9')+steps.to_bytes(2,'little')+bytes.fromhex('9bd9f8e2fb')
  rows.append(dict(id=c['id'],name=c['name'],iterations=steps,context_sha256=sha(im),compiled_code_sha256=sha(b)))
 return rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build result required')
 raw=a.manifest.read_bytes();m=json.loads(raw);rows=verify(m);controls=['missing','iteration-count','loop-target','WAIT','CW','TOP','tag','payload']
 for name in controls:
  bad=copy.deepcopy(m);cs=next(mod['cases'] for mod in bad['modules'] if mod['tag'].startswith('RMP'));c=cs[0]
  if name=='missing':cs.pop()
  elif name in ['iteration-count','loop-target','WAIT']:
   b=bytearray.fromhex(c['compiled_code_le']);b[{'iteration-count':5,'loop-target':11,'WAIT':7}[name]]^=1;c['compiled_code_le']=b.hex()
  elif name=='CW':c['cw']='037F'
  else:
   b=bytearray.fromhex(c['memory_le']);b[{'TOP':3,'tag':4,'payload':14}[name]]^=8 if name=='TOP' else 1;c['memory_le']=b.hex().upper()
  try:verify(bad)
  except (AssertionError,KeyError):pass
  else:raise AssertionError('undetected '+name)
 sources=['tools/plan_remainder_partial_observations.py','verification/remainder_partial_observations.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','verification/probe_suite_cases.py','tools/build_8087_suite.py','diagnostics/suite_runner.asm']
 d=dict(schema='palim8087-FPREM-partial-native-plan-v1',passed=True,suite_id=m['suite_id'],manifest_sha256=sha(raw),cases=rows,corruptions_rejected=controls,
  source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False,numerical_oracle=False,
  native_verdict='INCONCLUSIVE',qualification='1008 raw known-context inputs; fixed CX count1..522 and LOOP to WAIT before each FPREM, all masks/IEM. No expected result/flags/C2 embedded. Counter bounds instruction count, not a failed physical BUSY line. Actual compiled transport verified separately.')
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=1008,controls=8)))
if __name__=='__main__':main()
