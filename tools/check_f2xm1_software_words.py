# SPDX-License-Identifier: GPL-3.0-or-later
"""Check RTL against the exact model and separately against E8087 observations."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, source_hashes
from probe_f2xm1_software_words import ARCHIVES

from f2xm1_software_words_reference import stages
from f2xm1_reduced_software_reference import evaluate as evaluate_pc

DUT = 'rtl/experimental/palim8087_f2xm1_software_words.sv'
REDUCER = 'rtl/experimental/palim8087_exponential_reduce.sv'
BENCH = 'sim/f2xm1_software_words_tb.sv'
S = 1 << 63
MAX_ARG = 0x3FFE8000000000000000


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ('iverilog-bin', 'verilator-bin', 'runtime-bin', 'output', 'capture', 'adjacent', 'independent'):
        parser.add_argument('--'+option, required=True, type=Path)
    parser.add_argument('--pc24-capture', type=Path)
    parser.add_argument('--pc53-capture', type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        parser.error('new output directory under build required')
    output.mkdir(parents=True)

    capture = json.loads(args.capture.read_bytes())
    assert capture['passed'] and not capture['native_capture']
    assert source_hashes(capture['source_git_lf_sha256']) == capture['source_git_lf_sha256']
    plan = [{k: row[k] for k in ('angle', 'rc', 'cw', 'predicted', 'factors')}
            for row in capture['results']]
    assert hashlib.sha256(canonical_json(plan)).hexdigest() == capture['plan_sha256']
    groups = {}
    paths = {args.capture, args.adjacent, args.independent}

    previous = {}
    for name in ARCHIVES:
        path = ROOT/'evidence'/f'{name}.json'
        paths.add(path)
        for row in json.loads(path.read_bytes())['results']:
            raw = int(row['angle'], 16)
            if row['pc'] == 3 and row['rc'] == 0 and 16320 <= raw >> 64 <= 16382:
                expected = int(row['result'], 16)
                assert previous.get(raw, expected) == expected
                previous[raw] = expected
    assert len(previous) == 2322
    groups['archived'] = previous

    adjacent = json.loads(args.adjacent.read_bytes())
    assert adjacent['passed'] and source_hashes(adjacent['source_git_lf_sha256']) == adjacent['source_git_lf_sha256']
    assert all(int(row['angle'], 16) in previous for row in adjacent['plan']['requests'] if row['previous'])
    groups['new-neighbors'] = {int(row['angle'], 16): int(adjacent['results'][row['angle']]['result'], 16)
                              for row in adjacent['plan']['requests'] if row['previous'] is None}

    separate = json.loads(args.independent.read_bytes())
    assert separate['passed'] and source_hashes(separate['source_git_lf_sha256']) == separate['source_git_lf_sha256']
    groups['stratified'] = {int(raw, 16): int(row['result'], 16) for raw,row in separate['results'].items()}
    groups['fresh-rc0'] = {int(row['angle'], 16): int(row['observed'], 16)
                           for row in capture['results'] if row['rc'] == 0}

    records = {}
    for label, group in groups.items():
        for raw, expected in group.items():
            assert records.get(raw, (expected, 0)) == (expected, 0), (label, raw)
            model = stages(raw)
            assert model['output'] == expected, (label, f'{raw:020x}', model, f'{expected:020x}')
            records[raw] = (expected, 0)

    unique_observed = len(records)

    # Add model-only edges, out-of-domain inputs and both signs of zero.
    control = Counter()
    for raw in (0, 1 << 79, MAX_ARG):
        records.setdefault(raw, (raw if raw != MAX_ARG else stages(raw)['output'], 0))
    for raw in (1, S, (1 << 79) | MAX_ARG, MAX_ARG+1, 0x3FFF8000000000000000,
                0x7FFF8000000000000000, 0x7FFFC000000000000000,
                0x00018000000000000000, 0x3FF80000000000000000):
        records[raw] = (0, 1)
    rng = Random(0x8087_6633)
    for _ in range(512):
        raw = (rng.randrange(16320,16382) << 64) | S | rng.getrandbits(63)
        records.setdefault(raw, (stages(raw)['output'], 0))

    order = [MAX_ARG, *(raw for raw in sorted(records) if raw != MAX_ARG)]
    frames = [(0, raw, *records[raw]) for raw in order]
    reduced_counts = {}
    extra_hashes = {}
    for pc, selector, path in ((0, 1, args.pc24_capture), (2, 2, args.pc53_capture)):
        if not path:
            continue
        paths.add(path)
        precision = json.loads(path.read_bytes())
        assert precision['passed'] and not precision['native_capture']
        hashes = precision['source_git_lf_sha256']
        assert source_hashes(hashes)==hashes
        extra_hashes.update(hashes)
        observed = {}
        for row in precision['results']:
            if row['pc']!=pc:
                continue
            raw, output_word = (int(row[k],16) for k in ('raw','observed'))
            assert evaluate_pc(raw,pc)[0]==output_word and observed.setdefault(raw,output_word)==output_word
        assert observed
        reduced_counts[pc] = len(observed)
        frames += [(selector,raw,result,0) for raw,result in sorted(observed.items())]
        frames += [(selector,0,0,0),(selector,1<<79,1<<79,0),(selector,MAX_ARG+1,0,1)]
    fixture = output/'vectors.hex'
    fixture.write_text(''.join(f'{((selector<<161)|(raw<<81)|(result<<1)|bad):041x}\n'
                               for selector,raw,result,bad in frames), encoding='ascii', newline='\n')

    source_paths = [DUT, REDUCER, BENCH, 'tools/build_storage.py', 'tools/check_f2xm1_software_words.py']
    hashes = source_hashes([*source_paths, *capture['source_git_lf_sha256'], *extra_hashes])
    frozen = output/'source'
    for name in source_paths:
        dest = frozen/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes((ROOT/name).read_bytes())

    exe = '.exe' if os.name == 'nt' else ''
    iv = args.iverilog_bin.resolve()/('iverilog'+exe)
    vvp = iv.with_name('vvp'+exe)
    lint = args.verilator_bin.resolve()/('verilator_bin'+exe)
    env = dict(os.environ)
    env['PATH'] = os.pathsep.join([str(args.runtime_bin.resolve()), str(iv.parent), env.get('PATH','')])
    env['VERILATOR_ROOT'] = str(lint.parent.parent/'share/verilator')

    def run(name, command):
        row = subprocess.run(command, capture_output=True, env=env, timeout=300)
        log = output/(name+'.log')
        log.write_bytes(row.stdout+row.stderr)
        assert row.returncode == 0, str(log)
        return row.stdout, dict(command=list(map(str,command)), log_sha256=sha(log), exit_code=row.returncode)

    enabled = [label for label, flag in (('PC24',args.pc24_capture),('PC53',args.pc53_capture)) if flag]
    lint_parameters = [f"-GENABLE_{label}=1'b1" for label in enabled]
    parameters = [f'-Pf2xm1_software_words_tb.ENABLE_{label}=1' for label in enabled]
    _, lint_result = run('lint', [lint,'--lint-only','-Wall','--top-module','palim8087_f2xm1_software_words',*lint_parameters,
                                        frozen/DUT, frozen/REDUCER])
    image = output/'sim.vvp'
    _, compile_result = run('compile',[iv,'-g2012','-Wall','-s','f2xm1_software_words_tb',*parameters,'-o', image,
                                               frozen/DUT, frozen/REDUCER, frozen/BENCH])
    stdout, sim_result = run('simulate',[vvp,image,'+vectors='+str(fixture),'+count='+str(len(frames))])
    match = re.search(rb'PASS F2XM1 software words: (\d+) checks, (\d+) vectors and (\d+) cancellation stages', stdout)
    assert match and int(match[2])==len(frames) and int(match[3])==12
    for row in capture['results']:
        control[row['rc'], row['observed']==row['predicted']]+=1
    assert source_hashes(hashes) == hashes
    result = dict(schema='palim8087-f2xm1-software-words-rtl-v1', passed=True,
                  vectors=len(frames), unique_observed=unique_observed, pc24_observed_arguments=reduced_counts.get(0,0), pc53_observed_arguments=reduced_counts.get(2,0), checks=int(match[1]), init_stages=int(match[3]),
                  pc3_rc0_observations={label:len(group) for label,group in groups.items()},
                  control_capture_comparisons={str(key):total for key,total in sorted(control.items())},
                  rtl_compared_control_word='03FF', pc24_enable_tested=bool(args.pc24_capture), native_capture=False, original_timing=False,
                  default_isa_changed=False, sources_sha256=hashes, fixture_sha256=sha(fixture),
                  inputs_sha256={str(p):sha(p) for p in sorted(paths)}, lint=lint_result,
                  compile=compile_result, simulate=sim_result)
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(stdout.decode(errors='replace'), end='')


if __name__ == '__main__':
    main()
