# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify prefetched WAIT/FNINIT and RQ/GT collisions in the full pin composition."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import subprocess
from check_fninit_edges import analyze

ROOT = Path(__file__).resolve().parents[1]
BASE = '1959b2c136b6e75c757d9f7c7a75034505008e68'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build directory required')
    out.mkdir(parents=True)
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    sha = lambda blob: hashlib.sha256(blob).hexdigest()
    names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))
    names += ['sim/pin_control_collision_tb.sv', 'tools/check_pin_control_collisions.py',
              'tools/check_fninit_edges.py', 'tools/check_pin_cadence.py', 'tools/build_storage.py']
    for name in names:
        target = out/'source'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    mutations = {
        'omit-operand-fetch-busy': ('rtl/palim8087_numeric_memory_slice.sv', 'assign busy=core_busy || operand_fetch_busy || context_transfer_busy || cu_word_busy;', 'assign busy=core_busy || context_transfer_busy || cu_word_busy;'),
        'omit-status-busy': ('rtl/palim8087_numeric_memory_slice.sv', "assign status_word=core_status_word | {(operand_fetch_busy || context_transfer_busy || cu_word_busy),15'd0};", 'assign status_word=core_status_word;'),
        'WAIT-cancels-transfer': ('rtl/palim8087_cpu_tracking_slice.sv', "assign transport_cancelled=admitted && command_opcode==8'hdb && command_modrm==8'he3;", "assign transport_cancelled=wait_decoded || (admitted && command_opcode==8'hdb && command_modrm==8'he3);"),
        'ignore-FNINIT-transport': ('rtl/palim8087_cpu_tracking_slice.sv', 'assign transport_cancelled=admitted', "assign transport_cancelled=1'b0 && admitted"),
        'reset-prefetch-on-FNINIT': ('rtl/palim8087_cpu_tracker.sv', 'if(flush)begin head<=0;tail<=0;count<=0;end', "if(flush || (command_valid && command_ready && command_opcode==8'hdb && command_modrm==8'he3))begin head<=0;tail<=0;count<=0;end"),
        'withdraw-issued-request': ('rtl/palim8087_rqgt.sv', 'WAIT_GRANT:if(!rq0_sample)', 'WAIT_GRANT:if(!need_bus)state<=IDLE;else if(!rq0_sample)'),
        'early-write-byte-ack': ('rtl/palim8087_pin_word_bridge.sv', 'state==WRITE_ACK || completing_write', 'state==WRITE_ACK || state==WRITE_HIGH || completing_write'),
        'block-FNINIT-on-old-response': ('rtl/palim8087_numeric_memory_slice.sv', 'assign core_response_ready=candidate_init ||', "assign core_response_ready=(1'b0 && candidate_init) ||"),
        'WAIT-stalls-service': ('rtl/palim8087_pin_slice.sv', '.step_enable(step_enable),.cpu_step(observe_step)', '.step_enable(step_enable && !cpu_waiting),.cpu_step(observe_step)'),
        'revoke-forwarded-peer-on-cancel': ('rtl/palim8087_rqgt.sv', 'OTHER:begin', 'OTHER:begin\n                        if(!need_bus && forwarded)state<=RELEASE;'),
    }
    baselines, steps = {}, []
    jobs = [(f'host{mode}-extra{extra}', mode, extra, None) for mode in (0, 1) for extra in (0, 2)]
    jobs += [('baseline-missing-fetch-busy', 0, 0, 'baseline')]
    jobs += [(name, 0, 0, change) for name, change in mutations.items()]
    baseline_regression = {}
    for name, mode, extra, change in jobs:
        directory = out/name
        directory.mkdir()
        image = directory/'sim.vvp'
        rtl = [out/'source'/p for p in names if p.startswith('rtl/')]
        if change == 'baseline':
            path = 'rtl/palim8087_numeric_memory_slice.sv'
            blob = subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+path],cwd=ROOT)
            mutated = directory/Path(path).name
            mutated.write_bytes(blob)
            rtl = [mutated if p == out/'source'/path else p for p in rtl]
            baseline_regression.update(commit=BASE, frontend_git_sha256=sha(blob))
        elif change:
            path, old, new = change
            text = (out/'source'/path).read_text(encoding='utf-8')
            assert text.count(old) == 1, (name, old)
            mutated = directory/Path(path).name
            mutated.write_text(text.replace(old,new), encoding='utf-8', newline='\n')
            rtl = [mutated if p == out/'source'/path else p for p in rtl]
        command = [str(compiler), '-g2012', '-s', 'pin_control_collision_tb',
                   '-Ppin_control_collision_tb.MODE_8088='+str(mode),
                   '-Ppin_control_collision_tb.EXTRA_SERVICE='+str(extra), '-o', str(image),
                   *map(str,rtl), str(out/'source/sim/pin_control_collision_tb.sv')]
        compile = subprocess.run(command, capture_output=True, env=env, timeout=120)
        (directory/'compile.log').write_bytes(compile.stdout+compile.stderr)
        assert compile.returncode == 0, str(directory/'compile.log')
        run = subprocess.run([str(runtime), str(image)], cwd=directory, capture_output=True, env=env, timeout=120)
        log = run.stdout+run.stderr
        (directory/'run.log').write_bytes(log)
        match = re.search(rb'PASS pin control collision: (\d+) checks, (\d+) cases', log)
        if change:
            assert run.returncode != 0 and b'FATAL' in log, 'undetected '+name
            if change == 'baseline':
                assert b'WAIT must see BUSY throughout operand transfer' in log
                baseline_regression.update(expected_failure_detected=True,log_sha256=sha(log),qualification='Pinned prior frontend with current unchanged remaining RTL and exact final bench; no native hardware executed.')
        else:
            assert run.returncode == 0 and match, log.decode(errors='replace')
            baselines[name] = dict(checks=int(match[1]), cases=int(match[2]), mode_8088=bool(mode),
                                   service_edges_per_cpu_clock=8+2*extra, wave_sha256=sha((directory/'waves.vcd').read_bytes()),
                                   fninit_public_edges=analyze(directory/'waves.vcd'))
        steps.append(dict(name=name, log_sha256=sha(log), exit_code=run.returncode, expected_rejection=change is not None))
    result = dict(schema='palim8087-pin-control-collisions-v1', passed=True, baselines=baselines, steps=steps, mutants_rejected=len(mutations),
                  baseline_regression=baseline_regression,
                  source_git_lf_sha256={p:sha((out/'source'/p).read_bytes()) for p in names},
                  tools_sha256={p.name:sha(p.read_bytes()) for p in (compiler, runtime)},
                  qualification='Own synthetic public pin memory, CPU prefetch/QS and alternate master. WAIT/FNINIT decoded from queued bytes during transfers; no forced internal cancellation. Conservative completion of already announced cycles is project policy, not native FNINIT per-phase abort timing qualification. No real CPU/chip or analog timing.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, baselines={name:{key:value for key,value in result.items()
                           if key!='fninit_public_edges'} for name,result in baselines.items()}, mutants_rejected=len(mutations))))


if __name__ == '__main__':
    main()
