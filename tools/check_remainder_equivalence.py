# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare captured FPREM RTL with its frozen pre-change project kernel."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
BASE='b08592f437dfd24e7c53d8d53a697eaa97c4f5e5'
sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();fixtures=a.fixtures.resolve()
 if not is_build_output(out,ROOT) or out.exists():p.error('new dedicated output required')
 receipt=json.loads((fixtures/'result.json').read_text());assert receipt['passed'];rows=receipt['vectors'];assert sha((fixtures/'remainder.hex').read_bytes())==receipt['vector_sha256']
 for name,h in receipt['sources_sha256'].items():
  if name.startswith(('rtl/','verification/','sim/')):assert sha((ROOT/name).read_bytes())==h,name
 out.mkdir(parents=True);sources=['rtl/palim8087_remainder.sv','sim/remainder_tb.sv','tools/check_remainder_equivalence.py','tools/build_storage.py']
 for name in sources:
  q=out/'source'/name;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/name).read_bytes())
 baseline=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':rtl/palim8087_remainder.sv'],cwd=ROOT)
 (out/'baseline-original.sv').write_bytes(baseline);text=baseline.decode();assert text.count('module palim8087_remainder (')==1;(out/'baseline-renamed.sv').write_text(text.replace('module palim8087_remainder (','module palim8087_remainder_before ('),encoding='utf-8')
 bench=(out/'source/sim/remainder_tb.sv').read_text()
 declarations="""    wire old_ready,old_valid,old_working,old_unsupported;
    wire [79:0] old_data;wire [1:0] old_tag;wire [3:0] old_condition,old_condition_mask;
    wire [5:0] old_exceptions;wire [7:0] old_cycles;
    palim8087_remainder_before baseline_dut(
      .clk(clk),.initialize(initialize),.step_enable(step_enable),.request_valid(request_valid),.request_ready(old_ready),
      .request_a(request_a),.request_b(request_b),.request_tag_a(request_tag_a),.request_tag_b(request_tag_b),
      .request_condition(request_condition),.request_condition_mask(request_condition_mask),
      .request_underflow_mask(request_underflow_mask),.request_denormal_mask(request_denormal_mask),
      .response_ready(response_ready),.response_valid(old_valid),.response_data(old_data),.response_tag(old_tag),
      .response_condition(old_condition),.response_condition_mask(old_condition_mask),.response_exceptions(old_exceptions),
      .response_unsupported(old_unsupported),.response_cycles(old_cycles),.working(old_working));
"""
 assert bench.count('    task tick;')==1;bench=bench.replace('    task tick;',declarations+'    task tick;')
 needle='            require(response_cycles==expected_cycles'
 at=bench.index(needle);extra="""            require(old_valid && !old_working,"baseline completion held until candidate");
            require({response_data,response_tag,response_exceptions,response_unsupported,response_condition,response_condition_mask}===
              {old_data,old_tag,old_exceptions,old_unsupported,old_condition,old_condition_mask},"all response bits match frozen baseline");
            require(int'(response_cycles)==int'(old_cycles)+2,"exactly two additional enabled service edges");
""";bench=bench[:at]+extra+bench[at:]
 bench=bench.replace('require(request_ready,"acceptance")','require(request_ready && old_ready,"both versions accept the same inputs")')
 bench=bench.replace('require(!working && !response_valid,"initialize cancels remainder")','require(!working && !response_valid && !old_working && !old_valid,"initialize cancels both kernels")')
 driver=out/'paired_tb.sv';driver.write_text(bench,encoding='utf-8')
 suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix);env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
 binary=out/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','remainder_tb','-Premainder_tb.PREPARATION_EDGES=2','-o',str(binary),str(out/'source/rtl/palim8087_remainder.sv'),str(out/'baseline-renamed.sv'),str(driver)],env=env,capture_output=True,timeout=120);(out/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(out/'compile.log')
 q=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixtures/'remainder.hex'),'+count='+str(rows)],env=env,capture_output=True,timeout=300);raw=q.stdout+q.stderr;(out/'run.log').write_bytes(raw);m=re.search(rb'PASS remainder: (\d+) checks, (\d+) vectors',raw);assert q.returncode==0 and m,raw.decode(errors='replace');binary.unlink()
 result=dict(passed=True,kind='paired-project-RTL-regression-not-formal-chip-equivalence',baseline_commit=BASE,baseline_original_sha256=sha(baseline),baseline_renamed_sha256=sha((out/'baseline-renamed.sv').read_bytes()),source_sha256={n:sha((out/'source'/n).read_bytes()) for n in sources},fixture_sha256=sha((fixtures/'remainder.hex').read_bytes()),fixture_receipt_sha256=sha((fixtures/'result.json').read_bytes()),vectors=int(m[2]),checks=int(m[1]),exact_enabled_edge_delta=2,all_response_bits_equal=True,tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},compile_log_sha256=sha((out/'compile.log').read_bytes()),run_log_sha256=sha(raw),paired_driver_sha256=sha(driver.read_bytes()),hardware_executed=False,original_timing_qualified=False)
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(dict(passed=True,vectors=result['vectors'],checks=result['checks'],extra_edges=2)),flush=True)
if __name__=='__main__':main()
