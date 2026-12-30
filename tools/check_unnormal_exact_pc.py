# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify exact PC24/53 unnormal/zero copies and their sequence/byte publication."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='b09802dc55104167f78a4028d643493f2a26a825';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
 sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
 sources+=['sim/arithmetic_tb.sv','sim/unnormal_add_slice_tb.sv','sim/numeric_memory_tb.sv','verification/unnormal_exact_pc_reference.py','verification/arithmetic_reference.py','verification/unnormal_add_reference.py','verification/load_reference.py','verification/context_reference.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/arithmetic-encodings.json','tools/check_unnormal_exact_pc.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path[:0]=[str(out/'source/verification')]
 from unnormal_exact_pc_reference import primitive_vectors,slice_vectors,memory_vectors
 from context_reference import fixtures
 rows={'unit':list(primitive_vectors()),'slice':list(slice_vectors()),'bytes':list(memory_vectors())};assert [len(rows[k]) for k in ['unit','slice','bytes']]==[85824,13824,9408]
 for k,v in rows.items():(out/(k+'.hex')).write_text(''.join(f'{x:080x}\n' for x in v),encoding='ascii',newline='\n')
 contexts=fixtures();selected=[contexts[t*32+g*4] for t in range(8) for g in range(4)]
 for name,values,width in [('vectors',[int.from_bytes(x,'little') for x,_ in selected],188),('physical',[int.from_bytes(x,'little') for _,x in selected],160),('bases',[0]*32,5)]:
  (out/(name+'.hex')).write_text(''.join(f'{x:0{width}x}\n' for x in values),encoding='ascii',newline='\n')
 path='rtl/palim8087_arithmetic.sv'
 mutations=[('PC24-misses-half-bit','unit',path,'zero_copy_significand[39:0]==0','zero_copy_significand[38:0]==0'),('PC53-misses-half-bit','unit',path,'zero_copy_significand[10:0]==0','zero_copy_significand[9:0]==0'),
 ('bypass-PC53-exactness','unit',path,"precision_mode==2'd3 || reduced_exact_zero_precision","precision_mode!=2'd0 || reduced_exact_zero_precision"),
 ('admit-tiny','unit',path,'a_unnormal && a_exponent>=1 && b_zero','a_unnormal && b_zero'),
 ('normalize-copy','unit',path,'response_data<=a_unnormal ? operand_a_raw : {b_sign,operand_b_raw[78:0]};','response_data<=a_unnormal ? {operand_a_raw[79],a_exponent[14:0],a_significand} : {b_sign,b_exponent[14:0],b_significand};'),
 ('lose-subtraction-sign','unit',path,'response_data<=a_unnormal ? operand_a_raw : {b_sign,operand_b_raw[78:0]};','response_data<=a_unnormal ? operand_a_raw : operand_b_raw;'),
 ('invent-P','unit',path,'pending<=1;response_tag<=0;','pending<=1;response_tag<=0;response_exceptions<=32;'),
 ('lose-source-D','bytes','rtl/palim8087_numeric_slice.sv','completion_exceptions<=arithmetic_completed_exceptions;','completion_exceptions<=arithmetic_exceptions;'),
 ('live-base','bytes','rtl/palim8087_numeric_memory_slice.sv','.request_address(base)','.request_address(request_operand_address)'),
 ('ignore-read-error','bytes','rtl/palim8087_operand_memory_transfer.sv','if(word_error)begin response_error<=1;',"if(1'b0)begin response_error<=1;"),
 ('lose-cancel','bytes','rtl/palim8087_numeric_memory_slice.sv','.initialize(reset_transport),.step_enable(step_enable)','.initialize(initialize),.step_enable(step_enable)')]
 jobs=[('unit','unit',None),('slice','slice',None),('bytes','bytes',None),('prior-unit','unit','prior')]+[(n,k,(p,o,v)) for n,k,p,o,v in mutations]
 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,kind,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
  if change:
   if change=='prior':target=path;blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT)
   else:
    target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
   altered=folder/Path(target).name;altered.write_bytes(blob);rtl=[altered if f==out/'source'/target else f for f in rtl]
  top={'unit':'arithmetic_tb','slice':'unnormal_add_slice_tb','bytes':'numeric_memory_tb'}[kind];params=[]
  if kind=='slice':params=['-Punnormal_add_slice_tb.UNNORMAL_ZERO=1']
  if kind=='bytes':params=['-Pnumeric_memory_tb.UNNORMAL_SPECIAL_ONLY=1','-Pnumeric_memory_tb.EXACT_ZERO_PC_ONLY=1']
  binary=folder/'sim.vvp';command=[str(iv),'-g2012','-s',top,*params,'-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
  compiled=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
  command=[str(vvp),str(binary),'+count='+str(len(rows[kind]))]
  if kind=='bytes':command += ['+special='+str(out/'bytes.hex'),*[f'+{n}={out/(n+".hex")}' for n in ['vectors','physical','bases']]]
  else:command += ['+vectors='+str(out/(kind+'.hex'))]
  run=subprocess.run(command,env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,kind=kind,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw))
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(l for l in raw.decode(errors='replace').splitlines() if 'FATAL' in l)
  else:
   match=re.search(rb'PASS [a-z ]+: (\d+) checks',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row['checks']=int(match[1]);row['cases']=len(rows[kind])
   if kind=='bytes':assert b'18 faults, 22 cancellations' in raw
  steps.append(row);assert binary.resolve().is_relative_to(out);binary.unlink();print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-unnormal-exact-pc-v1',passed=True,base_commit=BASE,steps=steps,mutants_rejected=len(mutations),exact_prior_unit_rejected=True,
  source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},
  hardware_executed=False,qualification='Own rational-grid exact PC24/53 unnormal+/-true-zero, normal mathematical range only. Raw normalization/sign/80-bit payload retained, no rounded/inexact or tiny rules inferred. Current old-PC64 policy must reject newly exact cases; negative half-bit guards, source-D, packet error/cancel and publication checks. No original chip or clock answers.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
