# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify operand packets, locked arbitration and the complete shared-memory command path."""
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
    def byte_at(addr):return ((addr&255)^((addr>>8)&255)^0xa5)
    packet_rows=[]
    for address in addresses[:24]:
        for length in [2,4,8,10]:
            for write in [0,1]:
                for fault in range(length+1):
                    data=rng.getrandbits(80);expected=sum(byte_at((address+i)&0xfffff)<<(8*i) for i in range(length))
                    row=length;row=(row<<1)|write;row=(row<<20)|address;row=(row<<80)|data;row=(row<<4)|fault;row=(row<<80)|expected
                    packet_rows.append(row)
    for length in set(range(16))-{2,4,8,10}:
        for write in [0,1]:packet_rows.append((length<<185)|(write<<184))
    packet_file=out/'packets.hex';packet_file.write_text(''.join(f'{v:064x}\n' for v in packet_rows),encoding='ascii')
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/operand_memory_transfer_tb.sv','sim/memory_arbiter_tb.sv','sim/numeric_memory_tb.sv',
        'verification/context_reference.py','tools/check_operand_memory.py']
    mutations={
        'packet-live-base':('operand_memory_transfer','rtl/palim8087_operand_memory_transfer.sv',"base+{16'd0,index,1'b0}","request_address+{16'd0,index,1'b0}"),
        'packet-wrong-stride':('operand_memory_transfer','rtl/palim8087_operand_memory_transfer.sv',"base+{16'd0,index,1'b0}","base+{17'd0,index}"),
        'packet-early-completion':('operand_memory_transfer','rtl/palim8087_operand_memory_transfer.sv',"if({index,1'b0}+4'd2==length)","if(1'b1)"),
        'packet-ignore-error':('operand_memory_transfer','rtl/palim8087_operand_memory_transfer.sv','if(word_error)begin response_error<=1;',"if(1'b0)begin response_error<=1;"),
        'arbiter-unlock-on-gap':('memory_arbiter','rtl/palim8087_memory_arbiter.sv','if(!(owner_b ? b_request : a_request))','if(!(owner_b ? b_valid : a_valid))'),
        'arbiter-no-fairness':('memory_arbiter','rtl/palim8087_memory_arbiter.sv','!a_request || prefer_b',"!a_request || 1'b0"),
        'arbiter-leak-ready':('memory_arbiter','rtl/palim8087_memory_arbiter.sv','assign b_ready=selected && owner_b && memory_ready;','assign b_ready=selected && memory_ready;'),
        'live-command-base':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv','.request_address(base)','.request_address(request_operand_address)'),
        'missing-post-store-confirmation':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv',".STORE_COMMIT_RESPONSE(1'b1)",".STORE_COMMIT_RESPONSE(1'b0)"),
        'early-store-ack':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv','state==WRITE_WAIT && saved_store && pkt_valid && !pkt_error','state==WRITE_WAIT && saved_store'),
        'wrong-memory-owner':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv','.a_request(saved_context && state!=IDLE && state!=REPORT)',".a_request(1'b0)"),
        'lost-operand-cancel':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv','.initialize(reset_transport),.step_enable(step_enable)','.initialize(initialize),.step_enable(step_enable)'),
        'lost-packet-quarantine':('numeric_memory','rtl/palim8087_numeric_memory_slice.sv','packet_faulted<=1;state<=REPORT;','packet_faulted<=0;state<=REPORT;')}
    snapshots=out/'source'
    for s in sources:
        target=snapshots/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes())
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];baselines={}
    suites={'operand_memory_transfer':['+vectors='+str(packet_file),'+count='+str(len(packet_rows))],
        'memory_arbiter':[],
        'numeric_memory':['+vectors='+str(fixture),'+physical='+str(physical_file),'+bases='+str(bases_file)]}
    jobs=[(name,name,None) for name in suites]+[(name,row[0],row[1:]) for name,row in mutations.items()]
    for name,suite,change in jobs:
        image=out/(name+'.vvp');rtl=[snapshots/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(snapshots/path).read_text(encoding='utf-8');assert text.count(old)==1,(name,text.count(old))
            mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[mutated if p==snapshots/path else p for p in rtl]
        compile=subprocess.run([str(compiler),'-g2012','-Wall','-s',suite+'_tb','-o',str(image),*[str(p) for p in rtl],str(snapshots/('sim/'+suite+'_tb.sv'))],capture_output=True,env=env,timeout=120)
        (out/(name+'-compile.log')).write_bytes(compile.stdout+compile.stderr);assert compile.returncode==0,compile.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image),*suites[suite]],capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(out/(name+'.log')).write_bytes(log)
        match=re.search(rb'PASS [a-z ]+: (\d+) checks',run.stdout)
        if change is None:
            assert run.returncode==0 and match,log.decode(errors='replace')
            baselines[suite]=dict(checks=int(match[1]))
            commands=re.search(rb'(\d+) commands',run.stdout)
            if commands:baselines[suite]['commands']=int(commands[1])
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,suite=suite,exit_code=run.returncode,expected_rejection=change is not None,log_sha256=hashlib.sha256(log).hexdigest()))
    result=dict(schema='palim8087-operand-memory-v1',passed=True,packet_fixtures=len(packet_rows),baselines=baselines,mutants_rejected=len(mutations),steps=steps,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime]},
        fixtures_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [fixture,physical_file,bases_file,packet_file]},
        qualification='Internal operand assembly and session-locked byte arbitration; original physical CPU bus and timing remain unqualified. Frontend serializes ordinary commands, allowing explicit FNINIT cancellation.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines=baselines,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
