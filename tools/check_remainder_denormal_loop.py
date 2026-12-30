# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen-source FPREM partial reduction regression and negatives."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='fddeb93cf1d6744938516c44df485efe4b2c733a';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
 sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','sim/remainder_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/remainder_partial_reference.py','verification/context_reference.py','verification/remainder_reference.py','verification/load_reference.py','tools/check_remainder_denormal_loop.py','verification/remainder_denormal_loop_reference.py','verification/remainder_denormal_reference.py','verification/rounding_reference.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from remainder_denormal_loop_reference import vectors
 rows=list(vectors());fixture=out/'loops.hex';fixture.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n');fixtures={'partial':(fixture,len(rows))}
 bench=(out/'source/sim/special_pair_tb.sv').read_text()
 changes=[('reg [868:0] cases[0:65535];','reg [869:0] cases[0:65535];\n    reg chain_start;'),
  ('{image,pair_opcode,pair_result,expected_code,expected_flags,expected_write,pair_reads,pair_cc,pair_cm}=cases[i];','{chain_start,image,pair_opcode,pair_result,expected_code,expected_flags,expected_write,pair_reads,pair_cc,pair_cm}=cases[i];'),
  ('restore_image();old_cw=control_word;','if(chain_start)restore_image();old_cw=control_word;'),
  ('expected_tags[2*old_top+:2]=2;',"expected_tags[2*old_top+:2]=pair_result[78:0]==0 ? 2'd1 : pair_result[78:64]==0 || pair_result[78:64]==15'h7fff ? 2'd2 : 2'd0;"),
  ("expected_sw=(expected_sw&~expected_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&expected_mask);","expected_sw=(expected_sw&~(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask))|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask));"),
  ('if(timeout>100)$fatal(1,"stack result timeout")','if(timeout>240)$fatal(1,"loop result timeout")')]
 for old,new in changes:assert bench.count(old)==1,old;bench=bench.replace(old,new)
 start=bench.index('        // Both new result paths:');end=bench.index('        $display(',start);bench=bench[:start]+bench[end:]
 driver=out/'loop_context_tb.sv';driver.write_text(bench,encoding='utf-8',newline='\n')
 S='rtl/palim8087_numeric_slice.sv';R='rtl/palim8087_remainder.sv'
 mutations=[
 ('omit-D-continuation','partial',R,'a_canonical_denormal=a_denormal && !saved_a[63];',"a_canonical_denormal=1'b0;"),
 ('lose-raw-partial-history','partial',R,"response_condition<={quotient_low[1],1'b1,quotient_low[0],quotient_low[2]};",'response_condition<=4;'),
 ('certify-unknown-history','partial',R,'response_condition_mask<=4;\n                    end else','response_condition_mask<=15;\n                    end else')]
 jobs=[('current-loop','partial',None),('prior-loop','partial','prior')]+[(n,d,(f,o,v)) for n,d,f,o,v in mutations]

 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,domain,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];changed=[]
  if change:
   if change=='prior':
    for target in [S,R]:
     blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT);dest=folder/Path(target).name;dest.write_bytes(blob);rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(blob))
   else:
    target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));dest=folder/Path(target).name;dest.write_bytes(text.replace(old,new).encode());rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(dest.read_bytes()))
  top='remainder_tb' if domain=='kernel' else 'special_pair_tb';bench_path=out/'source/sim/remainder_tb.sv' if domain=='kernel' else driver
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s',top,'-o',str(binary),*map(str,rtl),str(bench_path)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  fixture,count=fixtures[domain];run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(count)],env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,domain=domain,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr),derived_source_sha256=changed)
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(x for x in raw.decode(errors='replace').splitlines() if 'FATAL' in x)
  else:
   match=re.search(rb'PASS (?:special pair|remainder): (\d+) checks, (\d+) (?:cases|vectors)',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row.update(checks=int(match[1]),cases=int(match[2]));assert row['cases']==count
  binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-remainder-denormal-loop-v1',passed=True,base_commit=BASE,steps=steps,mutations_rejected=len(mutations),whole_operation_chains=252,derived_bench_sha256=sha(driver.read_bytes()),source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p,n in fixtures.values()},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='252 retained-state instruction chains through tiny/U and subsequent canonical D. Initial FRSTOR only. Exact rational remainder before the qualified final D exit, and independent final representation/rounding policy. Each partial result and raw/known CC checked before the next instruction. Gaps64..32765, signs and PC/RC/IC; CPU timing not claimed. Existing excluded quotient patterns remain excluded. Exact prior and D-continuation/raw/known history faults rejected. No hardware/FPGA qualification.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
