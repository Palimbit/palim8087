# SPDX-License-Identifier: GPL-3.0-or-later
"""Check original 14/94-byte layout and serial context transfer transactions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from context_reference import fixtures, pack_environment


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/context')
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
    records = fixtures()
    vectors, physical, codecs = (output / name for name in ['context.hex', 'physical.hex', 'codec.hex'])
    vectors.write_text(''.join(f'{int.from_bytes(image, "little"):0188x}\n' for image, _ in records), encoding='ascii')
    physical.write_text(''.join(f'{int.from_bytes(image, "little"):0160x}\n' for _, image in records), encoding='ascii')
    assert pack_environment(0x3ff, 0x5a55, 0xe4e4, 0xabcde, 0x5a3, 0x12345).hex() == 'ff03555ae4e4debca3a545230010'
    rng = random.Random(0x8087112)
    images = [bytes(14), bytes([255]) * 14] + [(1 << bit).to_bytes(14, 'little') for bit in range(112)]
    images += [rng.getrandbits(112).to_bytes(14, 'little') for _ in range(4096)]
    codec_rows = []
    for image in images:
        words = [int.from_bytes(image[i:i + 2], 'little') for i in range(0, 14, 2)]
        cw, sw, tags = words[:3]
        ip = words[3] + ((words[4] >> 12) << 16)
        opcode = words[4] & 0x7ff
        dp = words[5] + ((words[6] >> 12) << 16)
        reserved = ((words[6] & 0xfff) << 1) + ((words[4] >> 11) & 1)
        fields = 0
        for value, width in [(cw, 16), (sw, 16), (tags, 16), (ip, 20), (opcode, 11), (dp, 20), (reserved, 13)]:
            fields = (fields << width) | value
        codec_rows.append(image[::-1].hex() + pack_environment(cw, sw, tags, ip, opcode, dp)[::-1].hex() + f'{fields:028x}')
    codecs.write_text('\n'.join(codec_rows) + '\n', encoding='ascii')
    sources = ['rtl/palim8087_context_header_check.sv','rtl/palim8087_context_transfer.sv', 'rtl/palim8087_environment_codec.sv',
               'rtl/palim8087_serial_register_file.sv', 'sim/context_transfer_tb.sv', 'sim/environment_codec_tb.sv',
               'rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_control_state.sv',
               'rtl/palim8087_control_decode.sv', 'sim/context_publish_tb.sv',
               'rtl/palim8087_context_slice.sv', 'sim/context_slice_tb.sv',
               'verification/context_reference.py', 'tools/check_context.py', 'docs/context-transfer.md', 'docs/sources.json']
    result = {'schema': 'palim8087-context-validation-v1',
              'sources_sha256': {name: sha(ROOT / name) for name in sources},
              'tools_sha256': {Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
              'vectors_sha256': {p.name: sha(p) for p in [vectors, physical, codecs]},
              'context_cases': len(records), 'codec_cases': len(images),
              'steps': [], 'passed': False, 'original_8087_hardware_vectors': False,
              'instruction_integration': False, 'synthesized': False, 'timing_qualified': False, 'board_tested': False}
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent) + os.pathsep + env.get('PATH', '')
    commands = [('version', [compiler, '-V'])]
    for name, files, plus in [
        ('environment_codec', ['rtl/palim8087_environment_codec.sv'], ['+vectors=' + str(codecs)]),
        ('context_transfer', ['rtl/palim8087_context_transfer.sv', 'rtl/palim8087_serial_register_file.sv'],
         ['+vectors=' + str(vectors), '+physical=' + str(physical)]),
        ('context_publish', ['rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_serial_register_file.sv',
                             'rtl/palim8087_control_state.sv', 'rtl/palim8087_control_decode.sv'], []),
        ('context_slice', ['rtl/palim8087_context_header_check.sv','rtl/palim8087_context_slice.sv', 'rtl/palim8087_context_transfer.sv',
                           'rtl/palim8087_environment_codec.sv', 'rtl/palim8087_serial_control_slice.sv',
                           'rtl/palim8087_serial_register_file.sv', 'rtl/palim8087_control_state.sv',
                           'rtl/palim8087_control_decode.sv'], ['+vectors=' + str(vectors), '+physical=' + str(physical)])]:
        binary = output / (name + '.vvp')
        commands.append((name + '-compile', [compiler, '-g2012', '-Wall', '-s', name + '_tb', '-o', str(binary),
                                            *[str(ROOT / f) for f in files], str(ROOT / f'sim/{name}_tb.sv')]))
        commands.append((name + '-simulate', [runtime, str(binary), *plus]))
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=120)
        log = output / (name + '.log')
        log.write_bytes(run.stdout + run.stderr)
        step = {'name': name, 'command': command, 'exit_code': run.returncode, 'log_sha256': sha(log)}
        if name.endswith('-simulate'):
            match = re.search(rb'PASS [a-z ]+: (\d+) checks', run.stdout)
            step['checks'] = int(match[1]) if match else 0
        result['steps'].append(step)
        if run.returncode or (name.endswith('-simulate') and not step['checks']):
            break
    result['passed'] = (len(result['steps']) == len(commands)
                        and all(s['exit_code'] == 0 and s.get('checks', 1) > 0 for s in result['steps']))
    result['checks'] = sum(s.get('checks', 0) for s in result['steps'])
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'checks': result['checks'], 'output': str(output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
