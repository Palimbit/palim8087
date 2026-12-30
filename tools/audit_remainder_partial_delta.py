# SPDX-License-Identifier: GPL-3.0-or-later
"""Require all previously supported FPREM answers and all old input tuples unchanged."""
import argparse,hashlib,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='267f2a5021f8fcccc5bfdf4f4ad4b7b810b4ae19';sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build result required')
 sys.path.insert(0,str(ROOT/'verification'));import remainder_reference as current
 from remainder_partial_reference import result
 prior=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':verification/remainder_reference.py'],cwd=ROOT);old={'__name__':'prior_remainder'};exec(compile(prior,'prior_remainder','exec'),old)
 before=list(old['inputs']());after=list(current.inputs());assert before==after;changed=[];retained=0
 for i,args in enumerate(before):
  values=(*args,1,1) if len(args)==7 else args;x=old['evaluate'](*values);y=current.evaluate(*values)
  if x==y:retained+=1;continue
  assert x[3] and not y[3],'previous supported output changed'
  aa,bb,ta,tb,previous,valid,um,dm,im=values
  if ta==2 and aa>>64&32767==0 and not aa>>63&1 and tb==0 and 0<bb>>64&32767<32767 and bb>>63&1:
   from remainder_denormal_reference import selected
   data,tag,flags,unsupported,cc,cm,cycles=selected(aa,bb,previous,valid,um,dm)
   assert y==(data,tag,flags,unsupported,cc,cm,cycles)
   changed.append(i);continue
  data,tag,flags,cc,cm,cycles=result(aa,bb,um);assert ta==tb==0 and y==(data,tag,flags,0,cc,cm,cycles) and cm==4
  changed.append(i)
 assert changed
 sources=['tools/audit_remainder_partial_delta.py','verification/remainder_reference.py','verification/remainder_partial_reference.py','verification/remainder_denormal_reference.py','verification/load_reference.py','verification/context_reference.py','verification/scale_nan_remainder_c2_reference.py']
 d=dict(schema='palim8087-remainder-partial-delta-v1',passed=True,base_commit=BASE,input_tuples_identical=len(before),old_supported_outputs_unchanged=True,identical_outputs=retained,changed_indices=changed,only_delta='previously unsupported normalizable dividend/normal modulus gap>=64 -> selected exact partial63 profile or documented canonical D/normal response',prior_reference_sha256=sha(prior),source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False)
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,inputs=len(before),expanded=len(changed))))
if __name__=='__main__':main()
