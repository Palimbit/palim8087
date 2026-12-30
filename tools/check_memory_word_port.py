# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify byte handshakes, latched payloads, wrap, faults and cancellation."""
import argparse,hashlib,json,os,random,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);source=ROOT/'rtl/palim8087_memory_word_port.sv';tb=ROOT/'sim/memory_word_port_tb.sv'
    compiler=a.iverilog_bin.resolve()/'iverilog.exe';runtime=a.iverilog_bin.resolve()/'vvp.exe'
    assert compiler.is_file() and runtime.is_file()
    rng=random.Random(0x80872016);addresses=[0,1,2,0xffff,0x10000,0x7ffff,0xffffe,0xfffff]+[rng.randrange(1<<20) for _ in range(248)]
    fixtures=[]
    def byte_at(address):return (address^(address>>8))&255
    for address in addresses:
        for write in [0,1]:
            for fault in [0,1,2]:
                data=rng.randrange(1<<16);expected=byte_at(address)|(byte_at((address+1)&0xfffff)<<8)
                fixtures.append((write<<54)|(address<<34)|(data<<18)|(fault<<16)|expected)
    fixture=out/'vectors.hex';fixture.write_text(''.join(f'{v:020x}\n' for v in fixtures),encoding='ascii')
    original=source.read_text();mutations={
        'swapped-bytes':("high_byte ? data[15:8] : data[7:0]","high_byte ? data[7:0] : data[15:8]"),
        'wrong-stride':("address+20'd1","address+20'd2"),
        'live-address':('memory_address=address','memory_address=request_address'),
        'early-completion':('if(high_byte || memory_error)',"if(1'b1)"),
        'ignore-low-error':('if(high_byte || memory_error)','if(high_byte)'),
        'ignore-backpressure':('else if(memory_valid && memory_ready)','else if(memory_valid)')}
    sources=['rtl/palim8087_memory_word_port.sv','sim/memory_word_port_tb.sv','tools/check_memory_word_port.py']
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
        compile=subprocess.run([str(compiler),'-g2012','-Wall','-s','memory_word_port_tb','-o',str(image),str(rtl),str(snapshots/'sim/memory_word_port_tb.sv')],capture_output=True,env=env,timeout=30)
        (out/(name+'-compile.log')).write_bytes(compile.stdout+compile.stderr);assert compile.returncode==0,compile.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(image),'+vectors='+str(fixture),'+count='+str(len(fixtures))],capture_output=True,env=env,timeout=30)
        log=run.stdout+run.stderr;(out/(name+'.log')).write_bytes(log)
        match=re.search(rb'PASS memory word port: (\d+) checks',run.stdout)
        if name=='baseline':assert run.returncode==0 and match,log.decode(errors='replace');checks=int(match[1])
        else:assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
        steps.append(dict(name=name,exit_code=run.returncode,expected_rejection=name!='baseline',log_sha256=hashlib.sha256(log).hexdigest()))
    result=dict(schema='palim8087-memory-word-port-v1',passed=True,fixtures=len(fixtures),checks=checks,mutants_rejected=len(mutations),steps=steps,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={tool.name:hashlib.sha256(tool.read_bytes()).hexdigest() for tool in [compiler,runtime]},
        fixture_sha256=hashlib.sha256(fixture.read_bytes()).hexdigest(),native_bus_qualified=False,original_instruction_timing=False,
        qualification='Internal atomic byte handshake backend; no CPU queue/address acquisition, arbitration, bus timing or numeric-sequencer connection claimed. Completed external write bytes survive cancellation/fault; caller recovery remains required.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,fixtures=len(fixtures),checks=checks,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
