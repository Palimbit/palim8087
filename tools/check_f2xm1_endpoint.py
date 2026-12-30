# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay F2XM1 upper-endpoint witnesses through the sequencer and digital pins."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_f2xm1_pins import BENCH as PIN_BENCH, EXPERIMENTAL, digest, pin_driver, simulate_profiles
from check_lint import write_optional_parameter_config
from context_reference import pack_environment
from f2xm1_short_guard_reference import admission, rounding_direction
from probe_f2xm1_neighborhood import ROOT, source_hashes
from scale_nan_remainder_c2_reference import pack

SEQ_BENCH = 'sim/f2xm1_numeric_slice_tb.sv'
CHILD = 'rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv'
PARAMETERS = [f'-Pf2xm1_numeric_slice_tb.{key}=1' for key in ('EXPANDED', 'GENERAL', 'GENERAL_PC0', 'GENERAL_PC53')]
RESTORE_OLD = ("-({6'd0,fraction,3'd0}+{9'd0,fraction});", "-{6'd0,fraction,3'd0};")


def case(row, top, variant):
    raw = int(row['raw'], 16)
    cw = int(row['cw'], 16) & ~0xa0 | (0x20 if variant & 1 else 0) | (0x80 if variant & 2 else 0)
    word = admission(raw, row['pc'], row['rc'])
    direction = rounding_direction(raw, row['pc'], row['rc'], word)
    assert (f'{word:020X}' if word is not None else None) == row['candidate']
    assert direction == row['candidate_c1']
    rejected = word is None
    flags = 0 if rejected else row['observed']['flags']
    code = 1 if rejected else 2 if flags & ~cw & 63 else 0
    data = raw if rejected else int(row['observed']['result'], 16)
    value = raw
    for part, width in ((cw, 16), (data, 80), (top, 3), (flags, 6), (code, 2), (rejected, 1), (0, 1)):
        value = value << width | int(part)
    value |= 1 << 189 | int(direction is not None) << 190 | int(direction == 1) << 191
    initial_c1 = int(direction == 0)
    env = pack_environment(cw, top << 11 | initial_c1 << 9,
                           0xffff & ~(3 << (2 * top)), 0x63456, 0x7c0, 0x23456)
    image = env + raw.to_bytes(10, 'little') + bytes(70)
    pin = pack(image, 0xd9f0, data, code, flags, int(not rejected), 5,
               2 if direction == 1 else 0, 2 if direction is not None else 0)
    return value, pin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('iverilog-bin', 'verilator-bin', 'runtime-bin', 'capture', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    capture = json.loads(args.capture.read_bytes())
    assert capture['schema']=='palim8087-f2xm1-endpoint-v1' and capture['passed'] and not capture['native_capture']
    assert capture['sources_sha256']==source_hashes(capture['sources_sha256'])
    rows = capture['results']
    assert rows and len(rows)==capture['sample']
    out.mkdir(parents=True)
    rtl = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))] + EXPERIMENTAL
    rtl += ['rtl/experimental/palim8087_f2xm1_tiny_envelope.sv',
            'rtl/experimental/palim8087_fptan_software_profile.sv']
    files = [*rtl, SEQ_BENCH, PIN_BENCH, 'tools/check_f2xm1_endpoint.py', 'tools/check_f2xm1_pins.py',
             'tools/check_lint.py', 'verification/f2xm1_endpoint_reference.py',
             'verification/f2xm1_short_guard_reference.py', 'verification/f2xm1_full_narrow_reference.py']
    hashes = source_hashes(files)
    sources = out/'source'
    for name in files:
        dest = sources/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
    frames = [case(row, top, top + i)[0] for i, row in enumerate(rows) for top in range(8)]
    seq = out/'sequencer.hex'
    seq.write_text(''.join(f'{v:048x}\n' for v in frames), encoding='ascii', newline='\n')
    compiler = args.iverilog_bin/'iverilog.exe'
    vvp = args.iverilog_bin/'vvp.exe'
    lint = args.verilator_bin/'verilator_bin.exe'
    env = dict(os.environ, PATH=os.pathsep.join(map(str, (args.runtime_bin, args.iverilog_bin, os.environ.get('PATH','')))),
               VERILATOR_ROOT=str(lint.parent.parent/'share/verilator'))

    def run(name, command):
        process = subprocess.run(list(map(str, command)), env=env, capture_output=True, timeout=360)
        log = out/(name+'.log')
        log.write_bytes(process.stdout + process.stderr)
        return process, dict(command=list(map(str, command)), exit_code=process.returncode, log_sha256=digest(log))

    lint_config = write_optional_parameter_config(out)
    rtl_paths = [sources/v for v in rtl]
    checked, details = run('lint-child', [lint,'--lint-only','-Wall','--top-module',
                                        'palim8087_f2xm1_tiny_precision_envelope',
                                        lint_config, sources/CHILD, sources/'rtl/palim8087_round.sv',sources/'rtl/palim8087_round_port.sv',
                                        sources/'rtl/palim8087_transcendental_product.sv'])
    assert not checked.returncode, checked.stderr.decode(errors='replace')
    steps = {'lint-child': details}
    image = out/'seq.vvp'
    compile_args = [compiler, '-g2012', '-s', 'f2xm1_numeric_slice_tb', *PARAMETERS]
    result, steps['compile'] = run('compile', [*compile_args, '-o', image, *rtl_paths, sources/SEQ_BENCH])
    assert not result.returncode, result.stderr.decode(errors='replace')
    result, steps['sequence'] = run('sequence', [vvp, image, '+vectors='+str(seq), '+count='+str(len(frames))])
    match = re.search(rb'PASS F2XM1 numeric slice: (\d+) checks', result.stdout)
    assert not result.returncode and match, result.stdout.decode(errors='replace')
    print(f'{len(frames)} sequencer vectors, {int(match[1])} checks', flush=True)

    text = (sources/CHILD).read_text(encoding='ascii')
    old, new = RESTORE_OLD
    assert text.count(old)==1
    mutant = out/'old-bound.sv'
    mutant.write_text(text.replace(old, new), encoding='ascii', newline='\n')
    image = out/'old-bound.vvp'
    result, steps['compile-old-bound'] = run('compile-old-bound',
        [*compile_args, '-o', image, mutant, *[path for path in rtl_paths if path!=sources/CHILD], sources/SEQ_BENCH])
    assert not result.returncode, result.stderr.decode(errors='replace')
    for kind, expected in (('new-word', b'completion'), ('new-c1', b'F2XM1 C1 qualification')):
        assert any(row['group']==kind for row in rows)
        fixture = out/(kind+'.hex')
        fixture.write_text(f"{case(next(row for row in rows if row['group']==kind), 0, 1)[0]:048x}\n",
                           encoding='ascii', newline='\n')
        result, steps[kind+'-old-bound'] = run(kind+'-old-bound', [vvp, image, '+vectors='+str(fixture), '+count=1'])
        assert result.returncode and expected in result.stdout, result.stdout.decode(errors='replace')

    pin = out/'pins.hex'
    pin.write_text(''.join(f'{case(row, i%8, i//8)[1]:0218x}\n' for i, row in enumerate(rows)),
                   encoding='ascii', newline='\n')
    driver = out/'driver.sv'
    driver.write_text(pin_driver((sources/PIN_BENCH).read_text(encoding='ascii'), True, True),
                      encoding='ascii', newline='\n')
    profiles, tools = simulate_profiles(args.iverilog_bin, out, rtl, driver, pin, len(rows), 'F2XM1',
                                        timeout_s=360, workers=2)
    assert source_hashes(files)==hashes
    report = dict(schema='palim8087-f2xm1-endpoint-rtl-v1', passed=True, native_capture=False,
                  capture_sha256=digest(args.capture), sources_sha256=hashes, steps=steps,
                  sequencer_vectors=len(frames), sequencer_checks=int(match[1]), pins=profiles,
                  tools_sha256=tools, fixtures_sha256={'sequencer':digest(seq),'pins':digest(pin)})
    (out/'result.json').write_text(json.dumps(report, indent=2)+'\n', encoding='ascii', newline='\n')


if __name__ == '__main__':
    main()
