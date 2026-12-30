# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify FLDCW/FNSTCW/FNSTSW WAIT, capture, physical retirement and cancellation.

Own serialized frontend/pin profile; no native instruction or abort-edge timing.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from check_pin_cadence import frames

ROOT = Path(__file__).resolve().parents[1]
BASE = '8229417cd6277ae1443e6a1b69412d696c93ece3'
CU_BUSY = ("wire cu_word_busy=!initialize && !saved_context && !saved_read_numeric && transfer_bytes==7'd2 &&\n"
           '        state!=IDLE && state!=REPORT;')


def public_windows(path, mode):
    previous, current, rows = {}, None, []
    for time, row in frames(path):
        if row.get('monitor') and not previous.get('monitor'):
            current = dict(scenario=row['scenario'], operation=row['operation'], flags=row['flag_case'],
                           odd=bool(row['alignment']), pause=bool(row['pause_case']), responses=0,
                           response_seen=False, busy_seen=False, cycles=[])
        if current:
            if row.get('busy'):current['busy_seen'] = True
            if row.get('response_valid') and not previous.get('response_valid'):
                current['responses'] += 1
                current['response_seen'] = True
            if row.get('controller_ale') and not previous.get('controller_ale'):
                lanes = 1 if mode else (0 if row['ad_out']&1 else 1) | (0 if row['bhe_out'] else 2)
                address = (row['a_status_out']<<16)|row['ad_out']
                byte_count = 2 if lanes==3 else 1
                base = 0xfffff if current['odd'] else 0x60000
                used = sum(c['bytes'] for c in current['cycles'])
                assert row['status_out']==6 and address==(base+used)&0xfffff and used+byte_count<=2, 'CU physical prefix/direction'
                current['cycles'].append(dict(time=time, address=address, lanes=lanes, bytes=byte_count))
            normal = current['scenario']<60 or current['scenario']==70
            if normal and current['scenario']!=70 and not current['response_seen']:
                assert row.get('status_word',0)&0x8000, 'CU B held until completion'
                if current['busy_seen']:assert row.get('busy'), 'CU BUSY held until completion'
            if not row.get('monitor'):
                assert current['responses']==(1 if normal else 2)
                if normal:
                    expected = 0 if current['operation']==0 else (2 if mode or current['odd'] else 1)
                    assert len(current['cycles'])==expected, 'no FLDCW reread/exact store cycle count'
                    pending = current['flags']!=0 if current['operation']==0 else current['flags']==2
                    assert bool(row.get('busy'))==pending and bool(row['status_word']&0x8000)==pending
                    assert bool(row['interrupt_pin'])==(current['operation']==0 and current['flags']==3), 'IEM after WAIT exits'
                current.pop('response_seen')
                rows.append(current)
                current = None
        previous = row
    assert current is None and len(rows)==62
    return dict(windows=rows, normal_cases=42, cancellation_cases=20,
                qualification='Public pins/status/responses plus stimulus labels. Internal accepting-edge/T4 checks in bench; no native timing inferred. Unpaused FLDCW need not produce a fabricated minimum pad pulse.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args = p.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    suffix = '.exe' if os.name=='nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    sha = lambda b:hashlib.sha256(b).hexdigest()
    sources = sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources += ['sim/pin_cu_word_tb.sv','tools/check_cu_word_wait.py','tools/check_pin_cadence.py']
    for name in sources:
        dest = out/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    mutations = {
        'omit-CU-BUSY': ('rtl/palim8087_numeric_memory_slice.sv',
            'assign busy=core_busy || operand_fetch_busy || context_transfer_busy || cu_word_busy;',
            'assign busy=core_busy || operand_fetch_busy || context_transfer_busy;'),
        'omit-CU-status-B': ('rtl/palim8087_numeric_memory_slice.sv',
            "assign status_word=core_status_word | {(operand_fetch_busy || context_transfer_busy || cu_word_busy),15'd0};",
            "assign status_word=core_status_word | {(operand_fetch_busy || context_transfer_busy),15'd0};"),
        'release-after-capture-before-CW-commit': ('rtl/palim8087_numeric_memory_slice.sv',CU_BUSY,
            CU_BUSY.replace('state!=REPORT;', 'state!=REPORT && accepted_bytes<transfer_bytes;')),
        'hold-BUSY-until-diagnostic-consumption': ('rtl/palim8087_numeric_memory_slice.sv',CU_BUSY,
            CU_BUSY.replace(' && state!=REPORT;', ';')),
        'reread-CPU-first-word': ('rtl/palim8087_cpu_first_word.sv',
            "remaining<=command_seed ? 2'b11 : 2'b00;", "remaining<=2'b00;"),
        'FNSTSW-stores-own-active-B': ('rtl/palim8087_numeric_memory_slice.sv',
            "write_data<={64'd0,core_word};packet_bytes<=2;", "write_data<={64'd0,(opcode==8'hdd ? (core_word|16'h8000) : core_word)};packet_bytes<=2;"),
        'early-write-byte-ack': ('rtl/palim8087_pin_word_bridge.sv',
            'state==WRITE_ACK || completing_write', 'state==WRITE_ACK || state==WRITE_HIGH || completing_write'),
        'ignore-READY': ('rtl/palim8087_pin_word_master.sv','T3,TW:if(ready_sample)',"T3,TW:if(1'b1)"),
        'ignore-FNINIT-packet-cancel': ('rtl/palim8087_numeric_memory_slice.sv',
            'wire reset_transport=initialize || candidate_init;', 'wire reset_transport=initialize;'),
    }
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH','')
    jobs = [(f'host{mode}-extra{extra}',mode,extra,None) for mode in (0,1) for extra in (0,2)]
    jobs += [('prior-missing-CU-BUSY',0,0,'baseline')]
    jobs += [(name,0,0,change) for name,change in mutations.items()]
    steps, baselines = [], {}
    baseline_sha = None
    for name,mode,extra,change in jobs:
        folder = out/name
        folder.mkdir()
        rtl = [out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='baseline':
                path = 'rtl/palim8087_numeric_memory_slice.sv'
                blob = subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+path],cwd=ROOT)
                baseline_sha = sha(blob)
            else:
                path,old,new = change
                text = (out/'source'/path).read_text(encoding='utf-8')
                assert text.count(old)==1,(name,text.count(old))
                blob = text.replace(old,new).encode()
            replacement = folder/Path(path).name
            replacement.write_bytes(blob)
            rtl = [replacement if f==out/'source'/path else f for f in rtl]
        binary = folder/'sim.vvp'
        command = [str(compiler),'-g2012','-s','pin_cu_word_tb','-Ppin_cu_word_tb.MODE_8088='+str(mode),
                   '-Ppin_cu_word_tb.EXTRA_SERVICE='+str(extra),'-o',str(binary),*map(str,rtl),str(out/'source/sim/pin_cu_word_tb.sv')]
        compiled = subprocess.run(command,capture_output=True,env=env,timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode==0,str(folder/'compile.log')
        run = subprocess.run([str(runtime),str(binary)],cwd=folder,capture_output=True,env=env,timeout=120)
        log = run.stdout+run.stderr
        (folder/'run.log').write_bytes(log)
        step = dict(name=name,exit_code=run.returncode,log_sha256=sha(log),expected_rejection=bool(change))
        if change:
            assert run.returncode!=0 and b'FATAL' in log,'undetected '+name
            if change=='baseline':assert b'CU word BUSY/B must cover admitted paused instruction' in log
            step['failure'] = log.decode(errors='replace').splitlines()[-2]
        else:
            match = re.search(rb'PASS pin CU word: (\d+) checks, (\d+) normal cases, (\d+) cancellation cases',log)
            assert run.returncode==0 and match,log.decode(errors='replace')
            assert (int(match[2]),int(match[3]))==(42,20)
            baselines[name] = dict(checks=int(match[1]),normal_cases=42,cancellation_cases=20,CPU_8088=bool(mode),
                                   service_edges_per_CPU_CLK=8+2*extra,wave_sha256=sha((folder/'waves.vcd').read_bytes()),
                                   public_wave=public_windows(folder/'waves.vcd',mode))
        steps.append(step)
    result = dict(schema='palim8087-CU-word-WAIT-v1',passed=True,base_commit=BASE,prior_frontend_git_sha256=baseline_sha,
        baselines=baselines,steps=steps,mutants_rejected=len(mutations),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own serialized frontend/pin CU word profile. Quiet, recorded masked flags, canonical pending, FLDCW unmask/remask/IEM and WAIT, aligned/odd/wrapped, READY and retirement pauses, held response, captured-word reuse and FNINIT/new FLD1. No native IRQ/B-snapshot/abort-edge or original latency qualification; no artificial minimum pulse/delay added.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines={n:{k:v for k,v in r.items() if k!='public_wave'} for n,r in baselines.items()},mutants_rejected=len(mutations))))


if __name__=='__main__':main()
