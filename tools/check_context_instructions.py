# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify persistent pointers and decoded 14/94-byte instruction sequencing."""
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
from context_reference import fixtures


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/context-instructions')
    args = parser.parse_args()
    suffix = '.exe' if os.name == 'nt' else ''
    def executable(name):
        p = args.iverilog_bin / (name + suffix) if args.iverilog_bin else shutil.which(name)
        if not p or not Path(p).is_file():
            parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(p).resolve())
    compiler, runtime = executable('iverilog'), executable('vvp')
    output = args.output.resolve()
    if not output.is_relative_to(ROOT / 'build'):
        parser.error('output must be inside project build directory')
    output.mkdir(parents=True, exist_ok=False)
    vectors = output / 'context.hex'
    physical = output / 'physical.hex'
    decode = output / 'decode.hex'
    cases = fixtures()
    vectors.write_bytes(''.join(f'{int.from_bytes(image,"little"):0188x}\n' for image, _ in cases).encode())
    physical.write_bytes(''.join(f'{int.from_bytes(image,"little"):0160x}\n' for _, image in cases).encode())
    values = [0] * 65536
    inventory = json.loads((ROOT / 'verification/context-encodings.json').read_text())
    for row in inventory['memory_groups']:
        for mode in range(3):
            for rm in range(8):
                index = (int(row['opcode'], 16) << 8) | (mode << 6) | (row['reg'] << 3) | rm
                assert values[index] == 0
                values[index] = 512 | (int(row['load']) << 8) | (int(row['full']) << 7) | row['bytes']
    decode.write_bytes(''.join(f'{v:03x}\n' for v in values).encode())
    sources = [p.relative_to(ROOT).as_posix() for p in sorted((ROOT / 'rtl').glob('*.sv'))]
    sources += ['sim/pointer_state_tb.sv', 'sim/context_decode_tb.sv', 'sim/context_instruction_tb.sv',
                'verification/context_reference.py', 'verification/context-encodings.json',
                'tools/check_context_instructions.py', 'docs/context-transfer.md',
                'docs/pointers-and-context-instructions.md', 'docs/sources.json']
    for name in sources:
        snapshot = output / 'source' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, snapshot)
    record = dict(schema='palim8087-context-instructions-validation-v1',
                  sources_sha256={name: sha(output / 'source' / name) for name in sources},
                  tools_sha256={Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
                  vectors_sha256={p.name: sha(p) for p in [vectors, physical, decode]},
                  recognized_encodings=sum(bool(v) for v in values), context_cases=len(cases),
                  original_8087_hardware_vectors=False, original_instruction_timing=False, board_tested=False,
                  passed=False, steps=[])
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent) + os.pathsep + env.get('PATH', '')
    commands = [('version', [compiler, '-V'])]
    for name, files, plus in [
        ('pointer_state', ['rtl/palim8087_pointer_state.sv'], []),
        ('context_decode', ['rtl/palim8087_context_decode.sv'], ['+decode=' + str(decode)]),
        ('context_instruction', [s for s in sources if s.startswith('rtl/')],
         ['+vectors=' + str(vectors), '+physical=' + str(physical)])]:
        binary = output / (name + '.vvp')
        commands += [(name + '-compile', [compiler, '-g2012', '-Wall', '-s', name + '_tb', '-o', str(binary),
                                          *[str(output / 'source' / f) for f in files],
                                          str(output / 'source' / f'sim/{name}_tb.sv')]),
                     (name + '-simulate', [runtime, str(binary), *plus])]
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=300)
        log = output / (name + '.log')
        log.write_bytes(run.stdout + run.stderr)
        step = dict(name=name, command=command, exit_code=run.returncode, log_sha256=sha(log))
        if name.endswith('-simulate'):
            match = re.search(rb'PASS [a-z ]+: (\d+) checks', run.stdout)
            step['checks'] = int(match[1]) if match else 0
        record['steps'].append(step)
        if run.returncode or step.get('checks', 1) == 0:
            break
    record['passed'] = len(record['steps']) == len(commands) and all(s['exit_code'] == 0 and s.get('checks', 1) > 0 for s in record['steps'])
    record['checks'] = sum(s.get('checks', 0) for s in record['steps'])
    (output / 'result.json').write_bytes((json.dumps(record, indent=2) + '\n').encode())
    print(json.dumps(dict(passed=record['passed'], checks=record['checks'], output=str(output))))
    return 0 if record['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
