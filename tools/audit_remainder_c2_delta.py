# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare exact prior/current own FPREM models; allow documented C2 and bounded partial-profile expansion."""
import argparse,hashlib,importlib.util,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='9b09979bbec805f9cb97e0d8da57b32f1780c833';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 prior=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':verification/remainder_reference.py'],cwd=ROOT)
 sys.path.insert(0,str(ROOT/'verification'));import remainder_reference as current
 namespace={'__name__':'prior_remainder_reference'};exec(compile(prior,'prior-remainder-reference','exec'),namespace)
 old_inputs=list(namespace['inputs']());new_inputs=list(current.inputs());assert old_inputs==new_inputs;count=0;partial_count=0;denormal_count=0
 for args in old_inputs:
  values=(*args,1,1) if len(args)==7 else args;old=namespace['evaluate'](*values);new=current.evaluate(*values)
  if old==new:continue
  a,b,ta,tb,previous,valid,um,dm,im=values
  if old[3] and not new[3]:
   if ta==2 and a>>64&32767==0 and not a>>63&1 and tb==0 and 0<b>>64&32767<32767 and b>>63&1:
    from remainder_denormal_reference import selected
    assert new==selected(a,b,previous,valid,um,dm)
    denormal_count+=1;continue
   from remainder_partial_reference import result
   data,tag,flags,cc,cm,cycles=result(a,b,um)
   assert new==(data,tag,flags,0,cc,cm,cycles) and cm==4
   partial_count+=1;continue
  assert old==(0xffffc000000000000000,2,1,0,0,0,0) and new==(old[0],2,1,0,0,4,0)
  assert ta!=3 and tb!=3
  inf=lambda v:(v&((1<<79)-1))==0x7fff8000000000000000
  denormal=((b>>64)&32767)==0 and (b&((1<<64)-1))!=0
  unnormal=0<((b>>64)&32767)<32767 and not b&(1<<63)
  assert inf(a) or denormal or unnormal
  count+=1
 assert count>0
 sources=['tools/audit_remainder_c2_delta.py','verification/remainder_reference.py','verification/load_reference.py','verification/remainder_partial_reference.py','verification/remainder_denormal_reference.py','verification/context_reference.py','verification/scale_nan_remainder_c2_reference.py']
 d=dict(schema='palim8087-remainder-c2-delta-v2',passed=True,base_commit=BASE,input_count=len(old_inputs),input_tuples_identical=True,changed_outputs=count,partial_expansions=partial_count,denormal_expansions=denormal_count,only_delta='I indefinite condition_mask0 -> C2 zero; prior unsupported -> bounded scaled-modulus partial profile or canonical D/normal response',prior_reference_sha256=sha(prior),source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False)
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,inputs=len(old_inputs),changed=count,partial=partial_count)))
if __name__=='__main__':main()
