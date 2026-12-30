# SPDX-License-Identifier: GPL-3.0-or-later
"""Dense mixed-operation regression, cancellation at each new path state and same-edge handoff."""
import argparse,hashlib,json,os,re,subprocess,sys,types
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='0a72e44a2fccc551c7aeaf303795f78476092b14';LEGACY='9e27656f00e4fc5c92a0fd006a92e49e754161f0';sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);sources=['rtl/palim8087_arithmetic.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/arithmetic_tb.sv','tools/check_unnormal_dominant_stress.py','verification/unnormal_dominant_stress_reference.py','verification/unnormal_dominant_reference.py','verification/unnormal_dominant_observations.py','verification/arithmetic_reference.py','verification/unnormal_add_reference.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  q=out/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from unnormal_dominant_stress_reference import vectors
 blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',LEGACY+':verification/arithmetic_reference.py'],cwd=ROOT);(out/'legacy_reference.py').write_bytes(blob);old=types.ModuleType('legacy_normal_oracle');exec(compile(blob,'legacy_reference','exec'),old.__dict__)
 stats={};rows=list(vectors(old.evaluate,stats));fixture=out/'stress.hex';fixture.write_text(''.join(f'{v:072x}\n' for v in rows),encoding='ascii',newline='\n')
 bench=(out/'source/sim/arithmetic_tb.sv').read_text();marker='    initial begin'
 tasks="""    integer cancel_phase,wait_state,watchdog;
    task recover_normal;
        begin
            request_operation=0;request_a=80'h3fff8000000000000000;request_b=request_a;
            request_precision=3;request_rounding=0;request_masks=63;request_valid=1;response_ready=0;
            expected_data=80'h40008000000000000000;expected_tag=0;expected_flags=0;expected_unsupported=0;expected_increased=0;
            #1;require(request_ready,"normal recovery acceptance");tick();request_valid=0;elapsed=0;
            while(!response_valid)begin tick();elapsed=elapsed+1;if(elapsed>240)$fatal(1,"recovery timeout");end
            check_result();response_ready=1;tick();response_ready=0;
        end
    endtask
    task start_new_path;
        begin
            request_operation=1;request_a=80'h3fff4000000000000001;request_b=80'h3ffe8000000000000000;
            request_precision=3;request_rounding=0;request_masks=63;request_valid=1;response_ready=0;
            #1;require(request_ready,"new path acceptance");tick();request_valid=0;
        end
    endtask
"""
 assert bench.count(marker)==1;bench=bench.replace(marker,tasks+marker)
 marker='        // Cancel each different execution path and a held completion.'
 extra="""        for(cancel_phase=0;cancel_phase<10;cancel_phase=cancel_phase+1)begin
            case(cancel_phase)
                0:wait_state=dut.ALIGN;1:wait_state=dut.ADD;2:wait_state=dut.NORMALIZE;
                3:wait_state=dut.RANGE_CHECK;4:wait_state=dut.ROUND;5:wait_state=dut.UNNORMAL_RESTORE;
                6:wait_state=dut.PREPARE_CLASSIFY;7:wait_state=dut.PREPARE_NORMALIZE;
                8:wait_state=dut.PREPARE_SELECT;default:wait_state=dut.PREPARE_SETUP;
            endcase
            start_new_path();watchdog=0;
            while(dut.state!=wait_state)begin tick();watchdog=watchdog+1;if(watchdog>240)$fatal(1,"new-state timeout");end
            require(working && !response_valid,"cancel observes requested new state");
            initialize=1;request_valid=1;tick();initialize=0;request_valid=0;
            require(!working && !response_valid,"new state cancelled");
            repeat(200)begin tick();require(!response_valid,"no late new-path completion");end
            recover_normal();
        end
        // Hold each new preparation stage while live request fields change.
        for(cancel_phase=0;cancel_phase<4;cancel_phase=cancel_phase+1)begin
            case(cancel_phase)
                0:wait_state=dut.PREPARE_CLASSIFY;1:wait_state=dut.PREPARE_NORMALIZE;
                2:wait_state=dut.PREPARE_SELECT;default:wait_state=dut.PREPARE_SETUP;
            endcase
            start_new_path();elapsed=0;
            while(dut.state!=wait_state)begin tick();elapsed=elapsed+1;if(elapsed>240)$fatal(1,"prepare pause timeout");end
            request_operation=2;request_a=0;request_b=0;request_precision=1;request_rounding=3;request_masks=0;
            step_enable=0;
            repeat(4)begin tick();require(working && !response_valid && !request_ready,"prepare pause has no publication");end
            step_enable=1;
            while(!response_valid)begin tick();elapsed=elapsed+1;if(elapsed>240)$fatal(1,"prepare resume timeout");end
            expected_data=80'h3fff0000000000000001;expected_tag=0;expected_flags=0;expected_unsupported=0;expected_increased=0;
            check_result();response_ready=1;tick();response_ready=0;
        end
        start_new_path();watchdog=0;
        while(!response_valid)begin tick();watchdog=watchdog+1;if(watchdog>240)$fatal(1,"held new response timeout");end
        require(response_data===80'h3fff0000000000000001 && response_tag==0 && !response_unsupported && !response_exceptions,"new held result exact");
        step_enable=0;repeat(3)begin tick();require(response_valid,"new result held");end
        initialize=1;tick();initialize=0;step_enable=1;require(!response_valid,"new held completion cancelled");recover_normal();
        // Consume the new result and accept a normal multiply on the same edge.
        start_new_path();while(!response_valid)tick();
        request_operation=2;request_a=80'h3fff8000000000000000;request_b=request_a;request_precision=3;request_rounding=0;request_masks=63;
        response_ready=1;request_valid=1;#1;require(request_ready && response_valid,"same-edge old response and next request");tick();request_valid=0;response_ready=0;elapsed=0;
        require(working && !response_valid,"same-edge successor isolated");
        while(!response_valid)begin tick();elapsed=elapsed+1;if(elapsed>240)$fatal(1,"handoff timeout");end
        expected_data=80'h3fff8000000000000000;expected_tag=0;expected_flags=0;expected_unsupported=0;expected_increased=0;check_result();
        response_ready=1;tick();response_ready=0;
"""
 assert bench.count(marker)==1;bench=bench.replace(marker,extra+marker);driver=out/'stress_tb.sv';driver.write_text(bench,encoding='utf-8',newline='\n')
 suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix);env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
 mutations=[('stale-mode','preserve_unnormal<=unnormal_dominant_add;','if(unnormal_dominant_add)preserve_unnormal<=1;'),('lose-restore-tail','raw_restore_exact && raw_precision_exact','raw_precision_exact'),('wrong-dominant','dominant_raw_exponent<=a_larger ? operand_a_raw[78:64] : operand_b_raw[78:64];','dominant_raw_exponent<=operand_a_raw[78:64];'),('live-leading','a_leading<=leading_zeros(operand_a_raw[63:0]);','a_leading<=leading_zeros(request_a[63:0]);'),('live-normalization','a_significand<=operand_a_raw[63:0]<<a_leading;','a_significand<=request_a[63:0]<<a_leading;'),('live-operation','wire b_sign=operand_b_raw[79] ^ (operation_mode==1);','wire b_sign=operand_b_raw[79] ^ (request_operation==1);')]
 steps=[]
 for name,change in [('current',None)]+[(n,(o,v)) for n,o,v in mutations]:
  folder=out/name;folder.mkdir();rtl=out/'source/rtl/palim8087_arithmetic.sv'
  if change:
   text=rtl.read_text();before,after=change;assert text.count(before)==1;rtl=folder/'palim8087_arithmetic.sv';rtl.write_text(text.replace(before,after),encoding='utf-8',newline='\n')
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','arithmetic_tb','-o',str(binary),str(rtl),str(out/'source/rtl/palim8087_round.sv'),str(out/'source/rtl/palim8087_round_port.sv'),str(driver)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))],env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw);row=dict(name=name,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr))
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(l for l in raw.decode(errors='replace').splitlines() if 'FATAL:' in l)
  else:
   match=re.search(rb'PASS arithmetic: (\d+) checks, (\d+) vectors',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row.update(checks=int(match[1]),cases=int(match[2]));assert row['cases']==49152
  binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 d=dict(passed=True,schema='palim8087-unnormal-dominant-stress-v1',base_commit=BASE,legacy_normal_oracle_commit=LEGACY,legacy_normal_oracle_sha256=sha(blob),statistics=stats,steps=steps,new_path_state_cancellations=10,new_path_held_completion_cancellations=1,same_edge_new_to_normal_handoffs=1,mutants_rejected=len(mutations),preparation_pauses=4,derived_bench_sha256=sha(driver.read_bytes()),fixtures_sha256={fixture.name:sha(fixture.read_bytes())},source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},tools_sha256={q.name:sha(q.read_bytes()) for q in [iv,vvp]},hardware_executed=False,numerical_oracle='Own exact Fraction for new raw-grid domain; frozen prior project model for interleaved old paths',qualification='Deterministic dense fractions/carries/cancellation and exponent/PC/RC/mask variation; six request types interleaved without INIT, poisoned live inputs, pauses/held responses. Directed new ALIGN/ADD/NORMALIZE/RANGE/ROUND/RESTORE and held-completion INIT cancellation with normal recovery; same-edge successor acceptance. Not chip timing, hardware or FPGA fit.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
