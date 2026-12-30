# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify CPU bus observations, queue tracking and first-word seeded integration."""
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
    tracker_rows=[]
    for opcode in range(0xd8,0xe0):
        for modrm in range(256):
            mode=modrm>>6;rm=modrm&7
            displacement=0 if mode==3 else 2 if mode==2 or (mode==0 and rm==6) else 1 if mode==1 else 0
            ip=addresses[modrm%32];operand=addresses[(modrm+opcode)%32];seed=rng.randrange(1<<16)
            row=opcode;row=(row<<8)|modrm;row=(row<<20)|ip;row=(row<<20)|operand;row=(row<<16)|seed;row=(row<<2)|displacement
            tracker_rows.append(row)
    tracker_file=out/'tracker.hex';tracker_file.write_text(''.join(f'{v:020x}\n' for v in tracker_rows),encoding='ascii')
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/cpu_tracker_tb.sv','sim/cpu_tracking_slice_tb.sv','verification/context_reference.py','tools/check_cpu_tracking.py']
    mutations={
        'ignore-instruction-boundary':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','SCAN: if(queue_status==1 || prefix)',"SCAN: if(1'b1)"),
        'wrong-queue-flush-code':('cpu_tracker','rtl/palim8087_cpu_tracker.sv',"queue_status==2'b10","queue_status==2'b11"),
        'drop-executed-on-flush':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','if(flush)begin state_next=SCAN;','if(flush)begin pending_next=0;state_next=SCAN;'),
        'retain-annulled-prefetch':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','if(flush)begin head<=0;tail<=0;count<=0;end','if(flush)begin head<=head;tail<=tail;count<=count;end'),
        'wrong-instruction-address':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','instruction_next=byte_address;',"instruction_next=byte_address+20'd1;"),
        'wrong-operand-address':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','operand_next=read_address;',"operand_next=read_address+20'd1;"),
        'wrong-split-assembly':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','seed_next[15:8]=read_first;','seed_next[7:0]=read_first;'),
        'ignore-displacement-consumption':('cpu_tracker','rtl/palim8087_cpu_tracker.sv','state_next==ADDRESS && tail_next==0 && seed_count_next==2','state_next==ADDRESS && seed_count_next==2'),
        'live-T1-address':('cpu_tracker','rtl/palim8087_cpu_bus_capture.sv','observed_address=address;','observed_address=bus_address;'),
        'capture-other-bus-owner':('cpu_tracker','rtl/palim8087_cpu_bus_capture.sv','if(cycle_start && cpu_bus_owned)','if(cycle_start)'),
        'reread-CPU-first-word':('cpu_tracking_slice','rtl/palim8087_cpu_first_word.sv','wire hit=!client_write && (low_hit || high_hit);',"wire hit=1'b0;"),
        'swap-seed-bytes':('cpu_tracking_slice','rtl/palim8087_cpu_first_word.sv','low_hit ? word_data[7:0] : word_data[15:8]','low_hit ? word_data[15:8] : word_data[7:0]'),
        'wrong-pointer-source':('cpu_tracking_slice','rtl/palim8087_cpu_tracking_slice.sv','.request_instruction_address(command_instruction_address)','.request_instruction_address(command_operand_address)')}
    snapshots=out/'source'
    for s in sources:
        target=snapshots/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes())
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];baselines={}
    suites={'cpu_tracker':['+vectors='+str(tracker_file)],
        'cpu_tracking_slice':['+vectors='+str(fixture),'+physical='+str(physical_file)]}
    jobs=[(name+'-'+str(mode),name,mode,None) for name in suites for mode in [0,1]]
    jobs += [(name,row[0],0,row[1:]) for name,row in mutations.items()]
    for name,suite,mode,change in jobs:
        image=out/(name+'.vvp');rtl=[snapshots/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(snapshots/path).read_text(encoding='utf-8');assert text.count(old)==1,(name,text.count(old))
            mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[mutated if p==snapshots/path else p for p in rtl]
        command=[str(compiler),'-g2012','-Wall','-s',suite+'_tb','-P'+suite+'_tb.MODE_8088='+str(mode),'-o',str(image),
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
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,suite=suite,mode_8088=bool(mode),exit_code=run.returncode,expected_rejection=change is not None,log_sha256=hashlib.sha256(log).hexdigest()))
    verilator=a.verilator_bin.resolve()/('verilator_bin.exe' if os.name=='nt' else 'verilator')
    env['PATH']=os.pathsep.join([str(p.resolve()) for p in a.runtime_bin]+[env['PATH']])
    vroot=verilator.parent.parent/'share/verilator'
    if vroot.is_dir():env['VERILATOR_ROOT']=str(vroot)
    command=[str(verilator),'--lint-only','-Wall','--top-module','palim8087_cpu_tracking_slice','-GCPU_8088=1',
        *[str(snapshots/s) for s in sources if s.startswith('rtl/')]]
    lint=subprocess.run(command,capture_output=True,env=env,timeout=120);log=lint.stdout+lint.stderr
    (out/'8088-lint.log').write_bytes(log);assert lint.returncode==0,log.decode(errors='replace')
    result=dict(schema='palim8087-cpu-tracking-v1',passed=True,tracker_fixtures=len(tracker_rows),baselines=baselines,mutants_rejected=len(mutations),steps=steps,
        parameterized_8088_lint=dict(exit_code=lint.returncode,log_sha256=hashlib.sha256(log).hexdigest(),command=command),
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime,verilator]},
        fixtures_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [fixture,physical_file,tracker_file]},
        qualification='Qualified synchronous T1/completion observations and QS event contract, not raw pin phase/electrical validation. Fixed host-width configuration; automatic BHE host detection and physical bus master remain pending. First CPU operand word consumed once.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines=baselines,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
