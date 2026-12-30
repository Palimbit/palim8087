# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe historical Intel E8087 FPREM; distinguish software evidence from chip results."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'verification')]
from run_e8087_reference import load_reference,Machine,fp,word
from context_reference import pack_environment
from remainder_partial_reference import inputs,result
from load_reference import decode_extended,power_two,encode_normal
sha=lambda b:hashlib.sha256(b).hexdigest()

def observe(reference,a,b,cw,prior,steps=1):
 m=Machine(reference,budget=6000000);m.put(0x100,a.to_bytes(10,'little'));m.put(0x120,b.to_bytes(10,'little'))
 sw=(6<<11)|((prior&8)<<11)|((prior&7)<<8)
 m.put(0x1a0,pack_environment(cw,sw,0x0fff,0,0,0))
 body=fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)+fp(0xd9,0x26,0x1a0)+fp(0xd9,0x36,0x1c0)
 body+=fp(0xd9,0xf8)*steps
 body+=fp(0xd9,0x36,0x160)+fp(0xdb,0x3e,0x180)+fp(0xdb,0x3e,0x190)
 run=m.run(body);before=m.get(0x1c0,14);env=m.get(0x160,14)
 assert int.from_bytes(before[:2],'little')==cw and int.from_bytes(before[2:4],'little')==sw and int.from_bytes(before[4:6],'little')==0x0fff
 assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(m.get(0x190,10),'little')==b
 return dict(a=f'{a:020X}',b=f'{b:020X}',cw=f'{cw:04X}',previous_cc=prior,steps=steps,
  result=f'{int.from_bytes(m.get(0x180,10),"little"):020X}',sw=f'{int.from_bytes(env[2:4],"little"):04X}',tags=f'{int.from_bytes(env[4:6],"little"):04X}',**run)

def encode_exact(v,sign):
 if not v:return sign<<79
 if abs(v)>=power_two(-16382):return encode_normal(v)
 units=abs(v)/power_two(-16445);assert units.denominator==1
 return (sign<<79)|int(units)

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build folder required')
 out.mkdir(parents=True)
 sources=['tools/check_e8087_remainder.py','tools/run_e8087_reference.py','tools/audit_e8087_objects.py','tools/link_omf16.py','tools/inspect_omf16.py','verification/remainder_partial_reference.py','verification/remainder_reference.py','verification/load_reference.py','verification/context_reference.py']
 for name in sources:
  q=out/'source'/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
 reference=load_reference();raw_inputs=list(inputs());selected=[(i,x) for i,x in enumerate(raw_inputs) if i%29==0 and x[2] and x[0]>>63&1]
 observations=[];candidates=set(range(32,65));U_disagreements=[];normal_matches=0;tiny_observations=0
 for number,(index,(aa,bb,um)) in enumerate(selected):
  cw=0xff|([0,2,3][number%3]<<8)|((number//3%4)<<10)|((number//12%2)<<12)
  profiles=[cw] if number>=12 else [0xff|(pc<<8)|(rc<<10)|(cw&0x1000) for pc in [0,2,3] for rc in range(4)]
  for cw in profiles:
   row=observe(reference,aa,bb,cw,number%16);want,tag,flags,cc,cm,cycles=result(aa,bb)
   sw=int(row['sw'],16);actual_cc=((sw>>14&1)<<3)|(sw>>8&7)
   assert sw&0x3800==0x3000,(row,'TOP')
   if flags:
    tiny_observations+=1
    if (int(row['result'],16),actual_cc,int(row['tags'],16)>>12&3,sw&63)!=(want,cc,tag,flags):
     U_disagreements.append(dict(case=len(observations),observed_result=row['result'],selected_result=f'{want:020X}',observed_flags=sw&63,selected_flags=flags,observed_CC=actual_cc,selected_CC=cc,verdict='INCONCLUSIVE for original chip'))
   else:
    assert int(row['result'],16)==want and actual_cc==cc and (int(row['tags'],16)>>12&3)==tag and sw&63==0,(row,f'{want:020X}',cc,tag)
    normal_matches+=1
    av,bv=decode_extended(aa),abs(decode_extended(bb));gap=(aa>>64&32767)-(bb>>64&32767)
    matching=[]
    for n in range(32,65):
     scaled=bv*power_two(gap-n);rem=abs(av)-(abs(av)//scaled)*scaled
     if encode_exact(-rem if av<0 else rem,aa>>79)==want:matching.append(n)
    candidates.intersection_update(matching)
   row['input_index']=index;observations.append(row)
  if number%32==0:print(json.dumps(dict(software_cases=len(observations),common_step_candidates=sorted(candidates))),flush=True)
 assert candidates=={63},sorted(candidates)
 # Nonzero quotient coefficients and exact-zero partials have C2 set alike.
 zero_rows=[]
 for gap in [64,65,127,1024,32765]:
  for sign in range(2):
   aa=((1+gap)<<64)|(1<<63)|(sign<<79);bb=(1<<64)|(1<<63)
   row=observe(reference,aa,bb,0x3ff,15);assert int(row['result'],16)==sign<<79 and int(row['sw'],16)&0x4700==0x400
   zero_rows.append(row)
 artifact=(json.dumps(dict(observations=observations,exact_zero=zero_rows),indent=2)+'\n').encode();(out/'observations.json').write_bytes(artifact)
 d=dict(schema='palim8087-E8087-FPREM-v1',passed=True,software_cases=len(observations),exact_zero_cases=len(zero_rows),common_partial_step_candidates=sorted(candidates),
  normal_results_raw_CC_tags_and_flags_match=True,normal_matches=normal_matches,tiny_observations=tiny_observations,tiny_numerical_or_flag_disagreements=U_disagreements,observations_sha256=sha(artifact),linker=reference[1],
  source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},intake_receipt_sha256=sha((ROOT/'private/e8087/intake.json').read_bytes()),
  unicorn_python_sha256=sha((ROOT/'build/suite-test-deps/unicorn/__init__.py').read_bytes()),hardware_executed=False,native_timing=False,
  qualification='Intel E8087 runtime/interface1.3, original pre-existing scanned hashes enforced; only integer VM execution, no native x87. Inputs/control/stack validated; candidate steps32..64 tested against outputs, not fitted RTL. Published-ROM consultation is additional inferred evidence. Physical8087 remains pending; Tiny numerical/flag differences retained as INCONCLUSIVE for hardware, never used to weaken the exact RTL oracle.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,software_cases=len(observations),step63_only=True,U_disagreements=len(U_disagreements))))
if __name__=='__main__':main()
