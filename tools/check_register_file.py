# SPDX-License-Identifier: GPL-3.0-or-later
"""Run storage-invariant RTL tests and retain tool/source/log provenance."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/register-file')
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
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent) + os.pathsep + env.get('PATH', '')
    sources = ['rtl/palim8087_register_file.sv', 'sim/register_file_tb.sv',
               'tools/check_register_file.py', 'docs/sources.json']
    commands = [
        ('version', [compiler, '-V']),
        ('compile', [compiler, '-g2012', '-Wall', '-s', 'register_file_tb',
                     '-o', str(output / 'sim.vvp'),
                     *[str(ROOT / s) for s in sources if s.endswith('.sv')]]),
        ('simulate', [runtime, str(output / 'sim.vvp')]),
    ]
    result = {'sources_sha256': {s: sha(ROOT / s) for s in sources},
              'tools_sha256': {Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
              'steps': [], 'passed': False, 'original_8087_hardware_vectors': False,
              'synthesized': False, 'timing_qualified': False, 'board_tested': False}
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=60)
        log = output / (name + '.log')
        log.write_bytes(run.stdout + run.stderr)
        result['steps'].append({'name': name, 'command': command,
                                'exit_code': run.returncode, 'log_sha256': sha(log)})
        if run.returncode:
            break
    result['passed'] = (len(result['steps']) == 3
                        and all(s['exit_code'] == 0 for s in result['steps'])
                        and b'PASS register storage:' in (output / 'simulate.log').read_bytes())
    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'passed': result['passed'], 'output': str(output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
