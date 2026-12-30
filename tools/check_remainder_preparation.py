# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal FPREM preparation capture/pause/cancellation sensitivity checks."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out,ROOT) or out.exists():p.error('new dedicated output required')
 out.mkdir(parents=True);sources=['rtl/palim8087_remainder.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/remainder_preparation_tb.sv','tools/check_remainder_preparation.py','tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes())
 suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix);env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
 mutants=[('live-fraction',"normalized_a[63:0]<={normalized_a[62:0],1'b0}","normalized_a[63:0]<={request_a[62:0],1'b0}"),('lose-U-mask','saved_underflow_mask<=request_underflow_mask;',"saved_underflow_mask<=1'b1;"),('lose-D-mask','saved_denormal_mask<=request_denormal_mask;',"saved_denormal_mask<=1'b1;"),('swap-quotient-CC',"response_condition<={quotient_low[1],1'b0,quotient_low[0],quotient_low[2]}","response_condition<={quotient_low[2],1'b0,quotient_low[0],quotient_low[1]}"),('ignore-pause','else if(step_enable && working)begin','else if(working)begin')]
 steps=[]
 for name,change in [('current',None)]+[(n,(old,new)) for n,old,new in mutants]:
  folder=out/name;folder.mkdir();rtl=out/'source/rtl/palim8087_remainder.sv'
  if change:
   text=rtl.read_text();old,new=change;assert text.count(old)==1;(folder/'mutant.sv').write_text(text.replace(old,new),encoding='utf-8');rtl=folder/'mutant.sv'
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','remainder_preparation_tb','-o',str(binary),str(rtl),str(out/'source/rtl/palim8087_round.sv'),str(out/'source/rtl/palim8087_round_port.sv'),str(out/'source/sim/remainder_preparation_tb.sv')],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  q=subprocess.run([str(vvp),str(binary)],env=env,capture_output=True,timeout=120);raw=q.stdout+q.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,expected_rejection=bool(change),exit_code=q.returncode,run_log_sha256=sha(folder/'run.log'),compile_log_sha256=sha(folder/'compile.log'))
  if change:assert q.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw,raw.decode(errors='replace')
  else:
   m=re.search(rb'PASS FPREM preparation: (\d+) checks, (\d+) requests',raw);assert q.returncode==0 and m,raw.decode(errors='replace');row.update(checks=int(m[1]),requests=int(m[2]))
  steps.append(row);binary.unlink()
 result=dict(passed=True,steps=steps,mutants_rejected=len(mutants),source_sha256={s:sha(out/'source'/s) for s in sources},tools_sha256={p.name:sha(p) for p in [iv,vvp]},literal_profiles=11,preparation_pause_states=2,cancelled_requests=22,recovery_requests=22,hardware_executed=False,original_timing_qualified=False,numerical_oracle='Own literal normal q2 (measured D8087-2 C0-C3), canonical D and unnormal tiny/U, NaN, empty, infinity and signed-zero selected original-policy expectations; independent of current RTL extraction')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result['steps'][0]),flush=True)
if __name__=='__main__':main()
