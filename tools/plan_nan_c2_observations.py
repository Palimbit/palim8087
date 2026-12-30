# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate compiled context inputs, never native numerical answers."""
import argparse,copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sha=lambda b:hashlib.sha256(b).hexdigest()
def verify(m):
 sys.path.insert(0,str(ROOT/'verification'));from nan_c2_observations import observations
 expected={(g,n):(im,op) for g,n,im,op in observations()};assert len(expected)==7680
 cases=[c for mod in m['modules'] for c in mod.get('cases',[]) if c['group'] in ['SNN','RC2']];assert len(cases)==len(expected)
 assert len({(c['group'],c['name']) for c in cases})==len(expected);rows=[]
 for c in cases:
  im,op=expected[c['group'],c['name']];assert c['memory_le']==im.hex().upper() and c['cw']==f'{int.from_bytes(im[:2],"little"):04X}'
  assert int(c['cw'],16)&128 and not c['timing'] and c['capture']==0 and c['stack80']==[]
  assert c['code']==['dd26','@mem_in+0','9b',op]
  code=bytes.fromhex(c['compiled_code_le']);assert len(code)==7 and code[4]==0x9b and code[:2]==bytes.fromhex('dd26') and code[-2:]==bytes.fromhex(op)
  rows.append(dict(id=c['id'],name=c['name'],group=c['group'],compiled_code_sha256=sha(code),context_sha256=sha(im)))
 assert sum(c['group']=='RC2' for c in cases)==4608 and sum(c['group']=='SNN' for c in cases)==3072
 return rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 raw=a.manifest.read_bytes();m=json.loads(raw);rows=verify(m);controls=['missing','wrong-op','CW','TOP','tag','payload','WAIT','IEM']
 for name in controls:
  bad=copy.deepcopy(m);cs=next(mod['cases'] for mod in bad['modules'] if mod['tag'].startswith('RC2'));c=cs[0]
  if name=='missing':cs.pop()
  elif name=='wrong-op':c['compiled_code_le']=c['compiled_code_le'][:-4]+'D9FD'
  elif name=='CW':c['cw']='03FF'
  elif name=='WAIT':c['code'].append('9b')
  else:
   b=bytearray.fromhex(c['memory_le']);offset={'TOP':3,'tag':4,'payload':14,'IEM':0}[name];b[offset]^=8 if name=='TOP' else 128 if name=='IEM' else 1;c['memory_le']=b.hex().upper()
  try:verify(bad)
  except (AssertionError,KeyError):pass
  else:raise AssertionError('undetected '+name)
 sources=['tools/plan_nan_c2_observations.py','verification/nan_c2_observations.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','verification/probe_suite_cases.py','tools/build_8087_suite.py','diagnostics/suite_runner.asm']
 d=dict(schema='palim8087-nan-c2-native-plan-v1',passed=True,suite_id=m['suite_id'],manifest_sha256=sha(raw),cases=rows,corruptions_rejected=controls,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False,native_verdict='INCONCLUSIVE',qualification='Input-only reuse of own context corpus, compiled CW/TOP/tags/payload/opcode inventory. No result/flags/C2 from the specification corpus enters the collector. Excluded NaN ties/D combinations are raw observations only; no native numerical or timing answer.')
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=7680,controls=8)))
if __name__=='__main__':main()
