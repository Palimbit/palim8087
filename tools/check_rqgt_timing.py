# SPDX-License-Identifier: GPL-3.0-or-later
"""Check acquisition, relay and exceptional return using own sampled pin peers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from check_pin_cadence import frames

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        parser.error('new build directory required')
    out.mkdir(parents=True)
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    sha = lambda data: hashlib.sha256(data).hexdigest()
    names = ['rtl/palim8087_rqgt.sv', 'rtl/palim8087_pin_word_master.sv',
             'rtl/palim8087_cpu_pin_sampler.sv', 'sim/rqgt_timing_tb.sv', 'tools/check_rqgt_timing.py',
             'tools/check_pin_cadence.py']
    texts = {}
    for name in names:
        target = out/'source'/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
        texts[name] = target.read_text(encoding='utf-8')
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    mutations = {
        'extra-acquisition-clock': ('if(state==GUARD || (state==RECLAIM && need_bus))state<=SELF;',
                                    'if(state==RECLAIM && need_bus)state<=SELF;'),
        'early-acquisition': ('state<=forwarded ? FWD1 : GUARD;', 'state<=forwarded ? FWD1 : SELF;'),
        'extra-reclaim-clock': ('if(state==GUARD || (state==RECLAIM && need_bus))state<=SELF;',
                               'if(state==GUARD)state<=SELF;'),
        'three-clock-relay': ('FWD1:begin state<=GRANT_OTHER;',
                             "FWD1:state<=4'd12;\n                    4'd12:begin state<=GRANT_OTHER;"),
        'early-relayed-grant': ('state<=forwarded ? FWD1 : GUARD;', 'state<=forwarded ? GRANT_OTHER : GUARD;'),
        'late-CPU-observation': (' || state==DEAD)', ')'),
        'early-CPU-observation': (' || state==DEAD)', ' || state==DEAD || state==RELEASE)'),
        'early-terminal-release': ('else if(!need_bus)state<=RELEASE_DELAY;', 'else if(!need_bus)state<=RELEASE;'),
        'ignore-downstream-before-announcement': ('&& !other_pending && rq1_n', "&& 1'b1"),
    }
    # Late-acquisition mutant retains the old extra-fall transition so it is a
    # slower functional path, rather than an unknown-state/default fault.
    baselines, steps = {}, []
    runs = [(f'host{mode}-extra{extra}', mode, extra, None) for mode in (0, 1) for extra in (0, 2)]
    runs += [(name, 0, 0, change) for name, change in mutations.items()]
    for name, mode, extra, change in runs:
        directory = out/name
        directory.mkdir()
        rtl = []
        for path in names[:3]:
            data = texts[path]
            if change and path.endswith('palim8087_rqgt.sv'):
                old, new = change
                assert data.count(old) == 1, (name, old)
                data = data.replace(old, new)
                if name == 'extra-acquisition-clock':
                    data = data.replace('SELF:if(bus_safe)', 'GUARD:state<=SELF;\n                    SELF:if(bus_safe)')
                    data = data.replace('(state==SELF || state==GUARD || state==RECLAIM)', '(state==SELF || state==RECLAIM)')
                if name == 'extra-reclaim-clock':
                    data = data.replace('(state==SELF || state==GUARD || state==RECLAIM)', '(state==SELF || state==GUARD)')
            target = directory/Path(path).name
            target.write_text(data, encoding='utf-8', newline='\n')
            rtl.append(str(target))
        image = directory/'sim.vvp'
        command = [str(compiler), '-g2012', '-s', 'rqgt_timing_tb', '-Prqgt_timing_tb.MODE_8088='+str(mode),
                   '-Prqgt_timing_tb.EXTRA_SERVICE='+str(extra), '-o', str(image), *rtl,
                   str(out/'source/sim/rqgt_timing_tb.sv')]
        compiled = subprocess.run(command, capture_output=True, env=env, timeout=60)
        (directory/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode == 0, str(directory/'compile.log')
        run = subprocess.run([str(runtime), str(image)], cwd=directory, capture_output=True, env=env, timeout=60)
        log = run.stdout+run.stderr
        (directory/'run.log').write_bytes(log)
        match = re.search(rb'PASS RQGT timing: (\d+) checks, (\d+) cases', log)
        if change:
            assert run.returncode != 0 and b'FATAL' in log, 'undetected '+name
        else:
            assert run.returncode == 0 and match, log.decode(errors='replace')
            baselines[name] = dict(checks=int(match[1]), cases=int(match[2]), mode_8088=bool(mode),
                                   service_edges_per_cpu_clock=8+2*extra)
            # Resolve waveform deltas using the existing public-signal parser.
            # Only pins/CPU phases and bench case markers were dumped.
            signals = ('cpu_low', 'other_low', 'rq0_drive_low', 'rq1_drive_low',
                       'controller_ale', 'controller_mrdc_n', 'controller_mwtc_n', 'status_out')
            previous, events = {}, []
            for time, row in frames(directory/'waves.vcd'):
                if not row.get('initialize'):
                    for signal in signals:
                        if signal in previous and row.get(signal) != previous[signal]:
                            events.append(dict(time_ps=time, signal=signal, value=row[signal],
                                               cpu_rise=row.get('cpu_rise'), cpu_fall=row.get('cpu_fall'),
                                               case=row.get('test_case'), write=row.get('direction')))
                previous = row
            decoded = directory/'decoded.json'
            decoded.write_text(json.dumps(events, indent=2)+'\n', encoding='utf-8', newline='\n')
            baselines[name].update(public_events=len(events), wave_sha256=sha((directory/'waves.vcd').read_bytes()),
                                   decoded_sha256=sha(decoded.read_bytes()))
        steps.append(dict(name=name, expected_rejection=change is not None, exit_code=run.returncode,
                          log_sha256=sha(log)))
    result = dict(schema='palim8087-rqgt-timing-v1', passed=True, baselines=baselines,
                  mutants_rejected=len(mutations), steps=steps,
                  source_git_lf_sha256={name:sha((out/'source'/name).read_bytes()) for name in names},
                  tools_sha256={path.name:sha(path.read_bytes()) for path in (compiler, runtime)},
                  qualification='Own synthetic clock-aligned CPU/alternate-master peers and public bus/observation checks. Intel205835-007 pp3-91/92,3-107 define pulse widths and relay delays; input-to-output delays measured from external assertion falls. First T1 one clock after grant input ends, request/grant/release relay1/2/1. Normal/cancelled in-flight return one clock after last T4; zero-transfer return2 from accepted grant is a project recovery policy without native FNINIT qualification. First CPU cycle after return observed without padding. No real CPU/chip, analog apertures or full collision/reset qualification.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, baselines=baselines, mutants_rejected=len(mutations))))


if __name__ == '__main__':
    main()
