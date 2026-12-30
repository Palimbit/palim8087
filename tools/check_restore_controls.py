# SPDX-License-Identifier: GPL-3.0-or-later
"""Check decoded FLDENV/FRSTOR replacement and the unchanged bounded header domain."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='25f632784b3ea6f1eb2511b8a1ba6e2312c2647e'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    out.mkdir(parents=True)
    suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/context_instruction_tb.sv','sim/numeric_memory_tb.sv','sim/header_check_tb.sv','verification/context_reference.py','tools/check_restore_controls.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path.insert(0,str(out/'source/verification'));from context_reference import fixtures
    cases=fixtures();selected=[cases[top*32+tag*4] for top in range(8) for tag in range(4)]
    for name,index,width in [('vectors',0,188),('physical',1,160)]:
        for tail,rows in [('',cases),('-bytes',selected)]:
            (out/(name+tail+'.hex')).write_text(''.join(f'{int.from_bytes(row[index],"little"):0{width}x}\n' for row in rows),encoding='ascii',newline='\n')
    (out/'bases.hex').write_text(''.join(f'{(0xfffff if n&1 else 0x60000):05x}\n' for n in range(32)),encoding='ascii',newline='\n')
    mutations={
        'keep-old-IR':('word','rtl/palim8087_control_state.sv','interrupt_pending<=restore_pending;','interrupt_pending<=interrupt_pending | restore_pending;'),
        'use-old-masks':('word','rtl/palim8087_control_state.sv','restore_status_word[5:0] & ~operand_word[5:0]','restore_status_word[5:0] & ~control_word[5:0]'),
        'merge-old-flags':('word','rtl/palim8087_control_state.sv','exceptions<=restore_status_word[5:0];','exceptions<=exceptions | restore_status_word[5:0];'),
        'lose-restored-IEM':('word','rtl/palim8087_control_state.sv','control_word<=operand_word;',"control_word<=operand_word & 16'hff7f;"),
        'publish-at-header':('word','rtl/palim8087_context_slice.sv','.context_restore_valid(restore_valid && !commit_command)', '.context_restore_valid((restore_valid || unused_header_valid) && !commit_command)'),
        'wrong-payload-TOP':('word','rtl/palim8087_context_transfer.sv',"if (word_index==6'd1) saved_top<=memory_read_data[13:11];","if (word_index==6'd1) saved_top<=3'd0;"),
        'ignore-byte-READY':('bytes','rtl/palim8087_memory_word_port.sv','else if(memory_valid && memory_ready)begin','else if(memory_valid)begin'),
        'ignore-byte-fault':('bytes','rtl/palim8087_memory_word_port.sv','response_error<=memory_error;',"response_error<=1'b0;"),
        'ignore-context-cancel':('bytes','rtl/palim8087_context_slice.sv','wire cancel=initialize || (commit_command && initialize_command);','wire cancel=initialize;'),
        'allow-reserved-header':('header','rtl/palim8087_context_header_check.sv','!(|reserved_bits) && !status_word[6]', '!status_word[6]'),
        'allow-remasked-header':('header','rtl/palim8087_context_header_check.sv','status_word[15] && status_word[7] && pending_flags','status_word[15] && status_word[7]'),
    }
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[]
    for name,kind,change in [(k,k,None) for k in ['word','bytes','header']]+[(n,v[0],v[1:]) for n,v in mutations.items()]:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(out/'source'/path).read_text();assert text.count(old)==1,(name,text.count(old))
            replacement=folder/Path(path).name;replacement.write_text(text.replace(old,new),encoding='utf-8',newline='\n');rtl=[replacement if f==out/'source'/path else f for f in rtl]
        top={'word':'context_instruction_tb','bytes':'numeric_memory_tb','header':'header_check_tb'}[kind]
        binary=folder/'sim.vvp';cmd=[str(compiler),'-g2012','-s',top]
        if kind!='header':cmd+=['-P'+top+'.RESTORE_ONLY=1']
        cmd+=['-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode==0,str(folder/'compile.log')
        plus=[f'+{n}={out/(n+("-bytes" if kind=="bytes" and n!="bases" else "")+".hex")}' for n in ['vectors','physical','bases']]
        run=subprocess.run([str(runtime),str(binary),*plus],env=env,capture_output=True,timeout=600)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,kind=kind,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[0]
        else:
            pattern={'word':rb'PASS restore controls: (\d+) checks, (\d+) admitted, (\d+) bounded rejections',
                     'bytes':rb'PASS restore bytes: (\d+) checks, (\d+) normal, (\d+) faults, (\d+) cancellations, (\d+) rejections',
                     'header':rb'PASS header check: (\d+) checks'}[kind]
            match=re.search(pattern,log);assert run.returncode==0 and match,log.decode(errors='replace')
            counts=list(map(int,match.groups()));expected={'word':[29852,1076],'bytes':[160,960,640,136],'header':[]}[kind]
            assert counts[1:]==expected,counts
            row.update(checks=counts[0],case_counts=counts[1:])
        steps.append(row)
    result=dict(schema='palim8087-restore-controls-v1',base_commit=BASE,passed=True,RTL_changed=False,steps=steps,mutants_rejected=len(mutations),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own decoded word/byte restore profiles with prior quiet/pending states, complete flag/mask/IEM matrix, atomic pointer/metadata publication, RAM preservation/full logical payload order, faults/cancel and bounded unsupported-header rejection. Original active/remasked IR semantics and native latency/pin edges remain unqualified; no admission or acknowledgement RTL changed.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,positives=steps[:3],mutants_rejected=len(mutations))))


if __name__=='__main__':main()
