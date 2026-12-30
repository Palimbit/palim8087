# SPDX-License-Identifier: GPL-3.0-or-later
"""Check numeric stack transfers of the software reference during one log operation."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

from build_storage import is_build_output
from load_reference import decode_extended
from log_pc53_reference import quotient_fields
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_f2xm1_reference import ExponentialMachine, display80, fp, real80, word
from probe_log_second_quotient_neighbors import CENTERS
from unicorn import UC_HOOK_MEM_WRITE


def observe_fields(reference, x, expected):
    machine = ExponentialMachine(reference)
    segment, size = reference[2]
    base = segment * 16
    written = {}
    observed = {}
    position = 0

    def write(_, access, address, width, value, user):
        nonlocal position
        if machine.phase != 'f2xm1' or not base <= address < base + size:
            return
        start = address - base
        for index in range(width):
            written[start + index] = (value >> (8 * index)) & 255
        if position >= len(expected):
            return
        name, possibilities = expected[position]
        # An 80-bit field may be copied in five separate word writes.
        for slot in range(max(0, start - 9), min(size - 9, start + width)):
            if slot & 1:
                continue
            data = [written.get(slot + index) for index in range(10)]
            if None in data:
                continue
            token = int.from_bytes(bytes(data), 'little')
            if token in possibilities:
                observed[name] = dict(step=machine.instructions, stack_offset=slot, value=f'{token:020X}')
                position += 1
                return

    machine.uc.hook_add(UC_HOOK_MEM_WRITE, write)
    machine.put(0x100, real80(f'{x:020X}'))
    machine.put(0x120, real80('3FFF8000000047018300'))
    machine.put(0x140, word(0x02ff))
    machine.run(b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x120)+fp(0xdb,0x2e,0x100)
                +b'\xcd\xf2'+fp(0xd9,0xf9)+b'\xcd\xf3'+fp(0xd9,0x36,0x160)
                +b'\xcd\xf4'+fp(0xdb,0x3e,0x110))
    assert not machine.events
    return observed, display80(machine.get(0x110,10))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    files = (*SOURCE_FILES, 'tools/probe_log_pc53_temporaries.py',
             'tools/probe_log_second_quotient_neighbors.py', 'verification/log_pc53_reference.py')
    hashes = source_hashes(files)
    references = [load_reference(start=0x75800,segment_gap=112), load_reference(start=0x83200,segment_gap=160)]
    rows = []
    for x in CENTERS:
        _, _, square, numerator, base, tail, divisor, quotient, coefficient = quotient_fields(decode_extended(x))
        sequence = [
            ('aligned_square_q65', {square << 13}),
            ('numerator_q65', {numerator << 13}),
            ('base_divisor_q65', {base << 13}),
            ('aligned_tail_q66', {tail << 12}),
            ('complete_divisor_q65', {divisor << 13}),
            ('quotient_q59', {quotient << shift for shift in (19,20,21)}),
            ('coefficient_q65', {coefficient << shift for shift in (13,14)}),
        ]
        values = [observe_fields(ref,x,sequence) for ref in references]
        rows.append(dict(x=f'{x:020X}', fields=[item[0] for item in values], result=values[0][1]))
        assert values[0] == values[1] and len(values[0][0]) == len(sequence), [f'{x:020X}', values]
    assert source_hashes(files) == hashes
    report = dict(schema='palim8087-log-pc53-temporaries-v1',native_capture=False,
                  captures_numeric_data_only=True,sources_sha256=hashes,
                  images_sha256=[ref[1]['derived_image_sha256'] for ref in references],rows=rows)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print([(row['x'],len(row['fields'][0])) for row in rows],flush=True)


if __name__ == '__main__':
    main()
