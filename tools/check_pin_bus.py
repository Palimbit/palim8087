# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify sampled pins, three-pulse arbitration and word-accurate physical cycles."""
import argparse,hashlib,json,os,random,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--verilator-bin',type=Path,required=True);p.add_argument('--runtime-bin',type=Path,action='append',default=[]);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    suffix='.exe' if os.name=='nt' else ''
    compiler=a.iverilog_bin.resolve()/('iverilog'+suffix);runtime=a.iverilog_bin.resolve()/('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file()
    import sys
    sys.path.insert(0,str(ROOT/'verification'))
    from context_reference import fixtures as context_fixtures
    rng=random.Random(0x8087c047)
    all_cases=context_fixtures();selected=[all_cases[top*32+tag*4] for top in range(8) for tag in range(4)]
    addresses=[0,1,0xffff,0x10000,0x7ffff,0xffffa,0xffffe,0xfffff]+[rng.randrange(1<<20) for _ in range(24)]
    fixture=out/'vectors.hex';fixture.write_text(''.join(f'{int.from_bytes(image,"little"):0188x}\n' for image,_ in selected),encoding='ascii')
    physical_file=out/'physical.hex';physical_file.write_text(''.join(f'{int.from_bytes(data,"little"):0160x}\n' for _,data in selected),encoding='ascii')
    bases_file=out/'bases.hex';bases_file.write_text(''.join(f'{a:05x}\n' for a in addresses),encoding='ascii')
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/rqgt_tb.sv','sim/pin_word_tb.sv','sim/pin_slice_tb.sv','sim/pin_turnaround_tb.sv','sim/pin_prepare_tb.sv','sim/pin_write_prepare_tb.sv','sim/context_write_prepare_tb.sv','sim/header_check_tb.sv','verification/context_reference.py','tools/check_pin_bus.py']
    mutations={
        'no-grant-guard':('rqgt','rtl/palim8087_rqgt.sv','state<=forwarded ? FWD1 : GUARD;','state<=forwarded ? FWD1 : SELF;'),
        'release-during-cycle':('rqgt','rtl/palim8087_rqgt.sv','SELF:if(bus_safe)',"SELF:if(1'b1)"),
        'lost-downstream-relay':('rqgt','rtl/palim8087_rqgt.sv','forwarded<=other_pending;',"forwarded<=1'b0;"),
        'byte-only-aligned-word':('pin_word','rtl/palim8087_pin_word_master.sv','split<=CPU_8088 || request_address[0];',"split<=1'b1;"),
        'ignore-ready':('pin_word','rtl/palim8087_pin_word_master.sv','T3,TW:if(ready_sample)',"T3,TW:if(1'b1)"),
        'wrong-high-lane':('pin_word','rtl/palim8087_pin_word_master.sv',"upper_byte ? {transfer_byte,8'd0}","upper_byte ? {8'd0,transfer_byte}"),
        'float-8088-address':('pin_word','rtl/palim8087_pin_word_master.sv',"CPU_8088 ? 16'hff00 : 16'd0","CPU_8088 ? 16'h0000 : 16'd0"),
        'early-write-ack':('pin_word','rtl/palim8087_pin_word_bridge.sv','state==WRITE_ACK || completing_write','state==WRITE_ACK || state==WRITE_HIGH || completing_write'),
        'unclocked-busy-irq':('pin_slice','rtl/palim8087_pin_slice.sv','else if(cpu_rise)begin busy<=core_busy;', 'else begin busy<=core_busy;'),
        'live-T1-address':('pin_slice','rtl/palim8087_cpu_pin_sampler.sv','address<={a_status,ad};',"address<=20'd0;"),
        'early-release-pulse':('pin_turnaround','rtl/palim8087_rqgt.sv','else if(!need_bus)state<=RELEASE_DELAY;','else if(!need_bus)state<=RELEASE;'),
        'ignore-pending-handoff':('pin_turnaround','rtl/palim8087_rqgt.sv','&& !other_pending && rq1_n',"&& 1'b1"),
        'split-idle-clock':('pin_turnaround','rtl/palim8087_pin_word_master.sv','state<=T1;ready_sample<=0;next_armed<=0;next_word<=0;','state<=WAIT_BUS;ready_sample<=0;next_armed<=0;next_word<=0;'),
        'cancel-announced-split':('pin_turnaround','rtl/palim8087_pin_word_master.sv','if(next_armed)begin','if(next_armed && !cancel && !aborting)begin'),
        'metadata-delays-release':('pin_slice','rtl/palim8087_pin_slice.sv','(need_bus || master_working) && !physical_last_cycle','need_bus || master_working'),
        'reply-before-T4-end':('pin_word','rtl/palim8087_pin_word_master.sv','state==T4 && cpu_fall && (!split || second)','state==T4 && (!split || second)'),
        'lost-last-word-tag':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','assign memory_last_word=transfer_bytes!=0',"assign memory_last_word=1'b0 && transfer_bytes!=0"),
        'read-before-header-admission':('pin_slice','rtl/palim8087_numeric_memory_slice.sv',"&& !(saved_context && accepted_bytes==7'd12)","&& 1'b1"),
        'overwrite-held-read-cache':('pin_prepare','rtl/palim8087_pin_word_bridge.sv','if(terminal_complete)started<=0;','if(terminal_complete)started<=0; if(response_valid && !write_mode)data<=response_data;'),
        'lost-prepared-terminal-tag':('pin_prepare','rtl/palim8087_pin_word_bridge.sv','assign prepare_last=write_mode ? write_next_last : read_next_last;',"assign prepare_last=1'b0;"),
        'terminal-lease-waits-for-cache':('pin_prepare','rtl/palim8087_pin_word_bridge.sv','if(terminal_complete)started<=0;',"if(1'b0 && terminal_complete)started<=0;"),
        'prepared-read-ignores-handoff':('pin_prepare','rtl/palim8087_pin_word_master.sv','cpu_rise && continue_granted && response_ready','cpu_rise && response_ready'),
        'early-prepared-write-data':('pin_write_prepare','rtl/palim8087_pin_word_master.sv','prepared_data<=prepare_data;','prepared_data<=prepare_data;data<=prepare_data;'),
        'lost-prepared-write-data':('pin_write_prepare','rtl/palim8087_pin_word_master.sv','data<=prepared_data;',"data<=16'd0;"),
        'lost-write-adoption':('pin_write_prepare','rtl/palim8087_pin_word_bridge.sv','state<=adopted_write || (word_valid && word_ready) ? WAIT_WORD : ISSUE;','state<=(word_valid && word_ready) ? WAIT_WORD : ISSUE;'),
        'preview-advances-context':('context_write_prepare','rtl/palim8087_context_transfer.sv','if(look_request && register_request_ready)look_inflight<=1;','if(look_request && register_request_ready)begin look_inflight<=1;word_index<=word_index+1;end'),
        'lose-pending-second-rebase':('context_write_prepare','rtl/palim8087_context_transfer.sv','if((look_inflight && look_second) || (look_request && register_request_ready && second_look))look_second<=0;',"if(1'b0)look_second<=0;"),
        'lose-coincident-second-reply':('context_write_prepare','rtl/palim8087_context_transfer.sv','if(look_inflight && look_second && register_response_valid)begin',"if(1'b0)begin"),
        'early-local-preview-error':('context_write_prepare','rtl/palim8087_context_transfer.sv','else begin look_valid<=1;look_error<=register_response_error;','else begin look_valid<=1;look_error<=register_response_error;response_error<=register_response_error;'),
        'lost-buffered-preview-error':('context_write_prepare','rtl/palim8087_context_transfer.sv','if(look_valid ? look_error : register_response_error)',"if(1'b0)"),
        'sample-before-final-T4':('pin_slice','rtl/palim8087_pin_word_master.sv','state==T4 && (!split || second);','(state==T3 || state==T4) && (!split || second);'),
        'live-header-bus-data':('pin_slice','rtl/palim8087_pin_word_master.sv','assign read_sample_data=response_data;','assign read_sample_data=ad_in;'),
        'header-misses-status-bit6':('header_check','rtl/palim8087_context_header_check.sv','&& !status_word[6]',"&& 1'b1"),
        'header-misses-final-reserved':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','.reserved_bits({preview_environment[107:96],preview_environment[75]})',".reserved_bits({12'd0,preview_environment[75]})"),
        'swapped-acknowledged-header-bytes':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','header_prefix[8*accepted_bytes[3:0] +: 8]',"header_prefix[8*(accepted_bytes[3:0]^4'd1) +: 8]"),
        'lost-rejected-end-marker':('pin_slice','rtl/palim8087_pin_slice.sv','wire physical_last_cycle=last_cycle || rejected_last_cycle;','wire physical_last_cycle=last_cycle;'),
        'lost-reject-marker-on-pause':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','assign memory_header_rejected=PREPARE_HEADER','assign memory_header_rejected=step_enable && PREPARE_HEADER'),
        'accept-valid-header-as-terminal':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','header_reject_result<=!preview_supported;', "header_reject_result<=1'b1;"),
        'reject-without-registered-check':('pin_slice','rtl/palim8087_numeric_memory_slice.sv','header_checked && header_reject_result;', 'header_candidate && !preview_supported;'),
        'partial-header-as-terminal':('pin_slice','rtl/palim8087_numeric_memory_slice.sv',"assign memory_header_rejected=PREPARE_HEADER && !initialize && !candidate_init && !memory_faulted &&\n        saved_context && transfer_bytes==7'd94 && accepted_bytes==7'd12 && header_checked && header_reject_result;", 'assign memory_header_rejected=memory_preview_valid && !preview_supported;')}
    snapshots=out/'source'
    for s in sources:
        target=snapshots/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes())
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];baselines={};rejected_header_returns={}
    suites={'rqgt':[], 'pin_turnaround':[], 'pin_prepare':[], 'pin_write_prepare':[], 'context_write_prepare':[], 'header_check':[], 'pin_word':[], 'pin_slice':['+vectors='+str(fixture)]}
    jobs=[(name+'-'+str(mode),name,mode,None) for name in suites for mode in ([0] if name in ('rqgt','pin_turnaround','context_write_prepare','header_check') else [0,1])]
    jobs += [(name,row[0],1 if name=='float-8088-address' else 0,row[1:]) for name,row in mutations.items()]
    for name,suite,mode,change in jobs:
        image=out/(name+'.vvp');rtl=[snapshots/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(snapshots/path).read_text(encoding='utf-8');assert text.count(old)==1,(name,text.count(old))
            mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[mutated if p==snapshots/path else p for p in rtl]
        command=[str(compiler),'-g2012','-Wall','-s',suite+'_tb',*(['-P'+suite+'_tb.MODE_8088='+str(mode)] if suite not in ('rqgt','pin_turnaround','context_write_prepare','header_check') else []),'-o',str(image),
            *[str(p) for p in rtl],str(snapshots/('sim/'+suite+'_tb.sv'))]
        compile=subprocess.run(command,capture_output=True,env=env,timeout=120)
        (out/(name+'-compile.log')).write_bytes(compile.stdout+compile.stderr);assert compile.returncode==0,compile.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image),*suites[suite]],capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(out/(name+'.log')).write_bytes(log)
        match=re.search(rb'PASS [A-Za-z ]+: (\d+) checks',run.stdout)
        if change is None:
            assert run.returncode==0 and match,log.decode(errors='replace');baselines[name]=dict(checks=int(match[1]))
            commands=re.search(rb'(\d+) commands',run.stdout)
            if commands:baselines[name]['commands']=int(commands[1])
            if suite=='pin_slice':
                rows=re.findall(rb'REJECT_RETURN header=(\d+) clocks_after_t4=(\d+)',log)
                assert len(rows)==17,'missing exceptional-return measurement'
                rejected_header_returns[str(mode)]=[dict(header=int(header),clocks_after_t4=int(clocks)) for header,clocks in rows]
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,suite=suite,mode_8088=bool(mode),exit_code=run.returncode,expected_rejection=change is not None,log_sha256=hashlib.sha256(log).hexdigest()))
    verilator=a.verilator_bin.resolve()/('verilator_bin.exe' if os.name=='nt' else 'verilator')
    env['PATH']=os.pathsep.join([str(p.resolve()) for p in a.runtime_bin]+[env['PATH']])
    vroot=verilator.parent.parent/'share/verilator'
    if vroot.is_dir():env['VERILATOR_ROOT']=str(vroot)
    command=[str(verilator),'--lint-only','-Wall','--top-module','palim8087_pin_slice','-GCPU_8088=1',
        *[str(snapshots/s) for s in sources if s.startswith('rtl/')]]
    lint=subprocess.run(command,capture_output=True,env=env,timeout=120);log=lint.stdout+lint.stderr
    (out/'8088-lint.log').write_bytes(log);assert lint.returncode==0,log.decode(errors='replace')
    result=dict(schema='palim8087-pin-bus-v1',passed=True,baselines=baselines,mutants_rejected=len(mutations),steps=steps,
        rejected_header_returns=rejected_header_returns,
        parameterized_8088_lint=dict(exit_code=lint.returncode,log_sha256=hashlib.sha256(log).hexdigest(),command=command),
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime,verilator]},
        fixtures_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [fixture,physical_file]},
        qualification='Synchronous digital rise/fall pin timing profile, fixed8086/8088 configurations. Pad voltages/CDC/native timing, host detection and original instruction latency remain unqualified. Low write-byte ack stages data; only final high-byte ack means physical word completion.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines=baselines,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
