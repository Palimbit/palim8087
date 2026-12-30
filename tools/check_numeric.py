# SPDX-License-Identifier: GPL-3.0-or-later
"""Generate exact rational reference vectors and test the numeric load stages."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from load_reference import packed_vectors, convert


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/numeric')
    args = parser.parse_args()
    suffix = '.exe' if os.name == 'nt' else ''
    def executable(name):
        path = args.iverilog_bin / (name + suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():
            parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler, runtime = executable('iverilog'), executable('vvp')
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('output must be inside project build directory')
    output.mkdir(parents=True, exist_ok=False)
    vectors = list(packed_vectors())
    vector_file = output / 'load-conversion.hex'
    vector_file.write_bytes(''.join(f'{v:048x}\n' for v in vectors).encode('ascii'))
    decoding = json.loads((ROOT / 'verification/load-encodings.json').read_text(encoding='utf-8'))
    decode_values = [0] * 65536
    for row in decoding['memory_groups']:
        for mode in range(3):
            for rm in range(8):
                index = (int(row['opcode'], 16) << 8) | (mode << 6) | (row['reg'] << 3) | rm
                assert decode_values[index] == 0
                decode_values[index] = 128 | (row['bytes'] << 3) | row['format']
    decode_file = output / 'load-decode.hex'
    decode_file.write_bytes(''.join(f'{v:04x}\n' for v in decode_values).encode('ascii'))
    sequence_cases = [(0, 0xdf00, 0), (1, 0xdb00, 0x80000000), (2, 0xdf28, 0x7fffffffffffffff),
                      (3, 0xd900, 0x3f800000), (4, 0xdd00, 0x8000000000000000),
                      (3, 0xd900, 1), (4, 0xdd00, 0x000fffffffffffff), (2, 0xdf28, 0x8000000000000000)]
    sequence_values = []
    for fmt, opcode, raw in sequence_cases:
        payload, tag, flags, unsupported, _ = convert(fmt, raw)
        assert not unsupported
        sequence_values.append(((((opcode << 64) | raw) << 80 | payload) << 8) | (tag << 6) | flags)
    sequence_file = output / 'load-sequences.hex'
    sequence_file.write_bytes(''.join(f'{v:048x}\n' for v in sequence_values).encode('ascii'))
    sources = ['rtl/palim8087_load_convert.sv', 'sim/load_convert_tb.sv',
               'rtl/palim8087_load_decode.sv', 'sim/load_decode_tb.sv',
               'rtl/palim8087_numeric_slice.sv', 'sim/numeric_slice_tb.sv',
               'rtl/palim8087_arithmetic.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv', 'rtl/palim8087_arithmetic_decode.sv', 'rtl/palim8087_arithmetic_special.sv',
               'rtl/palim8087_store_convert.sv', 'rtl/palim8087_store_decode.sv', 'rtl/palim8087_sqrt.sv', 'rtl/palim8087_transfer_decode.sv', 'rtl/palim8087_compare.sv', 'rtl/palim8087_compare_decode.sv', 'rtl/palim8087_memory_decode.sv', 'rtl/palim8087_extract.sv', 'rtl/palim8087_scale_round.sv', 'rtl/palim8087_remainder.sv',
               'rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_control_decode.sv',
               'rtl/palim8087_control_state.sv', 'rtl/palim8087_serial_register_file.sv',
               'verification/load_reference.py', 'verification/load-encodings.json', 'tools/check_numeric.py',
               'docs/numeric-loads.md', 'docs/open-fidelity-questions.md', 'docs/sources.json']
    sources += ['rtl/palim8087_context_header_check.sv','rtl/palim8087_context_slice.sv', 'rtl/palim8087_context_transfer.sv', 'rtl/palim8087_environment_codec.sv', 'rtl/palim8087_context_decode.sv', 'rtl/palim8087_pointer_state.sv']
    for source in sources:
        snapshot = output / 'source' / source
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, snapshot)
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent) + os.pathsep + env.get('PATH', '')
    result = {'sources_sha256': {s: sha(output / 'source' / s) for s in sources},
              'tools_sha256': {Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
              'reference_vector_sha256': sha(vector_file), 'conversion_vectors': len(vectors),
              'load_decode_vector_sha256': sha(decode_file),
              'load_sequence_vector_sha256': sha(sequence_file),
              'decoded_load_byte_pairs': sum(bool(v) for v in decode_values),
              'steps': [], 'passed': False, 'original_8087_hardware_vectors': False,
              'original_instruction_timing': False, 'board_tested': False}
    commands = [('version', [compiler, '-V']),
                ('load-convert-compile', [compiler, '-g2012', '-Wall', '-s', 'load_convert_tb',
                                         '-o', str(output / 'convert.vvp'),
                                         str(output / 'source/rtl/palim8087_load_convert.sv'),
                                         str(output / 'source/sim/load_convert_tb.sv')]),
                ('load-convert-simulate', [runtime, str(output / 'convert.vvp'),
                                          '+vectors=' + str(vector_file), '+count=' + str(len(vectors))])]
    commands += [
        ('load-decode-compile', [compiler, '-g2012', '-Wall', '-s', 'load_decode_tb',
                                 '-o', str(output / 'decode.vvp'),
                                 str(output / 'source/rtl/palim8087_load_decode.sv'),
                                 str(output / 'source/sim/load_decode_tb.sv')]),
        ('load-decode-simulate', [runtime, str(output / 'decode.vvp'), '+decode_vectors=' + str(decode_file)]),
        ('numeric-slice-compile', [compiler, '-g2012', '-Wall', '-s', 'numeric_slice_tb',
                                   '-o', str(output / 'slice.vvp'),
                                   *[str(output / 'source' / s) for s in sources if s.startswith('rtl/')],
                                   str(output / 'source/sim/numeric_slice_tb.sv')]),
        ('numeric-slice-simulate', [runtime, str(output / 'slice.vvp'), '+sequences=' + str(sequence_file)]),
    ]
    passed = True
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=300)
        log = output / (name + '.log')
        log.write_bytes(run.stdout + run.stderr)
        step = {'name': name, 'command': command, 'exit_code': run.returncode, 'log_sha256': sha(log)}
        if name.endswith('-simulate'):
            match = re.search(rb'PASS [a-z ]+: (\d+) checks', run.stdout)
            step['checks'] = int(match[1]) if match else 0
            step['latency_enabled_edges'] = {
                int(fmt): {'min': int(low), 'max': int(high)} for fmt, low, high in
                re.findall(rb'LATENCY format=(\d+) min=(\d+) max=(\d+)', run.stdout)}
            passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:
            passed = False
            break
    result['passed'] = passed and len(result['steps']) == len(commands)
    result['checks'] = sum(step.get('checks', 0) for step in result['steps'])
    (output / 'result.json').write_bytes((json.dumps(result, indent=2) + '\n').encode('utf-8'))
    print(json.dumps({'passed': result['passed'], 'checks': result['checks'],
                      'conversion_vectors': len(vectors), 'output': str(output)}), flush=True)
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
