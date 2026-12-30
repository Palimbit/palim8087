# SPDX-License-Identifier: GPL-3.0-or-later
"""Check quiet context WAIT and prefetched FNINIT across full-context bus phases.

Own digital pin/byte scoreboard, no native-chip timing or abort-edge oracle.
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
BASE = '018a0704ac034ccd72f4fb79e0654c00b934cdb3'


def public_windows(path, mode, expected_windows=42):
    rows, previous, current = [], {}, None
    for time, row in frames(path):
        if row.get('monitor') and not previous.get('monitor'):
            current = dict(scenario=row['scenario'], write=bool(row['direction']), odd=bool(row['alignment']),
                           cycles=[], responses=0, response_seen=False, busy_seen=False, busy_falls=[], returns_after_T1=0)
        if current:
            if row.get('busy'):current['busy_seen'] = True
            if row.get('response_valid') and not previous.get('response_valid'):
                current['responses'] += 1
                current['response_seen'] = True
            if row.get('controller_ale') and not previous.get('controller_ale'):
                lanes = 1 if mode else (0 if row['ad_out']&1 else 1) | (0 if row['bhe_out'] else 2)
                current['cycles'].append(dict(time=time, address=(row['a_status_out']<<16)|row['ad_out'],
                                               lanes=lanes, bytes=1 if lanes!=3 else 2))
            if row.get('busy') == 0 and previous.get('busy') == 1:
                current['busy_falls'].append(time)
            if row.get('rq0_drive_low') and not previous.get('rq0_drive_low') and current['cycles']:
                current['returns_after_T1'] += 1
            if current['scenario'] >= 40 and not current['response_seen']:
                # The marker can precede the next sampling edge of the pad.
                # B is immediate; once BUSY asserts it cannot fall early.
                assert row.get('status_word', 0)&0x8000, 'quiet context B before logical completion'
                if current['busy_seen']:assert row.get('busy'), 'quiet context BUSY released early'
            if not row.get('monitor'):
                normal = current['scenario'] >= 40
                assert current['responses'] == (1 if normal else 2), 'context/INIT/fresh response count'
                if normal:
                    length = 94 if current['scenario'] == 41 else 14
                    assert sum(c['bytes'] for c in current['cycles']) == length-(0 if current['write'] else 2)
                    assert current['returns_after_T1'] == 1 and current['busy_seen'] and current['busy_falls'], 'normal context returns and releases WAIT'
                current.pop('response_seen')
                rows.append(current)
                current = None
        previous = row
    assert current is None and len(rows) == expected_windows
    return dict(windows=rows, cancellation_windows=sum(r['scenario']<40 for r in rows),
                quiet_WAIT_windows=sum(r['scenario']>=40 for r in rows),
                qualification='Public pin/status/response waves and explicit stimulus windows only. Cancellation byte/word accepting-edge checks are in the bench. No native capture or internal-acceptance timing inferred.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    sha = lambda b: hashlib.sha256(b).hexdigest()
    sources = sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources += ['sim/pin_context_control_tb.sv', 'tools/check_pin_context_control.py', 'tools/check_pin_cadence.py']
    for name in sources:
        dest = out/'source'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
    mutations = {
        'omit-context-BUSY': ('rtl/palim8087_numeric_memory_slice.sv',
            'assign busy=core_busy || operand_fetch_busy || context_transfer_busy || cu_word_busy;', 'assign busy=core_busy || operand_fetch_busy || cu_word_busy;'),
        'omit-context-status-B': ('rtl/palim8087_numeric_memory_slice.sv',
            "assign status_word=core_status_word | {(operand_fetch_busy || context_transfer_busy || cu_word_busy),15'd0};",
            "assign status_word=core_status_word | {(operand_fetch_busy || cu_word_busy),15'd0};"),
        'release-BUSY-before-post-effect': ('rtl/palim8087_numeric_memory_slice.sv',
            'wire context_transfer_busy=!initialize && saved_context && state!=IDLE && state!=REPORT;',
            'wire context_transfer_busy=!initialize && saved_context && state!=IDLE && state!=REPORT && accepted_bytes<transfer_bytes;'),
        'ignore-context-cancel': ('rtl/palim8087_context_slice.sv',
            'wire cancel=initialize || (commit_command && initialize_command);', 'wire cancel=initialize;'),
        'reset-prefetch-on-FNINIT': ('rtl/palim8087_cpu_tracker.sv',
            'if(flush)begin head<=0;tail<=0;count<=0;end',
            "if(flush || (command_valid && command_ready && command_opcode==8'hdb && command_modrm==8'he3))begin head<=0;tail<=0;count<=0;end"),
        'early-write-byte-ack': ('rtl/palim8087_pin_word_bridge.sv',
            'state==WRITE_ACK || completing_write', 'state==WRITE_ACK || state==WRITE_HIGH || completing_write'),
        'ignore-READY': ('rtl/palim8087_pin_word_master.sv', 'T3,TW:if(ready_sample)', "T3,TW:if(1'b1)"),
    }
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    jobs = [(f'host{mode}-extra{extra}', mode, extra, None) for mode in (0,1) for extra in (0,2)]
    jobs += [('prior-missing-context-BUSY', 0, 0, 'baseline')]
    jobs += [(name,0,0,change) for name,change in mutations.items()]
    steps, baselines = [], {}
    old_sha = None
    for name, mode, extra, change in jobs:
        folder = out/name
        folder.mkdir()
        rtl = [out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change == 'baseline':
                path = 'rtl/palim8087_numeric_memory_slice.sv'
                blob = subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+path],cwd=ROOT)
                old_sha = sha(blob)
            else:
                path, old, new = change
                text = (out/'source'/path).read_text(encoding='utf-8')
                assert text.count(old) == 1, (name, text.count(old))
                blob = text.replace(old,new).encode()
            replacement = folder/Path(path).name
            replacement.write_bytes(blob)
            rtl = [replacement if f == out/'source'/path else f for f in rtl]
        binary = folder/'sim.vvp'
        command = [str(compiler),'-g2012','-s','pin_context_control_tb',
                   '-Ppin_context_control_tb.MODE_8088='+str(mode),
                   '-Ppin_context_control_tb.EXTRA_SERVICE='+str(extra),'-o',str(binary),
                   *map(str,rtl),str(out/'source/sim/pin_context_control_tb.sv')]
        compiled = subprocess.run(command, capture_output=True, env=env, timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode == 0, str(folder/'compile.log')
        run = subprocess.run([str(runtime),str(binary)],cwd=folder,capture_output=True,env=env,timeout=120)
        log = run.stdout+run.stderr
        (folder/'run.log').write_bytes(log)
        step = dict(name=name,exit_code=run.returncode,log_sha256=sha(log),expected_rejection=bool(change))
        if change:
            assert run.returncode != 0 and b'FATAL' in log, 'undetected '+name
            if change == 'baseline':assert b'quiet context must hold BUSY/B before bus acquisition' in log
            step['failure'] = log.decode(errors='replace').splitlines()[-2]
        else:
            match = re.search(rb'PASS pin context control: (\d+) checks, (\d+) cancellation cases, (\d+) quiet WAIT cases',log)
            assert run.returncode == 0 and match, log.decode(errors='replace')
            baselines[name] = dict(checks=int(match[1]),cancellation_cases=int(match[2]),quiet_WAIT_cases=int(match[3]),
                CPU_8088=bool(mode),service_edges_per_CPU_CLK=8+2*extra,
                wave_sha256=sha((folder/'waves.vcd').read_bytes()),public_wave=public_windows(folder/'waves.vcd',mode))
        steps.append(step)
    result = dict(schema='palim8087-pin-context-control-v1',passed=True,base_commit=BASE,
        prior_frontend_git_sha256=old_sha,baselines=baselines,steps=steps,mutants_rejected=len(mutations),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Own synthetic maximum-mode CPU prefetch/QS, context images and public pin memory. Quiet context BUSY/WAIT fixed through transfer/post-effect; cancelled logical replies suppressed while announced cycles drain READY. No native abort flank, instruction latency, independent CPU/chip or electrical timing.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,baselines={n:{k:v for k,v in r.items() if k!='public_wave'} for n,r in baselines.items()},mutants_rejected=len(mutations))))


if __name__ == '__main__':main()
