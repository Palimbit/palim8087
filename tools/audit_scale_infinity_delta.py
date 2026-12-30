# SPDX-License-Identifier: GPL-3.0-or-later
"""Require unchanged primitive FSCALE corpus and only bounded NaN slice expansion."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='24bc087cebcf8c2ea62b3948a3cde58897ba91ef';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 sys.path.insert(0,str(ROOT/'verification'));import scale_reference as current
 prior=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':verification/scale_reference.py'],cwd=ROOT);old={'__name__':'prior_scale'};exec(compile(prior,'prior_scale','exec'),old)
 oldunit=list(old['packed_vectors']());newunit=list(current.packed_vectors());assert oldunit==newunit
 before=list(old['packed_slice_vectors']());after=list(current.packed_slice_vectors());assert len(before)==len(after);changed=[]
 for i,(a,b) in enumerate(zip(before,after)):
  if a==b:continue
  assert a>>89==b>>89 and a&1 and not b&1 and (b>>7&3)==2
  x=b>>173;y=b>>93&((1<<80)-1);result=b>>9&((1<<80)-1)
  selected=current.canonical_nan_result(x,y);infinity=current.canonical_infinity_result(x,y);dn=current.canonical_denormal_nan_result(x,y)
  assert ((result==selected and (b>>1&63)==1) if selected is not None else (result,b>>1&63)==(dn if dn is not None else infinity))
  changed.append(i)
 assert changed
 sources=['tools/audit_scale_infinity_delta.py','verification/scale_reference.py','verification/load_reference.py']
 d=dict(schema='palim8087-scale-infinity-delta-v2',passed=True,base_commit=BASE,primitive_vectors_identical=len(oldunit),slice_inputs_identical=len(before),changed_slice_indices=changed,only_delta='unsupported -> bounded canonical NaN/infinity or masked-D canonical NaN response, exact payload/flags',prior_reference_sha256=sha(prior),source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False)
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,primitive=len(oldunit),changed=len(changed))))
if __name__=='__main__':main()
