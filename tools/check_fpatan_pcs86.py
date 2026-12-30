# SPDX-License-Identifier: GPL-3.0-or-later
"""Run FPATAN in the sequencer with answers measured on the PCS 86 8087.

The expected word, tag, flags, TOP and C1 come from the physical capture,
never from E8087. Rows are split by operand class so that the documented
domain is judged apart from encodings Intel leaves undefined.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import lzma
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_fpatan_reduced_short import write_fixture
from compare_pcs86_e8087 import recipes, word

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ('PC64_GAP33', 'SUB33', 'PC64_GENERAL', 'TINY', 'PC64_VECTORING', 'NO_ROTATION',
           'ZERO_Y', 'SIGNED', 'RAW_SPECIAL')


def number(data, offset):
    return int.from_bytes(data[offset:offset + 10], 'little')


def classify(x, y):
    normal = lambda v: 0 < (v >> 64 & 32767) < 32767 and v >> 63 & 1
    magnitude = lambda v: v & ((1 << 79) - 1)
    if not (normal(x) and normal(y)):
        return 'special'
    if magnitude(y) > magnitude(x):
        return 'reversed'
    if x >> 79 or y >> 79:
        return 'signed'
    if magnitude(x) == magnitude(y):
        return 'equal'
    gap = (x >> 64) - (y >> 64) + ((y & ((1 << 64) - 1)) < (x & ((1 << 64) - 1)))
    return 'tiny' if gap > 16382 else 'documented'


def vector(case):
    memory, save, env = (bytes.fromhex(case[k]) for k in ('memory', 'save', 'env'))
    status, top = word(env, 2), word(memory, 2) >> 11 & 7
    slot = (top + 1) % 8
    trapped = status & 63 & ~word(memory, 0)
    # After the pop the old ST(1) is the new ST(0).
    assert (status >> 11 & 7) == slot, case['id']
    x, y, tags = number(memory, 14), number(memory, 24), word(memory, 4)
    group = classify(x, y)
    if group != 'special' and (tags >> 2 * top & 3 or tags >> 2 * slot & 3):
        group = 'forced-tag'
    return dict(image=int.from_bytes(memory, 'little'), opcode=0xd9f3, result=number(save, 14),
                result_tag=word(env, 4) >> (2 * slot) & 3, flags=status & 63, code=2 if trapped else 0,
                dest=slot, pop=True, store_size=0, qualified=True, c1=status >> 9 & 1,
                group=group,
                pc=word(memory, 0) >> 8 & 3, id=case['id'])


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('--texts', type=Path, required=True)
    parser.add_argument('--iverilog-bin', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rtl', type=Path, default=ROOT / 'rtl')
    parser.add_argument('--jobs', type=int, default=12)
    a = parser.parse_args()
    a.output = a.output.resolve()
    if not is_build_output(a.output, ROOT) or a.output.exists():
        parser.error('new build output required')
    return a


def cases(texts, names):
    """Captured rows of these instructions, without those that did not pop."""
    manifest = json.loads(lzma.decompress((ROOT / 'evidence/pcs86-capture-20261216/manifest.json.xz').read_bytes()))
    skipped, kept = Counter(), []
    for case in recipes(manifest, texts):
        if case['name'] not in names:
            continue
        if word(bytes.fromhex(case['env']), 2) >> 11 & 7 == word(bytes.fromhex(case['memory']), 2) >> 11 & 7:
            skipped['no-pop'] += 1
            continue
        kept.append(case)
    return kept, skipped


def run(a, rows, skipped, options, schema, sources=()):
    """Simulate every row in the sequencer and count all mismatches."""
    out = a.output
    out.mkdir(parents=True)
    tool = lambda n: str(a.iverilog_bin / (n + ('.exe' if os.name == 'nt' else '')))
    env = dict(os.environ, PATH=str(a.iverilog_bin) + os.pathsep + os.environ['PATH'])
    sources = [*sorted(a.rtl.glob('*.sv')), *sources]
    simulator = out / 'sim.vvp'
    done = subprocess.run([tool('iverilog'), '-g2012', '-s', 'round_c1_tb', *options, '-o', str(simulator),
                           *map(str, sources), str(ROOT / 'sim/round_c1_tb.sv')], env=env, capture_output=True, text=True)
    (out / 'compile.log').write_text(done.stdout + done.stderr)
    assert done.returncode == 0, done.stderr[-2000:]

    def simulate(batch):
        path = out / f'v{batch[0]["id"]}-{len(batch)}.hex'
        write_fixture(path, batch)
        run = subprocess.run([tool('vvp'), str(simulator), f'+vectors={path.as_posix()}', f'+count={len(batch)}'],
                             env=env, capture_output=True, text=True)
        path.unlink()
        if run.returncode == 0 and 'PASS' in run.stdout:
            return []
        if len(batch) == 1:
            reason = re.search(r'state \d+: (.*?);', run.stdout + run.stderr)
            if not reason:
                raise RuntimeError(f'simulator failed, exit {run.returncode}: ' + (run.stdout + run.stderr)[-400:])
            return [(batch[0], reason[1])]
        # The bench stops at the first mismatch: bisect to count them all.
        middle = len(batch) // 2
        return simulate(batch[:middle]) + simulate(batch[middle:])

    with ThreadPoolExecutor(a.jobs) as pool:
        failures = [f for r in pool.map(simulate, [rows[i:i + 16] for i in range(0, len(rows), 16)]) for f in r]
    total = Counter((r['group'], r['pc']) for r in rows)
    bad, reasons = Counter((r['group'], r['pc']) for r, _ in failures), defaultdict(Counter)
    for row, reason in failures:
        reasons[row['group']][reason] += 1
    report = dict(schema=schema, rows=len(rows), skipped=dict(skipped),
                  passed={f'{g}/pc{p}': [n - bad[g, p], n] for (g, p), n in sorted(total.items())},
                  reasons={k: dict(v) for k, v in reasons.items()},
                  failures=[dict(id=r['id'], group=r['group'], pc=r['pc'], reason=why) for r, why in failures])
    (out / 'result.json').write_text(json.dumps(report, indent=1) + '\n', encoding='ascii')
    print(json.dumps({k: report[k] for k in ('rows', 'skipped', 'passed', 'reasons')}, indent=1))


def main():
    a = arguments(__doc__)
    kept, skipped = cases(a.texts, ('FPATAN',))
    run(a, [vector(case) for case in kept], skipped, [f'-Pround_c1_tb.FPATAN_{k}=1' for k in PROFILE],
        'palim8087-fpatan-physical-check-v1')


if __name__ == '__main__':
    main()
