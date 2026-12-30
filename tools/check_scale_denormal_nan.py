# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen-source bounded FSCALE denormal/NaN regression and negatives."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='0af4913f621de8f7812facac524cb7069dde87ed';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
 sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/scale_denormal_nan_reference.py','verification/context_reference.py','tools/check_scale_denormal_nan.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from scale_denormal_nan_reference import vectors
 fixtures={}
 for domain,gen in [('denormal-nan',vectors)]:
  rows=list(gen());path=out/(domain+'.hex');path.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n');fixtures[domain]=(path,len(rows))
 # Reuse the frozen complete-context driver, specializing only its four
 # historical cancellation recipes into six D/NaN before/after-I cases.
 bench=(out/'source/sim/special_pair_tb.sv').read_text()
 changes=[('pair_number<4','pair_number<6'),
  ("pair_opcode=pair_number<2 ? 16'hd9fd : 16'hd9f8;","pair_opcode=16'hd9fd;"),
  ("cw=pair_number[0] ? 16'h03fe : 16'h03ff;","cw=pair_number%3==0 ? 16'h03ff : pair_number%3==1 ? 16'h03fd : 16'h03fe;"),
  ("image[47:32]=16'h8000;","image[47:32]=16'h8002;"),
  ("image[112+:80]=pair_number<2 ? 80'h7fffc000000000000123 : 80'h7fff8000000000000000;",
   "image[112+:80]=pair_number<3 ? 80'h7fffc000000000000123 : 80'h00007fffffffffffffff;\n            image[192+:80]=pair_number<3 ? 80'h00007fffffffffffffff : 80'h7fffc000000000000123;"),
  ("if(!pair_number[0])begin","if(pair_number%3==0)begin")]
 for old,new in changes:assert bench.count(old)==1,old;bench=bench.replace(old,new)
 driver=out/'denormal_nan_tb.sv';driver.write_text(bench,encoding='utf-8',newline='\n')
 S='rtl/palim8087_numeric_slice.sv';R='rtl/palim8087_remainder.sv'
 mutations=[
 ('omit-D-priority','denormal-nan',S,'if(!saved_masks[1])begin',"if(1'b0)begin"),
 ('lose-D-after-mask','denormal-nan',S,'completion_exceptions<=3;','completion_exceptions<=1;'),
 ('lose-I-after-D','denormal-nan',S,'completion_exceptions<=3;','completion_exceptions<=2;'),
 ('invent-I-before-D','denormal-nan',S,'completion_exceptions<=2;completion_code<=2;commit_payload<=0;state<=METADATA;','completion_exceptions<=3;completion_code<=2;commit_payload<=0;state<=METADATA;'),
 ('drop-NaN-D-orientation','denormal-nan',S,'|| (scale_a_nan && scale_b_denormal)',"|| 1'b0"),
 ('drop-D-NaN-orientation','denormal-nan',S,'(scale_a_denormal && scale_b_nan)',"1'b0"),
 ('admit-J1-exp0','denormal-nan',S,'operand_a[78:63]==0','operand_a[78:64]==0'),
 ('lose-NaN-payload','denormal-nan',S,'(scale_nan_denormal_selected || scale_nan_selected) ? scale_nan_data',"(scale_nan_denormal_selected || scale_nan_selected) ? 80'hffffc000000000000000")]

 jobs=[('current-denormal-nan','denormal-nan',None),('prior-denormal-nan','denormal-nan','prior')]+[(n,d,(f,o,v)) for n,d,f,o,v in mutations]
 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,domain,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];changed=[]
  if change:
   if change=='prior':
    for target in [S,R]:
     blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT);dest=folder/Path(target).name;dest.write_bytes(blob);rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(blob))
   else:
    target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));dest=folder/Path(target).name;dest.write_bytes(text.replace(old,new).encode());rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(dest.read_bytes()))
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','special_pair_tb','-o',str(binary),*map(str,rtl),str(driver)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  fixture,count=fixtures[domain];run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(count)],env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,domain=domain,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr),derived_source_sha256=changed)
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(x for x in raw.decode(errors='replace').splitlines() if 'FATAL' in x)
  else:
   match=re.search(rb'PASS special pair: (\d+) checks, (\d+) cases',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row.update(checks=int(match[1]),cases=int(match[2]));assert row['cases']==count
  binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-scale-denormal-nan-v1',passed=True,base_commit=BASE,steps=steps,mutations_rejected=len(mutations),denormal_nan_cancellations=6,derived_bench_sha256=sha(driver.read_bytes()),exact_prior_RTL_rejected=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p,n in fixtures.values()},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='Own behavioral D/NaN table: Intel1981 S69/S73/S80 responses and original-chip research ordering, not an independent chip oracle. Only canonical coherent D/NaN pairs. All8 payloads, CC, flags/IEM, replies before metadata, pauses and six D/NaN cancellations (both operand orders, partial write, before D or I). Exact prior and eight mutations fail. No physical or native timing claim.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
