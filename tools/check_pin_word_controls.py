# SPDX-License-Identifier: GPL-3.0-or-later
"""Target first-word defects only at arithmetic operands, preserving setup loads."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--baseline',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 out=a.output.resolve();base=a.baseline.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists() or not base.is_relative_to(ROOT/'build'):p.error('baseline and new output below own build required')
 d=json.loads((base/'result.json').read_bytes());assert d['passed'] and d['schema']=='palim8087-pin-numeric-special-v1'
 good=[r for r in d['steps'] if not r['expected_rejection']];assert len(good)==8 and all(r['scenarios']==960 for r in good)
 out.mkdir(parents=True);sources=dict(d['source_git_lf_sha256']);sources['tools/check_pin_word_controls.py']=sha(Path(__file__).read_bytes().replace(b'\r\n',b'\n'))
 for s,h in sources.items():
  raw=(ROOT/s).read_bytes().replace(b'\r\n',b'\n');assert sha(raw)==h,('current',s)
  if s in d['source_git_lf_sha256']:assert sha((base/'source'/s).read_bytes())==h,('baseline',s)
  target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
 for row in good:
  folder=base/row['name'];assert sha((folder/'bench.sv').read_bytes())==row['bench_sha256']
  assert sha((folder/'run.log').read_bytes())==row['log_sha256']
 for s,h in d['fixture_sha256'].items():assert sha((base/s).read_bytes())==h
 suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
 assert all(sha(f.read_bytes())==d['tools_sha256'][f.name] for f in [iv,vvp])
 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
 rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];target='rtl/palim8087_cpu_first_word.sv';original=(out/'source'/target).read_text()
 variants=[('arithmetic-reread',"remaining<=command_seed ? 2'b11 : 2'b00;","remaining<=command_seed && command_address!=20'h40000 && command_address!=20'hfffff ? 2'b11 : 2'b00;"),
  ('arithmetic-corrupt-capture','word_data<=command_word;',"word_data<=command_address==20'h40000 || command_address==20'hfffff ? ~command_word : command_word;")]
 # The positive reference bench has public wave instrumentation only. Remove
 # precisely that line for bounded negative runs; functional assertions match.
 template=(base/'legacy8-m0-READY0/bench.sv').read_text();line=next(l for l in template.splitlines() if l.startswith('$dumpfile('));assert template.count(line)==1
 bench=template.replace(line+'\n','');assert bench==(ROOT/'sim/pin_slice_tb.sv').read_text().replace('\r\n','\n')
 steps=[]
 for name,old,new in variants:
  assert original.count(old)==1
  for mode in [0,1]:
   folder=out/(name+'-m'+str(mode));folder.mkdir();changed=folder/Path(target).name;changed.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
   driver=folder/'bench.sv';driver.write_text(bench,encoding='utf-8',newline='\n');binary=folder/'sim.vvp'
   command=[str(iv),'-g2012','-s','pin_slice_tb','-Ppin_slice_tb.NUMERIC_SPECIAL_ONLY=1','-Ppin_slice_tb.FREE_RUNNING_CLOCK=1',f'-Ppin_slice_tb.MODE_8088={mode}','-o',str(binary),*[str(changed if f==out/'source'/target else f) for f in rtl],str(driver)]
   c=subprocess.run(command,capture_output=True,env=env,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0
   run=subprocess.run([str(vvp),str(binary),'+vectors='+str(base/'vectors.hex'),'+special='+str(base/'special.hex'),'+count=960'],capture_output=True,env=env,timeout=120);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
   text=raw.decode(errors='replace');assert run.returncode!=0 and 'FATAL:' in text and 'watchdog' not in text and 'timeout' not in text
   failure=next(l for l in text.splitlines() if 'FATAL:' in l);match=re.search(r'command (\d+) mode (\d+) cycles (\d+)',failure);assert match and int(match[1])>=4 and int(match[1])%4==0 and int(match[2])==mode,failure
   index=int(match[1])//4-1;packed=int((base/'special.hex').read_text().splitlines()[index],16);opcode=packed>>204&255
   length=8 if opcode==0xdc else 2 if opcode==0xde else 4
   expected=length-2 if mode else (length-2)//2+int(index%2==1 and length>2)
   actual=int(match[3]);assert actual>expected if name=='arithmetic-reread' else actual==expected
   if name=='arithmetic-reread':assert 'packing per admitted segment' in failure or 'numeric result cannot precede final physical T4 end' in failure,failure
   else:assert 'physical numeric payload limb' in failure or 'physical numeric source-D' in failure,failure
   row=dict(name=folder.name,mode=mode,exit_code=run.returncode,expected_rejection=True,failure=failure,first_failing_command=int(match[1]),actual_arithmetic_cycles=actual,expected_arithmetic_cycles=expected,setup_loads_completed=True,log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr),mutant_sha256=sha(changed.read_bytes()),bench_sha256=sha(driver.read_bytes()))
   assert binary.resolve().is_relative_to(out);binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-pin-word-controls-v1',passed=True,base_commit='f86bac221bdb677e86aee67759e606da89bb262f',positive_receipt_raw_sha256=sha((base/'result.json').read_bytes()),positive_configurations_reused=8,positive_cases_reused=7680,
  baseline_build=base.relative_to(ROOT).as_posix(),source_git_lf_sha256=sources,fixtures_sha256=d['fixture_sha256'],tools_sha256=d['tools_sha256'],steps=steps,mutants_rejected=4,RTL_changed=False,hardware_executed=False,
  qualification='Two deliberately defective cache behaviors targeted only at arithmetic addresses40000/FFFFF, both widths. Setup FLDtemp and FLDCW succeed. Corrupt cached data must be detected by numerical result or flags, not cycle count. Exact prior eight positive benches/source/fixture/tool/run logs rebound; no positive rerun or native claim. Public VCD instrumentation alone removed from the unchanged functional bench for negative runs.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
