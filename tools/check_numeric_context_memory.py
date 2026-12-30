# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify decoded numeric context instructions through the byte memory backend."""
import argparse,hashlib,json,os,random,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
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
    compatibility=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'sim').glob('*tb.sv'))
        if 'palim8087_numeric_slice ' in p.read_text(encoding='utf-8') or 'palim8087_context_slice ' in p.read_text(encoding='utf-8')]
    experimental=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl/experimental').glob('*.sv'))]
    sources+=compatibility+experimental
    sources+=['sim/numeric_context_memory_tb.sv','verification/context_reference.py','tools/check_numeric_context_memory.py']
    mutations={
        'saved-pointer-as-memory-base':('rtl/palim8087_numeric_slice.sv','.context_memory_base(request_operand_address)','.context_memory_base(operand_address)'),
        'live-context-base':('rtl/palim8087_context_memory_transfer.sv',"base+{13'd0,word_index,1'b0}","request_base+{13'd0,word_index,1'b0}"),
        'early-save-ack':('rtl/palim8087_context_memory_transfer.sv','word_valid && !word_error && step_enable','step_enable'),
        'lose-backend-error-code':('rtl/palim8087_numeric_slice.sv',"context_response_rejected ? 2'd1 : 2'd3","context_response_rejected ? 2'd1 : 2'd0"),
        'omit-post-save':('rtl/palim8087_numeric_slice.sv','else if(!saved_context_load) state<=CONTEXT_POST;','else if(!saved_context_load) state<=REPORT;'),
        'omit-pointer-restore':('rtl/palim8087_numeric_slice.sv','.restore_valid(restored_pointer_valid)',".restore_valid(1'b0)"),
        'omit-byte-cancellation':('rtl/palim8087_context_slice.sv','palim8087_context_memory_transfer #(.PREPARE_WRITES(PREPARE_WRITES)) transfer(\n        .next_write_valid(context_next_write_valid),.next_write_data(context_next_write_data),\n        .after_next_write_valid(context_after_next_write_valid),.after_next_write_data(context_after_next_write_data),\n        .clk(clk),.initialize(cancel)', 'palim8087_context_memory_transfer #(.PREPARE_WRITES(PREPARE_WRITES)) transfer(\n        .next_write_valid(context_next_write_valid),.next_write_data(context_next_write_data),\n        .after_next_write_valid(context_after_next_write_valid),.after_next_write_data(context_after_next_write_data),\n        .clk(clk),.initialize(initialize)'),
        'omit-architectural-quarantine':('rtl/palim8087_context_slice.sv','context_faulted<=1;', 'context_faulted<=0;')}
    snapshots=out/'source'
    for s in sources:
        target=snapshots/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes())
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];checks=0
    for name,change in [('baseline',None)]+list(mutations.items()):
        image=out/(name+'.vvp');rtl=[snapshots/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(snapshots/path).read_text(encoding='utf-8');assert text.count(old)==1,(name,text.count(old))
            mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[mutated if p==snapshots/path else p for p in rtl]
        compile=subprocess.run([str(compiler),'-g2012','-Wall','-s','numeric_context_memory_tb','-o',str(image),*[str(p) for p in rtl],str(snapshots/'sim/numeric_context_memory_tb.sv')],capture_output=True,env=env,timeout=120)
        (out/(name+'-compile.log')).write_bytes(compile.stdout+compile.stderr);assert compile.returncode==0,compile.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image),'+vectors='+str(fixture),'+physical='+str(physical_file),'+bases='+str(bases_file)],capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(out/(name+'.log')).write_bytes(log)
        match=re.search(rb'PASS numeric context memory: (\d+) checks, (\d+) context cases',run.stdout)
        if name=='baseline':assert run.returncode==0 and match,log.decode(errors='replace');checks=int(match[1]);cases=int(match[2])
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,exit_code=run.returncode,expected_rejection=name!='baseline',log_sha256=hashlib.sha256(log).hexdigest()))
    compatibility_steps=[]
    for bench in compatibility:
        name=re.search(r'module\s+(\w+)',(snapshots/bench).read_text(encoding='utf-8'))[1]
        binary=out/(name+'-compat.vvp')
        command=[str(compiler),'-g2012','-Wall','-s',name,'-o',str(binary),
            *[str(snapshots/s) for s in sources if s.startswith('rtl/')],str(snapshots/bench)]
        run=subprocess.run(command,capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(out/(name+'-compat.log')).write_bytes(log)
        assert run.returncode==0,log.decode(errors='replace')
        compatibility_steps.append(dict(bench=bench,exit_code=run.returncode,log_sha256=hashlib.sha256(log).hexdigest()))
    result=dict(schema='palim8087-numeric-context-memory-v1',passed=True,fixtures=len(selected),checks=checks,cases=cases,mutants_rejected=len(mutations),steps=steps,compatibility_compiles=compatibility_steps,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime]},
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),physical_fixture_sha256=hashlib.sha256(physical_file.read_bytes()).hexdigest(),bases_fixture_sha256=hashlib.sha256(bases_file.read_bytes()).hexdigest(),native_bus_qualified=False,original_instruction_timing=False,
        qualification='Decoded context instructions through real numeric sequencer, banks and atomic byte backend. Original admission/post-save/pointer policy retained. Numeric operands remain normalized packets; no physical CPU bus or original timing qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,fixtures=len(selected),checks=checks,cases=cases,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
