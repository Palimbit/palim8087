# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify bounded FNSTENV/control sequencing, not unresolved original IR behavior."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='7234ed57c1efc443a24c855a78506c966bd11b89'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    out.mkdir(parents=True)
    suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/context_instruction_tb.sv','sim/numeric_memory_tb.sv','verification/context_reference.py','tools/check_fnstenv_controls.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path.insert(0,str(out/'source/verification'))
    from context_reference import fixtures
    cases=fixtures()
    for name,index,width in [('vectors',0,188),('physical',1,160)]:
        (out/(name+'.hex')).write_text(''.join(f'{int.from_bytes(row[index],"little"):0{width}x}\n' for row in cases),encoding='ascii',newline='\n')
        (out/(name+'-bytes.hex')).write_text(''.join(f'{int.from_bytes(row[index],"little"):0{width}x}\n' for row in cases[:32]),encoding='ascii',newline='\n')
    (out/'bases.hex').write_text(''.join(f'{(0xfffff if n&1 else 0x60000):05x}\n' for n in range(32)),encoding='ascii',newline='\n')
    mutations={
        'omit-mask-all':('word','rtl/palim8087_numeric_slice.sv','else if(!saved_context_load) state<=CONTEXT_POST;','else if(!saved_context_load) state<=REPORT;'),
        'mask-before-last-word-ack':('word','rtl/palim8087_numeric_slice.sv','CONTEXT_WAIT: if(context_response_valid) begin','CONTEXT_WAIT: if(context_memory_write_valid && context_memory_word_index==6) state<=CONTEXT_POST; else if(context_response_valid) begin'),
        'mask-changes-IEM':('word','rtl/palim8087_numeric_slice.sv',"control_word | 16'h003f","control_word | 16'h00bf"),
        'mask-initializes-bank':('word','rtl/palim8087_numeric_slice.sv',
            ".opcode(post_command ? (saved_context_full ? 8'hdb : 8'hd9) : request_opcode),\n        .modrm(post_command ? (saved_context_full ? 8'he3 : 8'h28) : request_modrm),",
            ".opcode(post_command ? 8'hdb : request_opcode),\n        .modrm(post_command ? 8'he3 : request_modrm),"),
        'snapshot-post-mask-CW':('word','rtl/palim8087_context_slice.sv','.control_word(control_word),.status_word(status_word),.tag_word(tag_word),',".control_word(control_word|16'h003f),.status_word(status_word),.tag_word(tag_word),"),
        'snapshot-loses-flags':('word','rtl/palim8087_context_slice.sv','.control_word(control_word),.status_word(status_word),.tag_word(tag_word),',".control_word(control_word),.status_word(status_word&16'hffc0),.tag_word(tag_word),"),
        'advance-word-without-ready':('word','rtl/palim8087_context_transfer.sv','SAVE_ENV: if (memory_write_ready) begin',"SAVE_ENV: if (1'b1) begin"),
        'unsupported-pending-saves-write':('word','rtl/palim8087_context_slice.sv','wire save_supported=!interrupt_pending || context_request_full;',"wire save_supported=1'b1;"),
        'CLEX-overwrites-CW':('word','rtl/palim8087_control_state.sv','control_word<=next_control;',"control_word<=operation==4'd2 ? 16'h03ff : next_control;"),
        'byte-ack-before-ready':('bytes','rtl/palim8087_memory_word_port.sv','else if(memory_valid && memory_ready)begin','else if(memory_valid)begin'),
        'lost-FNINIT-context-cancel':('bytes','rtl/palim8087_context_slice.sv','wire cancel=initialize || (commit_command && initialize_command);','wire cancel=initialize;'),
    }
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[]
    for name,kind,change in [('word','word',None),('bytes','bytes',None)]+[(n,v[0],v[1:]) for n,v in mutations.items()]:
        folder=out/name;folder.mkdir()
        rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(out/'source'/path).read_text()
            assert text.count(old)==1,(name,text.count(old))
            replacement=folder/Path(path).name;replacement.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[replacement if f==out/'source'/path else f for f in rtl]
        top='context_instruction_tb' if kind=='word' else 'numeric_memory_tb'
        binary=folder/'sim.vvp'
        cmd=[str(compiler),'-g2012','-s',top,'-P'+top+'.FNSTENV_ONLY=1','-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode==0,str(folder/'compile.log')
        cmd=[str(runtime),str(binary),*[f'+{n}={out/(n+("-bytes" if kind=="bytes" and n!="bases" else "")+".hex")}' for n in ['vectors','physical','bases']]]
        run=subprocess.run(cmd,env=env,capture_output=True,timeout=240)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,kind=kind,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[0]
        else:
            pattern=rb'PASS FNSTENV controls: (\d+) checks, (\d+) masked cases, (\d+) bounded rejections' if kind=='word' else rb'PASS FNSTENV bytes: (\d+) checks, (\d+) normal, (\d+) faults, (\d+) cancellations'
            match=re.search(pattern,log);assert run.returncode==0 and match,log.decode(errors='replace')
            counts=list(map(int,match.groups()));assert counts[1:]==([1458,24] if kind=='word' else [28,392,448]),counts
            row.update(checks=counts[0],case_counts=counts[1:])
        steps.append(row)
    result=dict(schema='palim8087-FNSTENV-controls-v1',passed=True,base_commit=BASE,RTL_changed=False,steps=steps,
        mutants_rejected=len(mutations),source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        fixture_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own word/byte project simulation. IR=0 masked-flag FNSTENV snapshot/post-effect/control sequencing, all-byte faults and INIT boundaries. Pending rejection is a bounded unsupported project policy, not an original 8087 answer. No native BUSY/IR/abort-edge/latency qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,positives=steps[:2],mutants_rejected=len(mutations))))


if __name__=='__main__':main()
