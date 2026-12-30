# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve FSCALE exponent-limit witnesses in the joint PCS 86 DOS campaign."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random

from load_reference import decode_extended
from plan_scale_denormal_finite_physical import ROOT, campaign_cases, digest, read
from scale_denormal_range_reference import evaluate_range
from scale_nan_remainder_c2_reference import image


def select(rows):
    buckets = {}
    diagnostics = {}
    for row in rows:
        a,b,cw = (int(row[key],16) for key in ('a','b','cw'))
        n = int(decode_extended(b))
        key = row['family'],a>>79
        if n < -24576 and not cw & 16:
            diagnostics.setdefault((n,*key),[]).append(row)
        elif evaluate_range(a,b,*row['tags'],cw) is not None:
            buckets.setdefault((*key,cw>>8&3,cw>>10&3),[]).append(row)

    rng = Random(0x6000)
    for (_,sign,pc,rc), group in buckets.items():
        # One witness per P mask in every PC/RC/sign bucket.
        for pm in (0,1):
            eligible = [r for r in group if (int(r['cw'],16)>>5&1) == pm]
            yield rng.choice(eligible), False
    for group in diagnostics.values():
        for row in rng.sample(group,min(4,len(group))):
            yield row, True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    capture = read(args.capture)
    assert capture['schema']=='palim8087-fscale-denormal-range-software-v1'
    assert capture['passed'] and not capture['native_capture']
    package = read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest = read(manifest_path)
    prepared = dict(campaign_cases(manifest))
    previous_plan = ROOT/'evidence/fscale-denormal-finite-physical-plan-20261214.json'
    for row in read(previous_plan)['rows']:
        prepared[row['opcode_le'],row['memory_le']] = ['previous FSCALE plan',row['id']]
    counts = Counter()
    seen, new, existing = set(), [], []
    for row, diagnostic in select(capture['results']):
        a,b,cw = (int(row[key],16) for key in ('a','b','cw'))
        memory = image(a,b,*row['tags'],row['top'],cw,row['cc'],0).hex().upper()
        key = 'D9FD',memory
        if key in seen:
            continue
        seen.add(key)
        recipe = dict(family=row['family'], opcode_le='D9FD', memory_le=memory,
                      cw=row['cw'], top=row['top'], tags=row['tags'], prior_cc=row['cc'],
                      factor=str(decode_extended(b)), capture_bytes=94,
                      diagnostic_only=diagnostic, software=row['observed'])
        if key in prepared:
            existing.append(dict(recipe, existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'SDR-{len(new)+1:03d}',native_result=None))
            counts['diagnostic' if diagnostic else row['family']]+=1
    result = dict(schema='palim8087-fscale-denormal-range-physical-plan-v1',
                  capture_pending=True, added_to_dos_package=False,
                  existing_campaign_id=manifest['suite_id'], existing_manifest_sha256=digest(manifest_path),
                  previous_plan_sha256=digest(previous_plan), software_reference='E8087 1.3',
                  capture_sha256=digest(args.capture), existing_recipes=existing, counts=counts, rows=new,
                  sequence='Use the quiet FRSTOR/FNSAVE control and isolated interrupt handling '
                           'from the finite-denormal plan. Capture full 94 bytes after FSCALE. '
                           'The original masked and unmasked exits need a native capture.',
                  status_for_comparison='Compare output data, full tag word, TOP and exception bits. '
                                        'Retain the raw CC snapshot for diagnosis.')
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(existing),'existing;',dict(counts),flush=True)


if __name__=='__main__':
    main()
