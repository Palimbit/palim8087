# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare public bus waves before and after complete-header validation in T4."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = '5b48ee2d12c46bf0599452d03bdb287127415b69'
BENCH_BASE = '41bd3f049422711fe23edd378d6606c59a8f3540'
SIGNALS = ('clk initialize cpu_rise cpu_fall ready_pin ad_out ad_oe '
           'a_status_out status_out status_oe controller_ale controller_mrdc_n '
           'controller_mwtc_n rq0_drive_low cpu_gt commands response_valid response_ready')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def context_busy_bench(text):
    """Keep frozen stimuli; distinguish active B from snapshot metadata only.

    Old RTL keeps its exact assertion. Current RTL also requires BUSY/B held
    during the paused rejection; every other architectural bit stays checked.
    """
    lines = [line for line in text.splitlines() if '"paused rejection preserves all architectural metadata"' in line]
    if not lines:return text  # Older 47-command bench has no paused rejection.
    assert len(lines) == 1
    old = lines[0]
    current = old.replace('control_word,status_word,status_defined_mask', "control_word,(status_word & 16'h7fff),status_defined_mask")
    assert current != old
    replacement = ('`ifdef PALIM8087_CONTEXT_BUSY\n'
                   '                check(busy && status_word[15],"paused context BUSY/B remains asserted");\n'+
                   current+'\n`else\n'+old+'\n`endif')
    return text.replace(old,replacement)


def wordwise_bench(text):
    """Select old packing explicitly when reproducing frozen historical counts."""
    old='palim8087_pin_slice #(.CPU_8088(MODE_8088))'
    assert text.count(old)==1
    return context_busy_bench(text.replace(old, 'palim8087_pin_slice #(.CPU_8088(MODE_8088)\n'
                        '`ifdef PALIM8087_WORDWISE_COMPAT\n,.PACK_ODD_BURSTS(1\'b0)\n`endif\n)')
                        )


def frames(path):
    """Resolve all delta changes at one timestamp; no dependency on DUT internals."""
    names, values, time = {}, {}, None
    for line in path.read_text(encoding='ascii').splitlines():
        if line.startswith('$var '):
            fields = line.split()
            names[fields[3]] = fields[4]
        elif line.startswith('#'):
            if time is not None:
                yield time, values.copy()
            time = int(line[1:])
        elif line and not line.startswith('$') and time is not None:
            if line[0] in 'bB':
                value, key = line[1:].split()
            elif line[0] in '01xz':
                value, key = line[0], line[1:]
            else:
                continue
            if key in names:
                values[names[key]] = None if any(c in value.lower() for c in 'xz') else int(value, 2)
    if time is not None:
        yield time, values.copy()


def analyze(path, mode):
    previous, fall, granted = {}, 0, False
    cycles, releases, split_gaps, interword_gaps, announcements = [], [], [], [], []
    interword_rows = []
    last_cycle, pending, since_grant = None, None, []
    for time, row in frames(path):
        changed = lambda name: row.get(name) != previous.get(name)
        if row.get('clk') == 1 and previous.get('clk') == 0 and row.get('cpu_fall') == 1:
            fall += 1
        if row.get('cpu_gt') == 1 and previous.get('cpu_gt') == 0:
            granted = True
        if not row.get('initialize'):
            if changed('status_out') and row.get('status_out') in (5, 6):
                assert row.get('cpu_rise') == 1, 'status must announce on rise'
                announcements.append(dict(time_ps=time, fall=fall))
            if row.get('controller_ale') == 1 and previous.get('controller_ale') == 0:
                assert row.get('cpu_fall') == 1 and row['ad_oe'] == 65535
                assert announcements and announcements[-1]['fall'] == fall-1, 'pre-T1 announcement'
                address = (row['a_status_out'] << 16) | row['ad_out']
                cycle = dict(command=row['commands'], t1_fall=fall, address=address, time_ps=time)
                if pending:
                    assert address == (pending['address']+1) % (1 << 20)
                    split_gaps.append(fall-pending['t1_fall'])
                    pending = None
                else:
                    if last_cycle and last_cycle['command'] == row['commands']:
                        interword_gaps.append(fall-last_cycle['t1_fall'])
                        interword_rows.append(dict(command=row['commands'], previous_address=last_cycle['address'],
                                                   address=address, clocks=fall-last_cycle['t1_fall']))
                    if mode or address & 1:
                        pending = cycle
                cycles.append(cycle)
                since_grant.append(cycle)
                last_cycle = cycle
            if any(row.get(pin) == 1 and previous.get(pin) == 0
                   for pin in ('controller_mrdc_n', 'controller_mwtc_n')):
                assert cycles and row.get('cpu_fall') == 1
                assert 't4_start_fall' not in cycles[-1]
                cycles[-1]['t4_start_fall'] = fall
                assert fall-cycles[-1]['t1_fall'] == 3, 'zero-wait T1/T2/T3 duration'
            if row.get('rq0_drive_low') == 1 and previous.get('rq0_drive_low') == 0 and granted:
                assert since_grant and not pending and 't4_start_fall' in cycles[-1]
                releases.append(dict(command=row['commands'], release_fall=fall,
                                     last_t4_end_fall=cycles[-1]['t4_start_fall']+1,
                                     gap_clocks=fall-cycles[-1]['t4_start_fall']-1,
                                     physical_cycles=len(since_grant)))
                granted, since_grant = False, []
        previous = row
    assert cycles and releases and split_gaps and not granted and not pending
    histogram = lambda seq: dict(sorted(Counter(seq).items()))
    return dict(physical_cycles=len(cycles), leases=len(releases),
                split_t1_distance_clocks=histogram(split_gaps),
                interword_t1_distance_clocks=histogram(interword_gaps),
                release_after_t4_end_clocks=histogram(r['gap_clocks'] for r in releases),
                nonconsecutive_interword_intervals=[r for r in interword_rows if r['clocks']>4],
                releases=releases, cycles=cycles)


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
    def original(path, commit=BASE):
        return subprocess.run(git+['show', commit+':'+path], cwd=ROOT, capture_output=True, check=True).stdout
    paths = subprocess.run(git+['ls-tree', '-r', '--name-only', BASE, 'rtl'], cwd=ROOT,
                           capture_output=True, check=True).stdout.decode().splitlines()
    baseline_paths = [p for p in paths if p.endswith('.sv') and p.count('/') == 1]
    paths = sorted(set(baseline_paths) | {p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv')})
    baseline_bench = original('sim/pin_slice_tb.sv', BENCH_BASE).decode()
    injection = 'initial begin\n        $dumpfile("waves.vcd");\n        $dumpvars(0,'+', '.join(SIGNALS.split())+');'
    assert baseline_bench.count('initial begin') == 1
    bench = out/'bench.sv'
    bench.write_text(wordwise_bench(baseline_bench.replace('initial begin', injection)), encoding='utf-8', newline='\n')
    sys.path.insert(0, str(ROOT/'verification'))
    from context_reference import fixtures
    cases = fixtures()
    vectors = out/'vectors.hex'
    vectors.write_text(''.join(f'{int.from_bytes(cases[t*32+g*4][0],"little"):0188x}\n'
                               for t in range(8) for g in range(4)), encoding='ascii')
    suffix = '.exe' if os.name == 'nt' else ''
    compiler = args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime = compiler.with_name('vvp'+suffix)
    env = os.environ.copy()
    env['PATH'] = str(compiler.parent)+os.pathsep+env.get('PATH', '')
    results, sources = {}, {}
    for label in ('baseline', 'current'):
        snapshot = out/label/'source'
        snapshot.mkdir(parents=True)
        hashes = {}
        for p in (baseline_paths if label=='baseline' else paths):
            data = original(p) if label == 'baseline' else (ROOT/p).read_bytes().replace(b'\r\n', b'\n')
            (snapshot/Path(p).name).write_bytes(data)
            hashes[p] = sha(data)
        sources[label] = hashes
        results[label] = {}
        for mode in (0, 1):
            directory = out/label/str(mode)
            directory.mkdir()
            image = directory/'sim.vvp'
            command = [str(compiler), '-g2012', *(['-DPALIM8087_WORDWISE_COMPAT','-DPALIM8087_CONTEXT_BUSY'] if label=='current' else []), '-s', 'pin_slice_tb', '-Ppin_slice_tb.MODE_8088='+str(mode),
                       '-o', str(image), *map(str, sorted(snapshot.glob('*.sv'))), str(bench)]
            compiled = subprocess.run(command, capture_output=True, env=env, timeout=120)
            (directory/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
            assert compiled.returncode == 0, str(directory/'compile.log')
            run = subprocess.run([str(runtime), str(image), '+vectors='+str(vectors)], cwd=directory,
                                 capture_output=True, env=env, timeout=120)
            (directory/'run.log').write_bytes(run.stdout+run.stderr)
            assert run.returncode == 0 and b'PASS pin slice' in run.stdout, str(directory/'run.log')
            waves = directory/'waves.vcd'
            analyzed = analyze(waves, mode)
            (directory/'decoded.json').write_text(json.dumps(analyzed, indent=2)+'\n', encoding='utf-8')
            excluded = ('cycles','releases','nonconsecutive_interword_intervals') if label=='baseline' else ('cycles','releases')
            results[label][str(mode)] = {k:v for k,v in analyzed.items() if k not in excluded}
            results[label][str(mode)].update(wave_sha256=sha(waves.read_bytes()),
                                             log_sha256=sha(run.stdout+run.stderr))
    for mode in ('0', '1'):
        before, after = results['baseline'][mode], results['current'][mode]
        assert before['physical_cycles'] == after['physical_cycles'] and before['leases'] == after['leases']
        assert set(before['split_t1_distance_clocks']) == {4}
        assert set(after['split_t1_distance_clocks']) == {4}
        assert before['interword_t1_distance_clocks'] == {4:142,5:1}
        assert after['interword_t1_distance_clocks'] == {4:143}
        assert after['nonconsecutive_interword_intervals'] == []
        assert set(before['release_after_t4_end_clocks']) == {1}
        assert set(after['release_after_t4_end_clocks']) == {1}
    # Performance defects must still pass the functional bench. The public
    # waveform measurement, rather than a hang or corrupted data, detects them.
    mutations = {
        'disabled-complete-header-check': [('rtl/palim8087_numeric_memory_slice.sv','assign memory_header_validated=header_candidate',"assign memory_header_validated=1'b0 && header_candidate")],
        'disabled-preparation': [('rtl/palim8087_pin_word_bridge.sv','assign prepare_valid=healthy',"assign prepare_valid=1'b0 && healthy")],
        'disabled-write-preparation': [('rtl/palim8087_pin_word_bridge.sv','assign prepare_valid=healthy','assign prepare_valid=!write_mode && healthy')],
        'disabled-packet-write-preview': [('rtl/palim8087_numeric_memory_slice.sv','assign memory_next_write=PREPARE_WRITES','assign memory_next_write=saved_context && PREPARE_WRITES')],
        'disabled-context-write-preview': [('rtl/palim8087_numeric_memory_slice.sv','assign memory_next_write=PREPARE_WRITES','assign memory_next_write=!saved_context && PREPARE_WRITES')],
        'disabled-local-RAM-preview': [('rtl/palim8087_context_transfer.sv','wire look_request=PREPARE_WRITES',"wire look_request=1'b0 && PREPARE_WRITES")],
    }
    detected = {}
    for label, changes in mutations.items():
        directory = out/'mutants'/label
        directory.mkdir(parents=True)
        texts = {p:(out/'current/source'/Path(p).name).read_text(encoding='utf-8') for p in paths}
        for path, old, new in changes:
            assert texts[path].count(old) == 1, (label,path,old)
            texts[path] = texts[path].replace(old,new)
        rtl = []
        for path, data in texts.items():
            target = directory/Path(path).name
            target.write_text(data,encoding='utf-8',newline='\n')
            rtl.append(str(target))
        image = directory/'sim.vvp'
        command = [str(compiler),'-g2012','-DPALIM8087_WORDWISE_COMPAT','-DPALIM8087_CONTEXT_BUSY','-s','pin_slice_tb','-o',str(image),*rtl,str(bench)]
        compiled = subprocess.run(command,capture_output=True,env=env,timeout=120)
        (directory/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
        assert compiled.returncode == 0, str(directory/'compile.log')
        run = subprocess.run([str(runtime),str(image),'+vectors='+str(vectors)],cwd=directory,capture_output=True,env=env,timeout=120)
        (directory/'run.log').write_bytes(run.stdout+run.stderr)
        assert run.returncode == 0 and b'PASS pin slice' in run.stdout, str(directory/'run.log')
        measured = analyze(directory/'waves.vcd',0)
        assert measured['physical_cycles'] == results['current']['0']['physical_cycles']
        assert measured['leases'] == results['current']['0']['leases']
        assert measured['split_t1_distance_clocks'] == {4:39} and measured['release_after_t4_end_clocks'] == {1:29}
        assert measured['interword_t1_distance_clocks'] != {4:143}, 'undetected '+label
        detected[label] = dict(functional_bench_passed=True, interword_t1_distance_clocks=measured['interword_t1_distance_clocks'],
                               log_sha256=sha(run.stdout+run.stderr), wave_sha256=sha((directory/'waves.vcd').read_bytes()))
    result = dict(schema='palim8087-header-t4-v1', passed=True, baseline_commit=BASE, baseline_bench_commit=BENCH_BASE,
                  current_packing_profile='PACK_ODD_BURSTS=0 explicitly selected for frozen historical wordwise comparison; default packed odd path tested separately',
                  results=results, source_git_lf_sha256=sources['current'], baseline_sources_sha256=sources['baseline'],
                  performance_mutants_detected=detected,
                  tool_source_sha256=sha(Path(__file__).read_bytes().replace(b'\r\n',b'\n')),
                  baseline_bench_sha256=sha(original('sim/pin_slice_tb.sv',BENCH_BASE)), instrumented_bench_sha256=sha(bench.read_bytes()),
                  fixture_sha256=sha(vectors.read_bytes()), tools_sha256={p.name:sha(p.read_bytes()) for p in (compiler,runtime)},
                  qualification='Own synthetic zero-wait digital pin waves; independent public-signal decoder, not independent hardware captures. Complete captured-header validation during final T4 authorizes payload preparation; logical HEADER retirement and byte/word acknowledgements retain their existing path. Internal validation order is checked separately by pin_slice_tb, not by this public-wave parser. T4 hold, split cadence and normal release retained. Observed four-clock transfers are project results at a fixed service ratio, not independently qualified native schedules. Arbitrary service ratios, native timing and electrical behavior remain unqualified.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True, results=results,performance_mutants_detected=detected)))


if __name__ == '__main__':
    main()
