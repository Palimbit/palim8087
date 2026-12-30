# SPDX-License-Identifier: GPL-3.0-or-later
"""Allow only previously unsupported exact dominant-unnormal arithmetic expansions."""
import argparse,hashlib,json,subprocess,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='9e27656f00e4fc5c92a0fd006a92e49e754161f0';sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 sys.path.insert(0,str(ROOT/'verification'));import arithmetic_reference as current
 from unnormal_add_reference import primitive_vectors as legacy
 from unnormal_dominant_reference import primitive_vectors,selected
 git=['git','-c','safe.directory='+ROOT.as_posix()];blob=subprocess.check_output(git+['show',BASE+':verification/arithmetic_reference.py']);old=types.ModuleType('prior_arithmetic');exec(compile(blob,'prior_arithmetic','exec'),old.__dict__)
 assert list(old.vectors())==list(current.vectors())
 for args in current.vectors():assert old.evaluate(*args)==current.evaluate(*args)
 result={}
 for name,values in [('ordinary',current.packed_vectors()),('prior-unnormal',legacy()),('new-dominant',primitive_vectors())]:
  total=changed=0
  for row in values:
   v=row>>90;masks=v&63;v>>=6;rc=v&3;v>>=2;pc=v&3;v>>=2;b=v&((1<<80)-1);v>>=80;a=v&((1<<80)-1);op=v>>80
   before=old.evaluate(op,a,b,pc,rc,masks);after=current.evaluate(op,a,b,pc,rc,masks);total+=1
   if before==after:continue
   assert before[3] and not after[3] and after==selected(op,a,b,pc) and after[2:]==(0,0,0),(name,total,before,after)
   changed+=1
  result[name]=dict(inputs=total,newly_supported=changed)
 assert result['ordinary']['newly_supported']==0 and result['new-dominant']['newly_supported']>0
 sources=['tools/audit_unnormal_dominant_delta.py','verification/arithmetic_reference.py','verification/unnormal_dominant_reference.py','verification/unnormal_dominant_observations.py','verification/unnormal_add_reference.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py']
 d=dict(passed=True,schema='palim8087-unnormal-dominant-delta-v1',base_commit=BASE,prior_reference_sha256=sha(blob),domains=result,all_old_supported_outputs_identical=True,ordinary_input_tuples_identical=True,only_delta='unsupported -> exact raw-PC-grid dominant-unnormal add/sub in normal mathematical range, no J carry or ties',source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},hardware_executed=False)
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,domains=result)))
if __name__=='__main__':main()
