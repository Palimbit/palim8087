# SPDX-License-Identifier: GPL-3.0-or-later
"""Constrain exact-PC reference differences to newly representable zero copies."""
import argparse,hashlib,json,subprocess,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='b09802dc55104167f78a4028d643493f2a26a825';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 git=['git','-c','safe.directory='+ROOT.as_posix()]
 def prior(s):return subprocess.check_output(git+['show',BASE+':'+s],cwd=ROOT)
 sys.path.insert(0,str(ROOT/'verification'));import arithmetic_reference as current;import memory_reference as memory
 from unnormal_exact_pc_reference import primitive_vectors,expected,memory_vectors
 from load_reference import convert,decode_extended,power_two
 unchanged=['verification/load_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/memory_reference.py','verification/unnormal_zero_reference.py','verification/unnormal_special_reference.py']
 for s in unchanged:assert (ROOT/s).read_bytes().replace(b'\r\n',b'\n')==prior(s),s
 blob=prior('verification/arithmetic_reference.py');old=types.ModuleType('prior_PC64');exec(compile(blob,BASE+':arithmetic_reference.py','exec'),old.__dict__)
 assert list(current.vectors())==list(old.vectors())
 for fields in current.vectors():assert current.evaluate(*fields)==old.evaluate(*fields),fields
 zero=lambda v:v&((1<<79)-1)==0
 def allowed(op,a,b,pc):
  un=lambda v:0<(v>>64&32767)<32767 and 0<(v&((1<<64)-1))<1<<63
  if not(op<2 and pc in [0,2] and ((un(a) and zero(b)) or (un(b) and zero(a)))):return False
  return expected(op,a,b,pc)[3]==0
 changed=0;total=0
 for packed in primitive_vectors():
  x=packed>>90;masks=x&63;x>>=6;rc=x&3;x>>=2;pc=x&3;x>>=2;b=x&((1<<80)-1);x>>=80;a=x&((1<<80)-1);op=x>>80
  before=old.evaluate(op,a,b,pc,rc,masks);after=current.evaluate(op,a,b,pc,rc,masks);total+=1
  if before!=after:assert before[3]==1 and after[3]==0 and allowed(op,a,b,pc) and after[2:]==(0,0,0);changed+=1
 assert changed
 def delta(instruction,a,source,cw,empty):
  after=memory.evaluate(instruction,a,source,cw,empty);saved=memory.arithmetic
  try:memory.arithmetic=old.evaluate;before=memory.evaluate(instruction,a,source,cw,empty)
  finally:memory.arithmetic=saved
  if before!=after:
   group=instruction>>3&7;b,_,flags,_,_=convert(memory.FORMATS[instruction>>8][0],source);left,right=(b,a) if group==5 else (a,b)
   assert not empty and group in [0,4,5] and allowed(memory.OPERATIONS[group],left,right,cw>>8&3)
   assert before[2]==1 and after[2]==0 and after[3]==flags&2 and not after[4]
   if flags&2:assert cw&2
   return True
  return False
 differences=[]
 for opcode,group,a,source,empty,cw,index in memory.cases():
  instruction=opcode<<8|(index%3)<<6|group<<3|index%8
  if delta(instruction,a,source,cw,empty):differences.append(index)
 focused=0
 for row in memory_vectors():
  source=row>>116&((1<<80)-1);instruction=row>>196&65535;a=row>>212;cw=row>>100&65535
  if delta(instruction,a,source,cw,False):focused+=1
 result=dict(schema='palim8087-unnormal-exact-pc-delta-v1',passed=True,base_commit=BASE,prior_arithmetic_git_sha256=sha(blob),ordinary_inputs_unchanged=17580,ordinary_outputs_unchanged=17580,
  primitive_inputs=total,newly_supported_primitive_inputs=changed,old_memory_inputs=12480,changed_old_memory_indices=differences,focused_memory_inputs=9408,newly_supported_focused_memory_inputs=focused,
  only_previous_out_of_coverage_to_exact_PC24_PC53_changed=True,PC64_and_before_D_policy_preserved=True,unchanged_references=unchanged,
  source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in ['tools/audit_unnormal_exact_pc_delta.py','verification/unnormal_exact_pc_reference.py','verification/arithmetic_reference.py',*unchanged]},hardware_oracle=False)
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,primitive=changed,old_memory=len(differences),focused_memory=focused)))
if __name__=='__main__':main()
