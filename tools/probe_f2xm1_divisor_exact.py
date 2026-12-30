# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast short F2XM1 with exact and inexact quotients at dyadic witnesses."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path

from build_storage import is_build_output
from probe_f2xm1_division_boundary import BIAS, EXP, display80, real80, fp, load_reference, word
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, source_hashes
from probe_f2xm1_reference import ExponentialMachine
from f2xm1_division_exact_reference import DIVISORS, EXACT_FRACTIONS, potentially_exact


def plan():
    for exponent, fraction, pc, rc in product((1, 2, 16319), sorted(EXACT_FRACTIONS), (0, 2, 3), range(4)):
        cw = 0xff | pc << 8 | rc << 10
        yield dict(raw=f'{exponent * EXP + fraction:020X}', exponent=exponent, pc=pc, rc=rc,
                   cw=f'{cw:04X}', fraction=f'{fraction:016X}')


def observe(reference, row, divisor=None):
    machine = ExponentialMachine(reference)
    cw = int(row['cw'], 16)
    machine.put(0x100, real80(row['raw']))
    machine.put(0x120, word(cw))
    body = b'\xcd\xf6' + fp(0xd9, 0x2e, 0x120)
    if divisor is not None:
        machine.put(0x140, real80(f'{BIAS * EXP + divisor:020X}'))
        body += fp(0xdb, 0x2e, 0x140)
    body += fp(0xdb, 0x2e, 0x100)
    body += fp(0xd8, 0xf1) if divisor is not None else fp(0xd9, 0xf0)
    body += fp(0xdd, 0x36, 0x200)
    machine.run(body)
    assert not machine.events
    ctx = machine.get(0x200, 94)
    status = int.from_bytes(ctx[2:4], 'little')
    assert int.from_bytes(ctx[:2], 'little') == cw
    assert status & 0x3800 == (0x3000 if divisor is not None else 0x3800)
    return dict(result=display80(ctx[14:24]), sw=f'{status:04X}', flags=status & 63, c1=(status >> 9) & 1,
                tags=f'{int.from_bytes(ctx[4:6], "little"):04X}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--output', required=True, type=Path)
    out = cli.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        cli.error('new build directory required')
    files = (*SOURCE_FILES, 'tools/probe_f2xm1_divisor_exact.py', 'tools/probe_f2xm1_division_boundary.py',
             'verification/f2xm1_division_exact_reference.py')
    hashes = source_hashes(files)
    frozen = canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference = load_reference()
    observed = Counter()
    results = []
    for case in json.loads(frozen):
        assert potentially_exact(int(case['raw'], 16))
        x = int(case['fraction'], 16)
        f2xm1 = observe(reference, case)
        trials = []
        for divisor in DIVISORS:
            ratio = Fraction(x, divisor)
            exact = ratio.denominator.bit_count() == 1
            result = observe(reference, case, divisor)
            if exact:
                assert (result['flags'] & 32) == 0, (case, result)
                observed['exact_fdiv_without_P'] += 1
                observed['f2_with_P_at_exact_fdiv'] += bool(f2xm1['flags'] & 32)
                observed['exact_fdiv_f2xm1_same_word'] += result['result'] == f2xm1['result']
                observed['exact_fdiv_f2xm1_different_flags'] += result['flags'] != f2xm1['flags']
            else:
                observed['nondyadic_fdiv_with_P'] += bool(result['flags'] & 32)
            trials.append(dict(divisor=f'{divisor:016X}', ratio=[ratio.numerator, ratio.denominator],
                               exact_dyadic=exact, **result))
        results.append(dict(case, f2xm1=f2xm1, divisions=trials))
    assert source_hashes(files) == hashes and (out/'plan.json').read_bytes() == frozen
    summary = dict(schema='palim8087-f2xm1-divisor-exact-observations-v1', passed=True,
                   native_capture=False, counts=dict(observed), cases=len(results), sources_sha256=hashes,
                   linked_image_sha256=reference[1]['derived_image_sha256'],
                   plan_sha256=sha256(frozen).hexdigest(), results=results)
    (out/'result.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(cases=len(results),counts=observed)))


if __name__ == '__main__':
    main()
