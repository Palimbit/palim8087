# SPDX-License-Identifier: GPL-3.0-or-later
"""Regress FNSAVE of current pending state after FLDCW remasking.

Original project fixtures/bench; exact prior admission logic is a negative
control. This does not qualify native sticky-IR or FNINIT bus-abort timing.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = '2b3d5c88a58f3513fdf46cd3aed5a50a06c35ba3'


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
    sources = sorted(path.relative_to(ROOT).as_posix() for path in (ROOT/'rtl').rglob('*.sv'))
    sources += ['sim/context_instruction_tb.sv', 'tools/check_remasked_saves.py', 'verification/context_reference.py']
    for name in sources:
        dest = out/'source'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
    sys.path.insert(0, str(out/'source/verification'))
    from context_reference import fixtures
    cases = fixtures()
    vectors = out/'vectors.hex'
    physical = out/'physical.hex'
    vectors.write_text(''.join(f'{int.from_bytes(i,"little"):0188x}\n' for i,_ in cases), encoding='ascii', newline='\n')
    physical.write_text(''.join(f'{int.from_bytes(i,"little"):0160x}\n' for _,i in cases), encoding='ascii', newline='\n')
    mutations = {
        'FLDCW-clears-IR': ('rtl/palim8087_control_state.sv',
            'interrupt_pending<=interrupt_pending |', "interrupt_pending<=(operation==4'd5 ? 1'b0 : interrupt_pending) |"),
        'omit-post-save-INIT': ('rtl/palim8087_numeric_slice.sv',
            'else if(!saved_context_load) state<=CONTEXT_POST;', 'else if(!saved_context_load) state<=REPORT;'),
        'INIT-before-last-ack': ('rtl/palim8087_numeric_slice.sv',
            'CONTEXT_WAIT: if(context_response_valid) begin',
            'CONTEXT_WAIT: if(context_memory_write_valid && context_memory_word_index==46) state<=CONTEXT_POST; else if(context_response_valid) begin'),
        'advance-without-ready': ('rtl/palim8087_context_transfer.sv',
            'wire advance_save=memory_write_valid && memory_write_ready && context_full &&',
            'wire advance_save=memory_write_valid && context_full &&'),
        'erase-snapshot-IR': ('rtl/palim8087_context_slice.sv',
            '.control_word(control_word),.status_word(status_word),.tag_word(tag_word),',
            ".control_word(control_word),.status_word(status_word & 16'hff7f),.tag_word(tag_word),"),
    }
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    steps = []
    baseline_sha = None
    historical_bench_sha = None
    for name, change in [('current', None), ('prior-admission', 'baseline'),
                         ('historical-phase-poll', 'historical'), *mutations.items()]:
        folder = out/name
        folder.mkdir()
        rtl = [out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change in ('baseline', 'historical'):
                path = 'rtl/palim8087_context_slice.sv'
                blob = subprocess.check_output(['git', '-c', 'safe.directory='+ROOT.as_posix(), 'show', BASE+':'+path], cwd=ROOT)
                baseline_sha = sha(blob)
            else:
                path, old, new = change
                text = (out/'source'/path).read_text(encoding='utf-8')
                assert text.count(old) == 1, (name, text.count(old))
                blob = text.replace(old, new).encode()
            replacement = folder/Path(path).name
            replacement.write_bytes(blob)
            rtl = [replacement if r == out/'source'/path else r for r in rtl]
        image = folder/'sim.vvp'
        bench = out/'source/sim/context_instruction_tb.sv'
        focus = ['-Pcontext_instruction_tb.REMASK_ONLY=1']
        if change == 'historical':
            bench = folder/'context_instruction_tb.sv'
            blob = subprocess.check_output(['git', '-c', 'safe.directory='+ROOT.as_posix(),
                                            'show', BASE+':sim/context_instruction_tb.sv'], cwd=ROOT)
            bench.write_bytes(blob)
            historical_bench_sha = sha(blob)
            focus = []
        command = [str(compiler), '-g2012', '-s', 'context_instruction_tb',
                   *focus, '-o', str(image), *map(str,rtl), str(bench)]
        compiled = subprocess.run(command, capture_output=True, env=env, timeout=120)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode == 0, str(folder/'compile.log')
        run = subprocess.run([str(runtime), str(image), '+vectors='+str(vectors), '+physical='+str(physical)],
                             capture_output=True, env=env, timeout=180)
        log = run.stdout+run.stderr
        (folder/'run.log').write_bytes(log)
        row = dict(name=name, exit_code=run.returncode, log_sha256=sha(log), expected_rejection=bool(change))
        if change:
            assert run.returncode != 0 and b'FATAL' in log, 'undetected '+name
            if change == 'historical':
                assert b'reach instruction cancellation phase' in log
            row['failure'] = log.decode(errors='replace').splitlines()[0]
        else:
            match = re.search(rb'PASS remasked saves: (\d+) checks, (\d+) cases', log)
            assert run.returncode == 0 and match, log.decode(errors='replace')
            row.update(checks=int(match[1]), cases=int(match[2]))
            assert row['cases'] == 882
        steps.append(row)
    result = dict(schema='palim8087-remasked-saves-v1', passed=True, base_commit=BASE,
        baseline_context_slice_git_sha256=baseline_sha, steps=steps, mutants_rejected=len(mutations),
        historical_bench_git_sha256=historical_bench_sha,
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},
        fixture_sha256={p.name:sha(p.read_bytes()) for p in [vectors, physical]},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler, runtime]},
        qualification='Original project word-level context fixtures. Six isolated flags x64 masks x2 IEM plus57 mixed flag sets fully remasked x2 IEM, all8 TOPs; post-save effects wait for final accepted word and enabled retirement. Restore admission unchanged. No native hardware, pin edge or electrical qualification.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, cases=steps[0]['cases'], checks=steps[0]['checks'], mutants_rejected=len(mutations), prior_admission_rejected=True)))


if __name__ == '__main__':main()
