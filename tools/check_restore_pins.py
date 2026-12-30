# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe decoded FLDENV/FRSTOR old/new pending state and header barriers on own pins."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import subprocess
from check_pin_cadence import frames

ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()


def public_windows(path,mode):
    previous={};current=None;rows=[]
    for time,row in frames(path):
        if row.get('monitor') and not previous.get('monitor'):
            current=dict(scenario=row['scenario'],odd=bool(row['alignment']),full=bool(row['full_image']),
                old_kind=row['restore_old_kind'],new_kind=row['restore_new_kind'],IEM=row['restore_iem'],
                cycles=[],responses=0,returns=0,response_seen=False,busy_seen=False)
        if current:
            if row.get('busy'):current['busy_seen']=True
            if row.get('response_valid') and not previous.get('response_valid'):
                current['responses']+=1;current['response_seen']=True
            if not current['response_seen']:
                assert row['status_word']&0x8000
                if current['busy_seen']:assert row['busy'],'restore BUSY cannot release before completion'
            if row.get('controller_ale') and not previous.get('controller_ale'):
                lanes=1 if mode else (0 if row['ad_out']&1 else 1)|(0 if row['bhe_out'] else 2)
                assert lanes in (1,2,3) and row['status_out']==5
                address=(row['a_status_out']<<16)|row['ad_out'];used=sum(c['bytes'] for c in current['cycles'])
                base=0xfffff if current['odd'] else 0x40000
                assert address==(base+2+used)&0xfffff,'restore read prefix/CPU first word reuse'
                current['cycles'].append(dict(time=time,address=address,lanes=lanes,bytes=2 if lanes==3 else 1))
            if row.get('rq0_drive_low') and not previous.get('rq0_drive_low') and current['cycles']:current['returns']+=1
            if not row.get('monitor'):
                rejected=current['scenario']==51;length=14 if rejected or not current['full'] else 94
                assert current['responses']==1 and current['returns']==1 and current['busy_seen']
                assert sum(c['bytes'] for c in current['cycles'])==length-2
                expected_cycles=length-2 if mode else ((7 if current['odd'] else 6)+(41 if current['odd'] else 40) if length==94 else (7 if current['odd'] else 6))
                assert len(current['cycles'])==expected_cycles
                pending=True if rejected else current['new_kind']>=2
                assert bool(row['busy'])==bool(row['status_word']&0x8000)==bool(row['status_word']&0x80)==pending
                cw=0x03fe if rejected else 0x0200|(63 if current['new_kind']==0 else 21)|(128 if current['IEM'] else 0)
                assert row['control_word']==cw
                assert bool(row['interrupt_pin'])==(False if rejected else pending and not current['IEM'])
                current.pop('response_seen');rows.append(current);current=None
        previous=row
    assert current is None and len(rows)==232
    return dict(windows=rows,qualification='Public pins/status and explicit stimulus labels.232 windows/config; complete header before rejected return/no payload, incoming CW snapshot and final IEM/IR outcomes. Own digital CPU model, no native timing/IRQ-edge proof.')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output under build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/pin_context_control_tb.sv','tools/check_restore_pins.py','tools/check_pin_cadence.py','tools/build_storage.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    mutations={
        'ignore-READY':('rtl/palim8087_pin_word_master.sv','T3,TW:if(ready_sample)',"T3,TW:if(1'b1)"),
        'reread-CPU-first-word':('rtl/palim8087_cpu_first_word.sv',"remaining<=command_seed ? 2'b11 : 2'b00;","remaining<=2'b00;"),
        'keep-old-IR':('rtl/palim8087_control_state.sv','interrupt_pending<=restore_pending;','interrupt_pending<=interrupt_pending | restore_pending;'),
        'early-read-byte-ack':('rtl/palim8087_pin_word_bridge.sv','|| state==READ_LOW ||','|| (state==WAIT_WORD && !write_mode) || state==READ_LOW ||'),
        'accept-unsupported-header':('rtl/palim8087_context_header_check.sv','!(|reserved_bits) && !status_word[6]',"1'b1 || !(|reserved_bits) && !status_word[6]"),
    }
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');steps=[];baselines={}
    jobs=[(f'host{m}-extra{e}',m,e,None) for m in (0,1) for e in (0,2)]+[(n,0,0,v) for n,v in mutations.items()]
    for name,mode,extra,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            path,old,new=change;text=(out/'source'/path).read_text();assert text.count(old)==1,(name,text.count(old))
            replacement=folder/Path(path).name;replacement.write_text(text.replace(old,new),encoding='utf-8',newline='\n');rtl=[replacement if f==out/'source'/path else f for f in rtl]
        top='pin_context_control_tb';binary=folder/'sim.vvp'
        cmd=[str(compiler),'-g2012','-s',top,'-P'+top+'.RESTORE_ONLY=1','-P'+top+'.MODE_8088='+str(mode),'-P'+top+'.EXTRA_SERVICE='+str(extra),'-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(runtime),str(binary)],cwd=folder,env=env,capture_output=True,timeout=600)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log);row=dict(name=name,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[-2]
        else:
            match=re.search(rb'PASS pin restore: (\d+) checks, (\d+) admitted, (\d+) bounded rejections',log);assert run.returncode==0 and match,log.decode(errors='replace')
            assert (int(match[2]),int(match[3]))==(96,136)
            baselines[name]=dict(checks=int(match[1]),admitted=96,bounded_rejections=136,CPU_8088=bool(mode),service_edges_per_CPU_CLK=8+2*extra,
                wave_sha256=sha((folder/'waves.vcd').read_bytes()),public_wave=public_windows(folder/'waves.vcd',mode))
        steps.append(row)
    result=dict(schema='palim8087-restore-pins-v1',base_commit='25f632784b3ea6f1eb2511b8a1ba6e2312c2647e',passed=True,RTL_changed=False,
        baselines=baselines,steps=steps,mutants_rejected=len(mutations),source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own8086/8088 CPU/QS/public memory pin model. Old quiet/pending IEM states replaced by new quiet/masked/canonical pending images, header-only unsupported return, READY/final physical and RAM retirement pause, held response and WAIT/IRQ. No original active/remasked restore or native IRQ/abort edge/timing rule inferred; no RTL acknowledgement change.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,baselines={k:{n:v for n,v in r.items() if n!='public_wave'} for k,r in baselines.items()},mutants_rejected=len(mutations))))


if __name__=='__main__':main()
