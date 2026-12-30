# SPDX-License-Identifier: GPL-3.0-or-later
"""Check unnormal special arithmetic through stalled/faulted/cancelled byte packets."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output below build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/numeric_memory_tb.sv','verification/context_reference.py','verification/unnormal_special_reference.py',
        'verification/arithmetic_reference.py','verification/special_reference.py','verification/load_reference.py','verification/compare_reference.py',
        'verification/memory_reference.py','verification/unnormal_add_reference.py','verification/arithmetic-encodings.json','tools/check_unnormal_special_bytes.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path.insert(0,str(out/'source/verification'))
    from context_reference import fixtures
    from unnormal_special_reference import memory_vectors
    contexts=fixtures();selected=[contexts[top*32+tag*4] for top in range(8) for tag in range(4)]
    for name,items,width in [('vectors',[int.from_bytes(a,'little') for a,_ in selected],188),
                              ('physical',[int.from_bytes(b,'little') for _,b in selected],160),('bases',[0]*32,5)]:
        (out/(name+'.hex')).write_text(''.join(f'{v:0{width}x}\n' for v in items),encoding='ascii',newline='\n')
    rows=list(memory_vectors());assert len(rows)==8640
    (out/'special.hex').write_text(''.join(f'{v:080x}\n' for v in rows),encoding='ascii',newline='\n')
    mutations={
        'live-memory-base':('rtl/palim8087_numeric_memory_slice.sv','.request_address(base)','.request_address(request_operand_address)'),
        'drop-source-D':('rtl/palim8087_numeric_slice.sv','completion_exceptions<=special_completed_exceptions;','completion_exceptions<=special_exceptions;'),
        'admit-unqualified-D-Z':('rtl/palim8087_numeric_slice.sv',"memory_kind && operand_denormal && special_handled && special_exceptions==6'd4","1'b0 && memory_kind && operand_denormal && special_handled && special_exceptions==6'd4"),
        'ignore-read-error':('rtl/palim8087_operand_memory_transfer.sv','if(word_error)begin response_error<=1;',"if(1'b0)begin response_error<=1;"),
        'lose-packet-cancel':('rtl/palim8087_numeric_memory_slice.sv','.initialize(reset_transport),.step_enable(step_enable)','.initialize(initialize),.step_enable(step_enable)'),
    }
    jobs=[('current',None),('prior-policy','baseline')]+list(mutations.items());steps=[];env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    for name,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='baseline':
                target='rtl/palim8087_arithmetic_special.sv';blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT)
            else:
                target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            replacement=folder/Path(target).name;replacement.write_bytes(blob);rtl=[replacement if f==out/'source'/target else f for f in rtl]
        binary=folder/'sim.vvp'
        compiled=subprocess.run([str(compiler),'-g2012','-s','numeric_memory_tb','-Pnumeric_memory_tb.UNNORMAL_SPECIAL_ONLY=1','-o',str(binary),*map(str,rtl),str(out/'source/sim/numeric_memory_tb.sv')],env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        command=[str(runtime),str(binary),*[f'+{n}={out/(n+".hex")}' for n in ['vectors','physical','bases','special']],'+count='+str(len(rows))]
        run=subprocess.run(command,env=env,capture_output=True,timeout=600);log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[0]
        else:
            match=re.search(rb'PASS unnormal special bytes: (\d+) checks, (\d+) sequences, (\d+) commands, (\d+) faults, (\d+) cancellations',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            row.update(zip(['checks','sequences','commands','faults','cancellations'],map(int,match.groups())))
            assert row['sequences']==8640 and row['faults']==18 and row['cancellations']==22
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-unnormal-special-bytes-v1',passed=True,base_commit=BASE,steps=steps,mutants_rejected=len(mutations),exact_prior_policy_failed=True,
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Complete internal byte-transport path, every focused special memory input. Final byte held and accepted with paused retirement; randomized enables/ready, aligned/wrapping bases, source D and I/Z before exceptions, every read-error/INIT boundary for four formats. Own synthetic memory model, no independent CPU/chip/pin captures or original timing.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,mutants_rejected=len(mutations))))


if __name__=='__main__':main()
