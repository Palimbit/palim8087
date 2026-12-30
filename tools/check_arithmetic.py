# SPDX-License-Identifier: GPL-3.0-or-later
"""Check iterative arithmetic against an exact rational oracle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'verification'))
from arithmetic_reference import packed_vectors, evaluate
from load_reference import convert
from store_reference import packed_vectors as packed_store_vectors, convert_store
from bcd_store_reference import cases as bcd_cases
from special_reference import packed_vectors as packed_special_vectors


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin', type=Path)
    parser.add_argument('--output', type=Path, default=ROOT / 'build/arithmetic')
    args = parser.parse_args()
    suffix = '.exe' if os.name == 'nt' else ''
    def executable(name):
        path = args.iverilog_bin / (name+suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():
            parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler, runtime = executable('iverilog'), executable('vvp')
    output = args.output.resolve()
    if not is_build_output(output, ROOT):
        parser.error('output must be inside project build directory')
    output.mkdir(parents=True, exist_ok=False)
    sources = ['rtl/palim8087_arithmetic.sv', 'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv', 'sim/arithmetic_tb.sv',
               'rtl/palim8087_arithmetic_decode.sv', 'rtl/palim8087_arithmetic_special.sv', 'rtl/palim8087_numeric_slice.sv',
               'rtl/palim8087_load_convert.sv', 'rtl/palim8087_load_decode.sv',
               'rtl/palim8087_serial_control_slice.sv', 'rtl/palim8087_control_decode.sv',
               'rtl/palim8087_control_state.sv', 'rtl/palim8087_serial_register_file.sv',
               'sim/arithmetic_slice_tb.sv', 'verification/arithmetic-encodings.json',
               'rtl/palim8087_store_convert.sv', 'rtl/palim8087_store_decode.sv', 'rtl/palim8087_sqrt.sv', 'rtl/palim8087_transfer_decode.sv', 'rtl/palim8087_compare.sv', 'rtl/palim8087_compare_decode.sv', 'rtl/palim8087_memory_decode.sv', 'rtl/palim8087_extract.sv', 'rtl/palim8087_scale_round.sv', 'rtl/palim8087_remainder.sv', 'sim/store_convert_tb.sv', 'verification/store_reference.py',
               'sim/store_slice_tb.sv', 'verification/store-encodings.json',
               'sim/arithmetic_special_tb.sv', 'verification/special_reference.py',
               'verification/arithmetic_reference.py', 'verification/load_reference.py', 'tools/check_arithmetic.py']
    sources += ['docs/arithmetic-and-stores.md', 'docs/open-fidelity-questions.md', 'docs/sources.json']
    sources += ['rtl/palim8087_context_header_check.sv','rtl/palim8087_context_slice.sv', 'rtl/palim8087_context_transfer.sv', 'rtl/palim8087_environment_codec.sv', 'rtl/palim8087_context_decode.sv', 'rtl/palim8087_pointer_state.sv']
    sources += ['verification/bcd_store_reference.py', 'docs/bcd-stores.md', 'tools/check_bcd_mutations.py']
    sources += ['tools/build_storage.py']
    for source in sources:
        snapshot = output / 'source' / source
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / source, snapshot)
    vectors = list(packed_vectors())
    vector_file = output / 'arithmetic.hex'
    vector_file.write_bytes(''.join(f'{v:072x}\n' for v in vectors).encode('ascii'))
    rows = json.loads((ROOT / 'verification/arithmetic-encodings.json').read_text())['rows']
    decode_values = [0]*65536
    load_values = [7, -3, 5, 11, -13, 17, -19, 23]
    load_payloads = [convert(2, n & ((1 << 64)-1))[0] for n in load_values]
    load_file = output / 'stack-loads.hex'
    load_file.write_bytes(''.join(f'{((n & ((1 << 64)-1)) << 80) | payload:036x}\n'
                                 for n, payload in zip(load_values, load_payloads)).encode('ascii'))
    sequences = []
    for row in rows:
        for index in range(8):
            opcode = (int(row['opcode'], 16) << 8) | 0xc0 | (row['reg'] << 3) | index
            assert not decode_values[opcode]
            decode_values[opcode] = (128 | (row['operation'] << 3) | (row['reverse'] << 2) |
                                     (row['destination_indexed'] << 1) | row['pop'])
            a, b = load_payloads[0], load_payloads[index]
            if row['reverse']:
                a, b = b, a
            for pc in [0, 2, 3]:
                for rc in range(4):
                    payload, tag, flags, unsupported, _ = evaluate(row['operation'], a, b, pc, rc)
                    assert not unsupported
                    dest = index if row['destination_indexed'] else 0
                    tags = tag << (2*dest)
                    if row['pop']:
                        tags = (tags & ~3) | 3
                    packed = 0
                    for value, width in [(opcode, 16), ((pc << 8) | (rc << 10) | 0xff, 16),
                                         (payload, 80), (tag, 2), (flags, 6), (int(row['pop']), 3),
                                         (tags, 16), (dest, 3)]:
                        packed = (packed << width) | value
                    sequences.append(packed)
    decode_file, sequence_file = output / 'arithmetic-decode.hex', output / 'arithmetic-sequences.hex'
    decode_file.write_bytes(''.join(f'{v:02x}\n' for v in decode_values).encode('ascii'))
    sequence_file.write_bytes(''.join(f'{v:040x}\n' for v in sequences).encode('ascii'))
    store_vectors = list(packed_store_vectors())
    store_file = output / 'stores.hex'
    store_file.write_bytes(''.join(f'{v:048x}\n' for v in store_vectors).encode('ascii'))
    store_rows = json.loads((ROOT / 'verification/store-encodings.json').read_text())['rows']
    store_decode = [0]*65536
    store_sequences = []
    for row in store_rows:
        for mode in range(3):
            for rm in range(8):
                opcode = (int(row['opcode'], 16) << 8) | (mode << 6) | (row['reg'] << 3) | rm
                assert not store_decode[opcode]
                store_decode[opcode] = 2048 | (row['format'] << 5) | (row['bytes'] << 1) | row['pop']
        for n, raw in enumerate([0, 0x8000000000000000, 0x3ff8000000000000, 0xbff8000000000000,
                                 0x43e0000000000000, 0xc3e0000000000000, 0x47f0000000000000, 0x3690000000000001]):
            source, source_tag, flags, unsupported, _ = convert(4, raw)
            assert not flags and not unsupported
            for rc in range(4):
                for unmask in range(2):
                    masks = 0 if unmask else 63
                    payload, flags, unsupported, _ = convert_store(row['format'], source, source_tag, rc, bool(masks & 8), bool(masks & 16), bool(masks & 1))
                    before = bool(flags & ~masks & 25)
                    pop = row['pop'] and not before and not unsupported
                    code = 1 if unsupported else 2 if flags & ~masks else 0
                    opcode = (int(row['opcode'], 16) << 8) | ((n % 3) << 6) | (row['reg'] << 3) | (n % 8)
                    packed = 0
                    for value, width in [(raw, 80), (0xdd00, 16), ((rc << 10) | 0x380 | masks, 16),
                                         (opcode, 16), (payload, 80), (flags, 6), (code, 2),
                                         (int(not before and not unsupported), 1), (int(pop), 1), (row['bytes'], 4)]:
                        packed = (packed << width) | value
                    store_sequences.append(packed)
    for raw, tag in bcd_cases():
        if tag != 3:
            loaded, loaded_tag, load_flags, load_unsupported, _ = convert(5, raw)
            if loaded != raw or loaded_tag != tag or load_flags or load_unsupported:
                continue  # Deliberately inconsistent tags are primitive-only.
        for pc in range(4):
            for rc in range(4):
                for invalid_mask in range(2):
                    payload, flags, unsupported, _ = convert_store(6, raw, tag, rc, invalid_mask=invalid_mask)
                    code = 1 if unsupported else 2 if flags & ~(62 | invalid_mask) else 0
                    write = not unsupported and code != 2
                    cw = 0xc0 | 62 | invalid_mask | (pc << 8) | (rc << 10)
                    load_data, load_opcode = raw, 0 if tag == 3 else 0xdb28
                    if write and not flags and (pc+rc) % 2:
                        # Exercise the complete FBLD -> FBSTP path, including
                        # ignored source sign-byte bits. Independent decimal
                        # oracle supplies the BCD image, not the RTL algorithm.
                        load_data = payload | (0x55 << 72)
                        assert convert(6, load_data)[:4] == (raw, tag, 0, 0)
                        load_opcode = 0xdf20
                    packed = 0
                    for value, width in [(load_data, 80), (load_opcode, 16), (cw, 16),
                                         (0xdf30, 16), (payload, 80), (flags, 6), (code, 2),
                                         (int(write), 1), (int(write), 1), (10, 4)]:
                        packed = (packed << width) | value
                    store_sequences.append(packed)
    store_decode_file, store_sequence_file = output / 'store-decode.hex', output / 'store-sequences.hex'
    store_decode_file.write_bytes(''.join(f'{v:03x}\n' for v in store_decode).encode('ascii'))
    store_sequence_file.write_bytes(''.join(f'{v:064x}\n' for v in store_sequences).encode('ascii'))
    special_vectors = list(packed_special_vectors())
    special_file = output / 'specials.hex'
    special_file.write_bytes(''.join(f'{v:064x}\n' for v in special_vectors).encode('ascii'))
    result = {'sources_sha256': {s: sha(output / 'source' / s) for s in sources},
              'tools_sha256': {Path(p).name: sha(Path(p)) for p in [compiler, runtime]},
              'reference_vector_sha256': sha(vector_file), 'vectors': len(vectors),
              'decode_vector_sha256': sha(decode_file), 'sequence_vector_sha256': sha(sequence_file),
              'load_vector_sha256': sha(load_file), 'sequences': len(sequences),
              'decoded_arithmetic_byte_pairs': sum(bool(v) for v in decode_values),
              'store_vectors': len(store_vectors), 'store_vector_sha256': sha(store_file),
              'store_sequences': len(store_sequences), 'store_sequence_sha256': sha(store_sequence_file),
              'store_decode_sha256': sha(store_decode_file), 'decoded_store_byte_pairs': sum(bool(v) for v in store_decode),
              'special_vectors': len(special_vectors), 'special_vector_sha256': sha(special_file),
              'steps': [], 'passed': False, 'original_8087_hardware_vectors': False,
              'original_instruction_timing': False, 'board_tested': False}
    env = os.environ.copy()
    env['PATH'] = str(Path(compiler).parent)+os.pathsep+env.get('PATH', '')
    commands = [('version', [compiler, '-V']),
                ('compile', [compiler, '-g2012', '-Wall', '-s', 'arithmetic_tb', '-o', str(output / 'arithmetic.vvp'),
                             *[str(output / 'source' / s) for s in sources if s.startswith('rtl/')],
                             str(output / 'source/sim/arithmetic_tb.sv')]),
                ('simulate', [runtime, str(output / 'arithmetic.vvp'), '+vectors='+str(vector_file), '+count='+str(len(vectors))]),
                ('slice-compile', [compiler, '-g2012', '-Wall', '-s', 'arithmetic_slice_tb', '-o', str(output / 'slice.vvp'),
                                  *[str(output / 'source' / s) for s in sources if s.startswith('rtl/')],
                                  str(output / 'source/sim/arithmetic_slice_tb.sv')]),
                ('slice-simulate', [runtime, str(output / 'slice.vvp'), '+vectors='+str(sequence_file),
                                    '+count='+str(len(sequences)), '+decode='+str(decode_file), '+loads='+str(load_file)]),
                ('store-compile', [compiler, '-g2012', '-Wall', '-s', 'store_convert_tb', '-o', str(output / 'stores.vvp'),
                                  str(output / 'source/rtl/palim8087_store_convert.sv'), str(output / 'source/rtl/palim8087_round.sv'),str(output / 'source/rtl/palim8087_round_port.sv'),
                                  str(output / 'source/sim/store_convert_tb.sv')]),
                ('store-simulate', [runtime, str(output / 'stores.vvp'), '+vectors='+str(store_file), '+count='+str(len(store_vectors))]),
                ('store-slice-compile', [compiler, '-g2012', '-Wall', '-s', 'store_slice_tb', '-o', str(output / 'store-slice.vvp'),
                                        *[str(output / 'source' / s) for s in sources if s.startswith('rtl/')],
                                        str(output / 'source/sim/store_slice_tb.sv')]),
                ('store-slice-simulate', [runtime, str(output / 'store-slice.vvp'), '+vectors='+str(store_sequence_file),
                                         '+count='+str(len(store_sequences)), '+decode='+str(store_decode_file)]),
                ('special-compile', [compiler, '-g2012', '-Wall', '-s', 'arithmetic_special_tb', '-o', str(output / 'special.vvp'),
                                    str(output / 'source/rtl/palim8087_arithmetic_special.sv'), str(output / 'source/sim/arithmetic_special_tb.sv')]),
                ('special-simulate', [runtime, str(output / 'special.vvp'), '+vectors='+str(special_file), '+count='+str(len(special_vectors))])]
    passed = True
    for name, command in commands:
        run = subprocess.run(command, env=env, capture_output=True, timeout=300)
        log = output / (name+'.log')
        log.write_bytes(run.stdout+run.stderr)
        step = {'name': name, 'command': command, 'exit_code': run.returncode, 'log_sha256': sha(log)}
        if name.endswith('simulate'):
            match = re.search(rb'PASS (?:arithmetic(?: slice| special)?|store (?:conversion|slice)): (\d+) checks', run.stdout)
            step['checks'] = int(match[1]) if match else 0
            step['latency_enabled_edges'] = {
                int(op): {'min': int(low), 'max': int(high)} for op, low, high in
                re.findall(rb'LATENCY operation=(\d+) min=(\d+) max=(\d+)', run.stdout)}
            passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:
            passed = False
            break
    result['passed'] = passed and len(result['steps']) == len(commands)
    result['checks'] = sum(s.get('checks', 0) for s in result['steps'])
    (output / 'result.json').write_bytes((json.dumps(result, indent=2)+'\n').encode('utf-8'))
    print(json.dumps({'passed': result['passed'], 'checks': result['checks'], 'vectors': len(vectors), 'output': str(output)}))
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    sys.exit(main())
