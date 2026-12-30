# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare short F2XM1 with FDIV and an explicit FDIV/FSCALE sequence."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, display80, fp, load_reference, real80, source_hashes, word
from probe_f2xm1_reference import ExponentialMachine
from f2xm1_reference import ln2_words

BIAS = 16383
INT = 1 << 63
EXP = 1 << 64
LIFT = 32
LO, HI = ln2_words()
RECIPROCAL_LOW = (1 << (192 + 63)) // HI
RECIPROCAL_HIGH = (1 << (192 + 63)) // LO
assert RECIPROCAL_LOW == RECIPROCAL_HIGH


def plan(rows):
    rng = Random(0x8087_0920)
    for pc in (0, 2):
        by_pc = [row for row in rows if row['pc'] == pc]
        families = sorted({row['family'] for row in by_pc})
        for family in families:
            group = [row for row in by_pc if row['family'] == family]
            choices = rng.sample(group, min(8, len(group)))
            if family == 'early-promotion':
                choices += group[len(group)//2-4:len(group)//2+5]
            for row in {row['raw']: row for row in choices}.values():
                yield {key: row[key] for key in ('raw', 'pc', 'family', 'result', 'sw', 'candidate')}


def observe(reference, raw, pc, divisor, lift, early_pc):
    machine = ExponentialMachine(reference)
    cw = 0xff | pc << 8
    input_control = 0xff | early_pc << 8
    scaled_raw = raw + lift * EXP
    machine.put(0x100, real80(f'{scaled_raw:020X}'))
    machine.put(0x120, word(input_control))
    machine.put(0x122, word(cw))
    machine.put(0x130, real80('C0048000000000000000'))
    body = b'\xcd\xf6' + fp(0xd9, 0x2e, 0x120)
    if lift:
        assert lift == LIFT
        body += fp(0xdb, 0x2e, 0x130)
    if divisor == 'fldl2e':
        body += fp(0xd9, 0xea)
    else:
        divisor_word = BIAS * EXP + RECIPROCAL_LOW + (divisor == 'ceiling')
        machine.put(0x140, real80(f'{divisor_word:020X}'))
        body += fp(0xdb, 0x2e, 0x140)
    body += fp(0xdb, 0x2e, 0x100) + fp(0xd8, 0xf1)
    if lift:
        # Pop the divisor by copying the normal quotient over it. The
        # remaining pair is the quotient and the exact exponent change.
        body += (fp(0xdd, 0xd9) + fp(0xd9, 0xc0) + fp(0xdb, 0x3e, 0x1e0)
                 + fp(0xdb, 0xe2) + fp(0xd9, 0x2e, 0x122) + fp(0xd9, 0xfd))
    body += fp(0xdd, 0x36, 0x200)
    machine.run(body)
    assert not machine.events
    context = machine.get(0x200, 94)
    assert int.from_bytes(context[:2], 'little') == cw
    status = int.from_bytes(context[2:4], 'little')
    assert status & 0x3800 == 0x3000
    return dict(word=display80(context[14:24]), flags=status & 63, c1=(status >> 9) & 1,
                tag=f'{int.from_bytes(context[4:6],"little"):04X}',
                precalculated=display80(machine.get(0x1e0,10)) if lift else None)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--quarters', required=True, type=Path)
    cli.add_argument('--output', required=True, type=Path)
    args = cli.parse_args()
    output = args.output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        cli.error('new build directory required')
    previous = args.quarters.read_bytes()
    input_rows = json.loads(previous)
    assert input_rows['passed'] and not input_rows['native_capture']
    assert source_hashes(input_rows['sources_sha256']) == input_rows['sources_sha256']
    files = (*SOURCE_FILES, *input_rows['sources_sha256'], 'tools/probe_f2xm1_division_boundary.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan(input_rows['results'])))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    count = Counter()
    results = []
    for request in json.loads(frozen):
        raw, pc = int(request['raw'], 16), request['pc']
        word_result, status = request['result'], int(request['sw'], 16)
        outputs = {}
        for divisor in ('fldl2e', 'floor', 'ceiling'):
            for suffix, lift, early_pc in (('direct', 0, pc), ('split-pc', LIFT, pc), ('split-64', LIFT, 3)):
                name = f'{divisor}-{suffix}'
                result = observe(reference, raw, pc, divisor, lift, early_pc)
                same = result['word'] == word_result
                count[(pc, name, 'word-agrees' if same else 'word-differs')] += 1
                if same and result['c1'] == (status >> 9) & 1:
                    count[(pc, name, 'word-and-c1-agree')] += 1
                outputs[name] = result
        results.append(dict(request, division=outputs))
    assert source_hashes(files) == hashes and (output/'plan.json').read_bytes() == frozen
    summary = {f'PC{pc}-{name}-{result}': n for (pc,name,result), n in sorted(count.items())}
    receipt = dict(schema='palim8087-f2xm1-division-boundary-v1', passed=True, native_capture=False,
                   count=len(results), counts=summary, input_sha256=sha256(previous).hexdigest(),
                   plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                   linked_image_sha256=reference[1]['derived_image_sha256'], results=results)
    (output/'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps(dict(cases=len(results), counts=summary)))


if __name__ == '__main__':
    main()
