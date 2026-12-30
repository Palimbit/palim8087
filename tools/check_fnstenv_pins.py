# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise masked-flag FNSTENV WAIT and prefetched INIT on own 8086/8088 pins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from check_pin_context_control import public_windows

ROOT=Path(__file__).resolve().parents[1]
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
    sources+=['sim/pin_context_control_tb.sv','tools/check_fnstenv_pins.py','tools/check_pin_context_control.py','tools/check_pin_cadence.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    mutations={
        'early-write-byte-ack':('rtl/palim8087_pin_word_bridge.sv','state==WRITE_ACK || completing_write','state==WRITE_ACK || state==WRITE_HIGH || completing_write'),
        'ignore-READY':('rtl/palim8087_pin_word_master.sv','T3,TW:if(ready_sample)',"T3,TW:if(1'b1)"),
        'ignore-FNINIT-context-cancel':('rtl/palim8087_context_slice.sv','wire cancel=initialize || (commit_command && initialize_command);','wire cancel=initialize;'),
    }
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[];baselines={}
    jobs=[(f'host{m}-extra{e}',m,e,None) for m in (0,1) for e in (0,2)]+[(n,0,0,v) for n,v in mutations.items()]
    for name,mode,extra,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(out/'source'/path).read_text();assert text.count(old)==1,(name,text.count(old))
            replacement=folder/Path(path).name;replacement.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
            rtl=[replacement if f==out/'source'/path else f for f in rtl]
        top='pin_context_control_tb';binary=folder/'sim.vvp'
        cmd=[str(compiler),'-g2012','-s',top,'-P'+top+'.FNSTENV_ONLY=1','-P'+top+'.MODE_8088='+str(mode),
             '-P'+top+'.EXTRA_SERVICE='+str(extra),'-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(runtime),str(binary)],cwd=folder,env=env,capture_output=True,timeout=180)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log)
        row=dict(name=name,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[-2]
        else:
            match=re.search(rb'PASS pin FNSTENV: (\d+) checks, (\d+) normal cases, (\d+) cancellation cases',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            assert (int(match[2]),int(match[3]))==(28,20)
            public=public_windows(folder/'waves.vcd',mode,48)
            for window in public['windows']:
                used=0;base=0xfffff if window['odd'] else 0x40000
                for cycle in window['cycles']:
                    assert cycle['address']==(base+used)&0xfffff,'FNSTENV exact public byte prefix'
                    used+=cycle['bytes'];assert used<=14
                if window['scenario']>=40:
                    assert len(window['cycles'])==(14 if mode else 8 if window['odd'] else 7)
            baselines[name]=dict(checks=int(match[1]),normal_cases=28,cancellation_cases=20,CPU_8088=bool(mode),
                service_edges_per_CPU_CLK=8+2*extra,wave_sha256=sha((folder/'waves.vcd').read_bytes()),public_wave=public)
        steps.append(row)
    result=dict(schema='palim8087-FNSTENV-pins-v1',passed=True,RTL_changed=False,base_commit='7234ed57c1efc443a24c855a78506c966bd11b89',
        baselines=baselines,steps=steps,mutants_rejected=len(mutations),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own synthetic CPU/QS/pin memory. Masked flags with IR=0, both IEM,14-byte snapshot/post-mask, READY/final-retirement/response holds, prefetched INIT and new FLD1. Public-wave prefix plus accepting-edge acknowledgements, not native timing, pending IR behavior or original abort edge.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines={k:{n:v for n,v in row.items() if n!='public_wave'} for k,row in baselines.items()},mutants_rejected=len(mutations))))


if __name__=='__main__':main()
