# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify composed context engine, register RAM and atomic byte transport."""
import argparse,hashlib,json,os,random,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);source=ROOT/'rtl/palim8087_context_memory_transfer.sv'
    suffix='.exe' if os.name=='nt' else ''
    compiler=a.iverilog_bin.resolve()/('iverilog'+suffix);runtime=a.iverilog_bin.resolve()/('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file()
    rng=random.Random(0x80874707)
    addresses=[0,1,0xffff,0x10000,0x7ffff,0xffffa,0xffffe,0xfffff]+[rng.randrange(1<<20) for _ in range(24)]
    fixtures=[];physical=[]
    for i,address in enumerate(addresses):
        words=[rng.randrange(1<<16) for _ in range(7)]
        top=i%8;words[1]=(words[1]&~0x3800)|(top<<11)
        payload=[rng.randrange(1<<16) for _ in range(40)]
        physical.append(sum(w<<(16*j) for j,w in enumerate(payload)))
        words.extend(payload[((top+j//5)%8)*5+j%5] for j in range(40))
        fixtures.append((address<<752)|sum(w<<(16*j) for j,w in enumerate(words)))
    fixture=out/'vectors.hex';fixture.write_text(''.join(f'{v:0193x}\n' for v in fixtures),encoding='ascii')
    physical_file=out/'physical.hex';physical_file.write_text(''.join(f'{v:0160x}\n' for v in physical),encoding='ascii')
    original=source.read_text(encoding='utf-8');mutations={
        'live-base':('base+{13\'d0,word_index,1\'b0}', 'request_base+{13\'d0,word_index,1\'b0}'),
        'wrong-word-stride':("base+{13'd0,word_index,1'b0}","base+{14'd0,word_index}"),
        'early-write-ack':('word_valid && !word_error && step_enable','word_ready && step_enable'),
        'duplicate-word-issue':('session && !inflight &&','session &&'),
        'ignore-memory-fault':('if(word_error)begin memory_faulted<=1;fault_report<=1;end','if(1\'b0)begin memory_faulted<=1;fault_report<=1;end'),
        'release-session-early':('if(start)begin session<=1;','if(start)begin session<=0;'),
        'wrong-direction':('.request_write(!loading)', '.request_write(loading)'),
        'ignore-header-policy':('header_ready && header_supported && context_full', 'header_ready && context_full'),
        'ignore-header-ready':('header_valid && header_ready && header_supported', 'header_valid && header_supported'),
        'environment-reads-payload':('header_supported && context_full', 'header_supported')}
    sources=['rtl/palim8087_context_memory_transfer.sv','rtl/palim8087_context_transfer.sv',
        'rtl/palim8087_memory_word_port.sv','rtl/palim8087_serial_register_file.sv',
        'sim/context_memory_transfer_tb.sv','tools/check_context_memory_transfer.py']
    snapshots=out/'source'
    for s in sources:
        target=snapshots/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes())
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];checks=0
    for name,change in [('baseline',None)]+list(mutations.items()):
        text=original
        if change:
            old,new=change;assert text.count(old)==1;text=text.replace(old,new)
        rtl=out/(name+'.sv');rtl.write_text(text,encoding='utf-8',newline='\n');image=out/(name+'.vvp')
        compile=subprocess.run([str(compiler),'-g2012','-Wall','-s','context_memory_transfer_tb','-o',str(image),str(rtl),*[str(snapshots/s) for s in sources[1:5]]],capture_output=True,env=env,timeout=120)
        (out/(name+'-compile.log')).write_bytes(compile.stdout+compile.stderr);assert compile.returncode==0,compile.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image),'+vectors='+str(fixture),'+physical='+str(physical_file)],capture_output=True,env=env,timeout=120)
        log=run.stdout+run.stderr;(out/(name+'.log')).write_bytes(log)
        match=re.search(rb'PASS context memory transfer: (\d+) checks, (\d+) cases',run.stdout)
        if name=='baseline':assert run.returncode==0 and match,log.decode(errors='replace');checks=int(match[1]);cases=int(match[2])
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,exit_code=run.returncode,expected_rejection=name!='baseline',log_sha256=hashlib.sha256(log).hexdigest()))
    result=dict(schema='palim8087-context-memory-transfer-v1',passed=True,fixtures=len(fixtures),checks=checks,cases=cases,mutants_rejected=len(mutations),steps=steps,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime]},
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),physical_fixture_sha256=hashlib.sha256(physical_file.read_bytes()).hexdigest(),native_bus_qualified=False,original_instruction_timing=False,
        qualification='Real context engine and compact register RAM composed with word/byte transport. Memory faults quarantine until INIT; no rollback of external accepted write bytes. No numeric-sequencer wiring, physical bus or original timing qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,fixtures=len(fixtures),checks=checks,cases=cases,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
