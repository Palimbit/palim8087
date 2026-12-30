# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare masked F2XM1 underflow with a held-out E8087 1.3 capture."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from f2xm1_masked_underflow_reference import INTEGER_BIT, admission, documented_candidate, software_bounds
from f2xm1_tiny_interval_reference import LOWER, UPPER


def plan(previous):
    first_normal = -(-(1 << 135) // LOWER)
    assert first_normal == -(-(1 << 135) // UPPER)
    rng = Random(0x8087_F2D4)
    significands = set()
    while len(significands) < 256:
        raw = (1 << 64) | rng.randrange(INTEGER_BIT, first_normal)
        if raw not in previous:
            significands.add(raw)
    # Exercise a tight neighborhood where the reduced precision grid can
    # round a tiny result up to the integer bit with exponent still zero.
    boundary = [(1 << 64) | sig for sig in range(first_normal - 64, first_normal)
                if (1 << 64) | sig not in previous]
    for raw, pc, rc in product(sorted(significands | set(boundary)), (0, 2, 3), range(4)):
        pm = (raw + rc) & 1
        iem = ((raw >> 1) + rc) & 1
        cw = 0x5f | (pc << 8) | (rc << 10) | (pm << 5) | (iem << 7)
        yield dict(raw=f'{raw:020X}',cw=f'{cw:04X}',pc=pc,rc=rc,pm=pm,iem=iem,
                   compare_image=bool(iem and (raw & 31) == 0))


def verify(row, observed):
    raw, pc, rc = int(row['raw'],16), row['pc'], row['rc']
    word = int(observed['result'],16)
    assert observed['tag'] == 'BFFF' and (int(observed['sw'],16) & 0x3800) == 0x3800
    flags = int(observed['sw'],16) & 63
    assert flags == (48 if rc in (0, 3) else 32)
    assert observed['events'] == ([] if row['pm'] or row['iem'] else ['f2xm1'])
    lower, upper = software_bounds(raw,pc,rc)
    assert lower <= word <= upper
    documented, documented_tag = documented_candidate(raw,rc)
    candidate = admission(raw,pc,rc)
    if candidate is not None:
        assert word == candidate
    return dict(row, **observed, flags=flags, modeled_lower=f'{lower:020X}',
                modeled_upper=f'{upper:020X}', admitted=candidate is not None,
                documented_math=f'{documented:020X}', documented_tag=documented_tag)


def totals(rows):
    groups = defaultdict(Counter)
    for row in rows:
        counts = groups[f'pc{row["pc"]}-rc{row["rc"]}']
        counts['observed'] += 1
        counts['fixed_grid_word'] += row['modeled_lower'] == row['modeled_upper'] == row['result']
        counts['full64_mathematical_word'] += row['documented_math'] == row['result']
        counts['documented_math_tag'] += row['documented_tag'] == 2
        counts['integer_bit_at_zero_exponent'] += int(row['result'],16) == INTEGER_BIT
        counts['underflow_flag'] += bool(row['flags'] & 16)
        counts['admitted'] += row['admitted']
        counts['admitted_matches_math'] += row['admitted'] and row['documented_math'] == row['result']
    return dict(groups)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    previous_raw = args.previous.read_bytes()
    previous = json.loads(previous_raw)
    assert previous['passed'] and not previous['native_capture']
    assert source_hashes(previous['sources_sha256']) == previous['sources_sha256']
    sources = source_hashes([*previous['sources_sha256'],
                            'tools/probe_f2xm1_masked_underflow.py',
                            'verification/f2xm1_masked_underflow_reference.py'])
    historical = [verify(r,{k:r[k] for k in ('result','sw','tag','events')})
                  for r in previous['results'] if r['outcome'] == 'masked-underflow']
    scheduled = canonical_json(list(plan({int(r['raw'],16) for r in previous['results']})))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(scheduled)
    reference = load_reference()
    held_out = []
    paired = 0
    for row in json.loads(scheduled):
        observed = capture(reference,row)
        if row['compare_image']:
            assert capture(reference,row,True) == observed
            paired += 1
        held_out.append(verify(row,observed))
    assert source_hashes(sources) == sources and (out/'plan.json').read_bytes() == scheduled
    result = dict(schema='palim8087-f2xm1-masked-underflow-v1',passed=True,native_capture=False,
                  plan_sha256=sha256(scheduled).hexdigest(),previous_sha256=sha256(previous_raw).hexdigest(),
                  sources_sha256=sources,linked_image_sha256=reference[1]['derived_image_sha256'],
                  historical=totals(historical),held_out=totals(held_out),save_store_pairs=paired,
                  results=held_out)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps({k:result[k] for k in ('historical','held_out','save_store_pairs')},indent=2))


if __name__ == '__main__':
    main()
