# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the FRSTOR-plus-one-instruction PCS 86 recipes on E8087 1.3 and compare.

Only defined state is compared: non-empty registers, tags, TOP and exception
flags. Condition codes, pointers and timing are left out. With --force-pc64 the
control word given to E8087 selects 64-bit precision, which shows whether the
chip ignored precision control for that instruction.
"""
import argparse
from collections import Counter, defaultdict
import json
import lzma
from multiprocessing import Pool
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'verification')]
NAMES = {'d9f0': 'F2XM1', 'd9f1': 'FYL2X', 'd9f2': 'FPTAN', 'd9f3': 'FPATAN', 'd9f8': 'FPREM',
         'd9f9': 'FYL2XP1', 'd9fd': 'FSCALE', 'd8c1': 'FADD', 'd8e1': 'FSUB', 'd8c9': 'FMUL'}
_reference = None


def word(data, offset):
    return int.from_bytes(data[offset:offset + 2], 'little')


def start():
    global _reference
    from run_e8087_reference import load_reference
    _reference = load_reference(start=0x75f00, segment_gap=192)


def replay(job):
    from run_e8087_reference import Machine, fp
    memory, operations = job
    machine = Machine(_reference, budget=20000000)
    machine.put(0x100, bytes.fromhex(memory))
    body = fp(0xdd, 0x26, 0x100)
    for op in operations:
        body += fp(0xdf, 0x36, 0x400) if op == 'fbstp' else fp(int(op[:2], 16), int(op[2:], 16))
    machine.run(body + fp(0xdd, 0x36, 0x300))
    return machine.get(0x300, 94).hex(), machine.get(0x400, 10).hex()


def recipes(manifest, texts):
    for module in manifest['modules']:
        rows = None
        for case in module.get('cases', []):
            code = case['code']
            if code[:2] != ['dd26', '@mem_in+0'] or len(case['memory_le']) != 188:
                continue
            tail = re.sub(r'\s', '', ''.join(code[2:])).lower()
            loop = re.fullmatch(r'b9(..)(..)9bd9f8e2fb', tail)
            if re.fullmatch(r'9bd[89][0-9a-f]{2}', tail):
                operations, name = [tail[2:]], NAMES.get(tail[2:], tail[2:])
            elif loop:
                operations, name = ['d9f8'] * int(loop[2] + loop[1], 16), 'FPREM-loop'
            elif tail == '9bdf36@mem_out+0':
                operations, name = ['fbstp'], 'FBSTP'
            else:
                continue
            if rows is None:
                lines = (texts / (module['tag'] + '.TXT')).read_text('ascii').splitlines()
                rows = {f[0]: f for f in (x.split(',') for x in lines) if len(f) >= 10}
            row = rows[case['id']]
            yield dict(name=name, tag=module['tag'], id=case['id'], operations=operations,
                       memory=case['memory_le'], env=row[7], save=row[8], out=row[9][:20])


def state(save, env):
    status, tags = word(env, 2), word(env, 4)
    top = status >> 11 & 7
    registers = [save[14 + 10 * i:24 + 10 * i].hex() if tags >> (2 * ((top + i) & 7)) & 3 != 3 else None
                 for i in range(8)]
    return dict(registers=registers, tags=tags, top=top, flags=status & 63)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--texts', type=Path, required=True, help='output of unpack_pcs86_zip.py')
    parser.add_argument('--manifest', type=Path,
                        default=ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--force-pc64', action='store_true')
    parser.add_argument('--jobs', type=int, default=8)
    a = parser.parse_args()
    raw = a.manifest.read_bytes()
    manifest = json.loads(lzma.decompress(raw) if a.manifest.suffix == '.xz' else raw)
    cases = list(recipes(manifest, a.texts))
    for case in cases:
        if a.force_pc64:
            memory = bytearray.fromhex(case['memory'])
            memory[1] |= 3
            case['memory'] = memory.hex()
    with Pool(a.jobs, start) as pool:
        answers = pool.map(replay, [(c['memory'], c['operations']) for c in cases], chunksize=40)
    counts, differences = defaultdict(Counter), []
    for case, (save, out) in zip(cases, answers):
        chip = state(bytes.fromhex(case['save']), bytes.fromhex(case['env']))
        reference = state(bytes.fromhex(save), bytes.fromhex(save))
        fields = [k for k in chip if chip[k] != reference[k]]
        if case['name'] == 'FBSTP' and case['out'].lower() != out:
            fields.append('memory')
        counts[case['name']]['+'.join(fields) or 'equal'] += 1
        if fields:
            differences.append(dict(name=case['name'], tag=case['tag'], id=case['id'], fields=fields))
    with a.output.open('x', encoding='ascii', newline='\n') as f:
        json.dump(dict(force_pc64=a.force_pc64, compared=len(cases),
                       counts={k: dict(v) for k, v in counts.items()}, differences=differences), f, indent=1)
    for name, count in counts.items():
        print(name, sum(count.values()), dict(count))


if __name__ == '__main__':
    main()
