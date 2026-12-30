# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe comparison consumers of the smallest promoted F2XM1 encoding."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, fp, load_reference, real80, source_hashes
from probe_f2xm1_reference import ExponentialMachine
from context_reference import pack_environment

MINIMUM = 1 << 63
NORMAL = (1 << 64) | MINIMUM
SIGN = 1 << 79
OTHERS = {
    'zero': (0, 1), 'max-subnormal': (MINIMUM - 1, 2),
    'minimum': (NORMAL, 0), 'next-normal': (NORMAL + 1, 0),
    'promoted': (MINIMUM, 2), 'one': ((0x3fff << 64) | MINIMUM, 0),
}
OPERATIONS = {'fcom': (0xd8, 0xd1, 0), 'fcomp': (0xd8, 0xd9, 1),
              'fcompp': (0xde, 0xd9, 2), 'ftst': (0xd9, 0xe4, 0)}


def plan():
    for kind, masked, iem, initial in product(OPERATIONS, range(2), range(2), (0, 0x4700)):
        choices = OTHERS if kind != 'ftst' else {'zero': OTHERS['zero']}
        positions = range(2) if kind != 'ftst' else (0,)
        for sign, (name, other), order in product((0, SIGN), choices.items(), positions):
            operands = ((MINIMUM | sign, 2), other)
            a, b = operands if order == 0 else tuple(reversed(operands))
            yield dict(kind=kind, masked=masked, iem=iem, initial=initial, other=name,
                       stack=[f'{word:020X}' for word, _ in (a, b)], tags=[tag for _, tag in (a, b)])


def exact_magnitude(word):
    exponent = (word >> 64) & 0x7fff
    magnitude = (word & ((1 << 64) - 1)) << (max(exponent, 1) - 1)
    return -magnitude if word & SIGN else magnitude


def observe(reference, request):
    a, b = [int(value, 16) for value in request['stack']]
    code, modrm, pops = OPERATIONS[request['kind']]
    cw = 0x037d | (request['masked'] << 1) | (request['iem'] << 7)
    top = 6
    tags = 0x0fff | (request['tags'][0] << 12) | (request['tags'][1] << 14)
    image = pack_environment(cw, (top << 11) | request['initial'], tags, 0, 0, 0)
    image += b''.join(real80(value) for value in request['stack']) + bytes(60)
    m = ExponentialMachine(reference)
    m.put(0x500, image)
    m.run(b'\xcd\xf6' + fp(0xdd, 0x26, 0x500) + b'\xcd\xf2' + fp(code, modrm)
          + b'\xcd\xf3' + fp(0xdd, 0x36, 0x600))
    context = m.get(0x600, 94)
    status = int.from_bytes(context[2:4], 'little')
    found_tags = int.from_bytes(context[4:6], 'little')
    popped = ((status >> 11) - top) & 7
    for offset, value in enumerate((a, b)):
        slot = (offset - popped) & 7
        assert int.from_bytes(context[14+10*slot:24+10*slot], 'little') == value
    first, second = exact_magnitude(a), exact_magnitude(b)
    ordered_cc = 0x4000 if first == second else 0x0100 if first < second else 0
    assert status & 0x4100 == ordered_cc and status & 63 == 2
    assert popped == pops and found_tags == tags | ((1 << (2 * pops)) - 1) << 12
    assert m.events == ([] if request['masked'] or request['iem'] else ['f2xm1'])
    return dict(request, word_a=f'{a:020X}', word_b=f'{b:020X}', cw=f'{cw:04X}', c0c3=ordered_cc,
                status=f'{status:04X}', result_tags=f'{found_tags:04X}', popped=popped, events=m.events)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    output = cli.parse_args().output.resolve()
    if not is_build_output(output, ROOT) or output.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_promoted_compare.py', 'verification/context_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    rows = [observe(reference, case) for case in json.loads(frozen)]
    counts = dict(by_mode=dict(Counter('masked' if row['masked'] else 'unmasked' for row in rows)),
                  software_unmasked_pops=sum(bool(row['popped']) for row in rows if not row['masked']),
                  software_c1_c2_cleared=sum(not (int(row['status'], 16) & 0x600) for row in rows))
    assert source_hashes(files) == hashes and (output/'plan.json').read_bytes() == frozen
    receipt = dict(schema='palim8087-f2xm1-promoted-compare-v1', passed=True, native_capture=False,
                   counts=counts, plan_sha256=sha256(frozen).hexdigest(), sources_sha256=hashes,
                   linked_image_sha256=reference[1]['derived_image_sha256'], results=rows)
    (output/'result.json').write_text(json.dumps(receipt, indent=2) + '\n', encoding='ascii', newline='\n')
    print(json.dumps(counts))


if __name__ == '__main__':
    main()
