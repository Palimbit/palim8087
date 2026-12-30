# SPDX-License-Identifier: GPL-3.0-or-later
"""Exhaust the control decoder and exception/mask/WAIT state combinations."""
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


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reference_vectors(path):
    table = json.loads(path.read_text(encoding='utf-8'))
    values = [0] * 65536
    def put(index, operation, read=False, write=False):
        if values[index]:
            raise ValueError(f'overlapping encoding {index:04x}')
        if not 0 < operation < 16:
            raise ValueError('operation out of range')
        values[index] = 64 | (int(read) << 5) | (int(write) << 4) | operation
    for encoding, (operation, _) in table['exact'].items():
        put(int(encoding, 16), operation)
    for row in table['memory_groups']:
        for addressing_mode in range(3):
            for address_register in range(8):
                encoding = (int(row['opcode'], 16) << 8) + addressing_mode * 64 + row['reg'] * 8 + address_register
                put(encoding, row['operation'], row['access'] == 'read', row['access'] == 'write')
    for row in table['register_ranges']:
        for encoding in range(int(row['first'], 16), int(row['last'], 16) + 1):
            put(encoding, row['operation'])
    for encoding in table['explicit_outside_subset']:
        if values[int(encoding, 16)]:
            raise ValueError(f'encoding unexpectedly supported: {encoding}')
    return values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/control')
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
        parser.error('output must be inside this project build directory')
    output.mkdir(parents=True, exist_ok=False)
    vectors = output / 'control-vectors.hex'
    values = reference_vectors(ROOT / 'verification/control-encodings.json')
    vectors.write_text(''.join(f'{value:04x}\n' for value in values), encoding='ascii', newline='\n')
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent) + os.pathsep + env.get('PATH', '')
    sources = ['rtl/palim8087_control_decode.sv', 'rtl/palim8087_control_state.sv',
               'rtl/palim8087_control_slice.sv', 'rtl/palim8087_register_file.sv',
               'rtl/palim8087_serial_register_file.sv',
               'rtl/palim8087_serial_control_slice.sv',
               'sim/control_decode_tb.sv', 'sim/control_state_tb.sv', 'sim/control_slice_tb.sv',
               'sim/serial_register_file_tb.sv',
               'sim/serial_control_slice_tb.sv',
               'verification/control-encodings.json', 'tools/check_control.py',
               'docs/sources.json', 'docs/control.md', 'docs/serial-register-file.md']
    result = {'sources_sha256': {s: sha(ROOT / s) for s in sources},
              'tools_sha256': {Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
              'reference_vector_sha256': sha(vectors),
              'recognized_byte_pairs': sum(bool(v) for v in values),
              'steps': [], 'passed': False, 'original_8087_hardware_vectors': False,
              'synthesized': False, 'timing_qualified': False, 'board_tested': False}
    commands = [('version', [compiler, '-V'])]
    for name in ['control_decode', 'control_state', 'control_slice', 'serial_register_file', 'serial_control_slice']:
        rtl_files = [s for s in sources if s.startswith('rtl/')] if name in ['control_slice', 'serial_control_slice'] else [f'rtl/palim8087_{name}.sv']
        commands.append((name + '-compile', [compiler, '-g2012', '-Wall', '-s', name + '_tb',
                        '-o', str(output / (name + '.vvp')),
                        *[str(ROOT / s) for s in rtl_files], str(ROOT / f'sim/{name}_tb.sv')]))
        commands.append((name + '-simulate', [runtime, str(output / (name + '.vvp')),
                                            '+vectors=' + str(vectors)]))
    passed = True
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=60)
        log = output / (name + '.log')
        log.write_bytes(run.stdout + run.stderr)
        step = {'name': name, 'command': command, 'exit_code': run.returncode, 'log_sha256': sha(log)}
        if name.endswith('-simulate'):
            match = re.search(rb'PASS [a-z ]+: (\d+) checks', run.stdout)
            step['checks'] = int(match[1]) if match else 0
            if not match:
                passed = False
        result['steps'].append(step)
        if run.returncode:
            passed = False
            break
    result['passed'] = passed and len(result['steps']) == len(commands)
    result['checks'] = sum(step.get('checks', 0) for step in result['steps'])
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'checks': result['checks'], 'output': str(output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
