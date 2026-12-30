# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare rejected-header RQ/GT returns using a frozen public-pin bench."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import subprocess
from check_pin_cadence import ROOT, SIGNALS, frames, sha, wordwise_bench

BASE = 'c929b0a5bbf912b700fd1969ea89d60608695e84'


def analyze(path):
    previous, falls, granted = {}, 0, False
    cycles, releases, current_cycles = [], [], []
    last_t4 = None
    for time, row in frames(path):
        if row.get('clk') == 1 and previous.get('clk') == 0 and row.get('cpu_fall') == 1:
            falls += 1
        if row.get('cpu_gt') == 1 and previous.get('cpu_gt') == 0:
            granted = True
        if not row.get('initialize'):
            if row.get('controller_ale') == 1 and previous.get('controller_ale') == 0:
                assert row.get('cpu_fall') == 1
                cycle = dict(command=row['commands'], address=(row['a_status_out'] << 16) | row['ad_out'])
                cycles.append(cycle)
                current_cycles.append(cycle)
            if any(row.get(pin) == 1 and previous.get(pin) == 0 for pin in ('controller_mrdc_n', 'controller_mwtc_n')):
                assert row.get('cpu_fall') == 1
                last_t4 = falls
            if row.get('rq0_drive_low') == 1 and previous.get('rq0_drive_low') == 0 and granted:
                assert last_t4 is not None and current_cycles and row.get('cpu_fall') == 1
                releases.append(dict(command=row['commands'], rejected=not bool(row['normal_return']),
                                     clocks_after_t4=falls-last_t4-1, physical_cycles=len(current_cycles)))
                granted = False
                current_cycles = []
        previous = row
    assert not granted and not current_cycles
    rejected = [r for r in releases if r['rejected']]
    assert len(rejected) == 17 and len({r['command'] for r in rejected}) == 17
    return dict(cycles=cycles, releases=releases, rejected=rejected,
                rejected_histogram=dict(sorted(Counter(r['clocks_after_t4'] for r in rejected).items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        parser.error('new build directory required')
    out.mkdir(parents=True)
    git = ['git', '-c', 'safe.directory='+ROOT.as_posix()]
    def original(name):
        return subprocess.check_output(git+['show', BASE+':'+name], cwd=ROOT)
    names = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))
    original_bench = original('sim/pin_slice_tb.sv')
    injection = 'initial begin\n        $dumpfile("waves.vcd");\n        $dumpvars(0,'+','.join(SIGNALS.split())+',normal_return);'
    assert original_bench.count(b'initial begin') == 1
    bench = out/'bench.sv'
    bench.write_text(wordwise_bench(original_bench.decode().replace('initial begin', injection)),encoding='utf-8',newline='\n')
    baseline_names=subprocess.check_output(git+['ls-tree','-r','--name-only',BASE,'rtl'],cwd=ROOT).decode().splitlines()
    baseline_names=[name for name in baseline_names if name.endswith('.sv') and name.count('/')==1]
    import sys
    sys.path.insert(0, str(ROOT/'verification'))
    from context_reference import fixtures
    cases = fixtures()
    vectors = out/'vectors.hex'
    vectors.write_text(''.join(f'{int.from_bytes(cases[t*32+g*4][0],"little"):0188x}\n' for t in range(8) for g in range(4)), encoding='ascii')
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    results, source_maps, traces = {}, {}, {}
    for label in ('baseline', 'current', 'disabled-termination'):
        snapshot = out/label/'source'
        snapshot.mkdir(parents=True)
        hashes = {}
        for name in (baseline_names if label=='baseline' else names):
            data = original(name) if label == 'baseline' else (ROOT/name).read_bytes().replace(b'\r\n', b'\n')
            if label == 'disabled-termination' and name == 'rtl/palim8087_pin_slice.sv':
                old = b'wire physical_last_cycle=last_cycle || rejected_last_cycle;'
                assert data.count(old) == 1
                data = data.replace(old, b'wire physical_last_cycle=last_cycle;')
            (snapshot/Path(name).name).write_bytes(data)
            hashes[name] = sha(data)
        source_maps[label] = hashes
        results[label] = {}
        for mode in ([0] if label == 'disabled-termination' else [0, 1]):
            directory = out/label/str(mode)
            directory.mkdir()
            image = directory/'sim.vvp'
            compile = subprocess.run([str(compiler), '-g2012', *([] if label=='baseline' else ['-DPALIM8087_WORDWISE_COMPAT','-DPALIM8087_CONTEXT_BUSY']), '-s', 'pin_slice_tb', '-Ppin_slice_tb.MODE_8088='+str(mode),
                                      '-o', str(image), *map(str, sorted(snapshot.glob('*.sv'))), str(bench)], capture_output=True, env=env, timeout=120)
            (directory/'compile.log').write_bytes(compile.stdout+compile.stderr)
            assert compile.returncode == 0, str(directory/'compile.log')
            run = subprocess.run([str(runtime), str(image), '+vectors='+str(vectors)], cwd=directory, capture_output=True, env=env, timeout=120)
            log = run.stdout+run.stderr
            (directory/'run.log').write_bytes(log)
            assert run.returncode == 0 and b'PASS pin slice' in log, str(directory/'run.log')
            decoded = analyze(directory/'waves.vcd')
            measured = [int(value) for value in re.findall(rb'REJECT_RETURN header=\d+ clocks_after_t4=(\d+)', log)]
            assert measured == [r['clocks_after_t4'] for r in decoded['rejected']]
            (directory/'decoded.json').write_text(json.dumps(decoded, indent=2)+'\n', encoding='utf-8', newline='\n')
            traces[(label, str(mode))] = decoded
            results[label][str(mode)] = dict(physical_cycles=len(decoded['cycles']), leases=len(decoded['releases']),
                                            rejected_histogram=decoded['rejected_histogram'], rejected_returns=decoded['rejected'],
                                            wave_sha256=sha((directory/'waves.vcd').read_bytes()), log_sha256=sha(log),
                                            decoded_sha256=sha((directory/'decoded.json').read_bytes()), functional_bench_passed=True)
    for mode in ('0', '1'):
        before, after = traces[('baseline', mode)], traces[('current', mode)]
        assert before['cycles'] == after['cycles']
        assert len(before['releases']) == len(after['releases'])
        assert before['rejected_histogram'] == {3:17} and after['rejected_histogram'] == {1:17}
        assert [r for r in before['releases'] if not r['rejected']] == [r for r in after['releases'] if not r['rejected']]
    mutant = traces[('disabled-termination', '0')]
    assert mutant['cycles'] == traces[('current', '0')]['cycles'] and mutant['rejected_histogram'] == {3:17}
    dependencies = ['tools/check_rejected_return.py', 'tools/check_pin_cadence.py', 'verification/context_reference.py']
    result = dict(schema='palim8087-rejected-return-waves-v1', passed=True, baseline_commit=BASE, bench_commit=BASE,
                  current_packing_profile='PACK_ODD_BURSTS=0 explicitly selected for historical wordwise comparison; default packed odd rejection tested in current pin suite',
                  baseline_bench_sha256=sha(original_bench), instrumented_bench_sha256=sha(bench.read_bytes()),
                  source_git_lf_sha256={**source_maps['current'], **{p:sha((ROOT/p).read_bytes().replace(b'\r\n',b'\n')) for p in dependencies}},
                  baseline_sources_sha256=source_maps['baseline'], fixture_sha256=sha(vectors.read_bytes()), results=results,
                  tools_sha256={p.name:sha(p.read_bytes()) for p in (compiler, runtime)},
                  qualification='Own synthetic frozen74-command dual-width pin bench and public-wave decoder. Same stimuli/data/address sequence and leases,17 rejected returns3->1 after T4 per width; disabled termination is functionally passing but slow. Internal complete-validation/ack ordering and held logical header are checked separately in current pin suite. Fixed service ratio8, no original malformed-image or electrical timing qualification.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, results=results)))


if __name__ == '__main__':
    main()
