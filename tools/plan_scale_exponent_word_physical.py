# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve FSCALE raw exponent-word witnesses in the joint PCS 86 DOS campaign."""
import argparse
from collections import Counter
import json
from pathlib import Path
from random import Random

from load_reference import decode_extended
from plan_scale_denormal_finite_physical import ROOT, campaign_cases, digest, read
from scale_nan_remainder_c2_reference import image


def select(rows):
    groups = {}
    for row in rows:
        a,b,cw = (int(row[key],16) for key in ('a','b','cw'))
        n = int(decode_extended(b))
        if row['family']=='boundary':
            key = row['family'],n,a>>79,cw>>8&3,cw>>11&1
        elif row['family'] in ('fractional','D-before-U'):
            key = row['family'],row['b'],a>>79
        else:
            continue
        groups.setdefault(key,[]).append(row)
    rng = Random(0x6000)
    for group in groups.values():
        yield rng.choice(group)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    capture = read(args.capture)
    assert capture['schema']=='palim8087-fscale-exponent-word-software-v1'
    assert capture['passed'] and not capture['native_capture']
    package = read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest = read(manifest_path)
    prepared = dict(campaign_cases(manifest))
    previous_plans = [ROOT/'evidence'/f'fscale-denormal-{topic}-physical-plan-20261214.json'
                      for topic in ('finite','range')]
    retained = []
    for path in previous_plans:
        for row in read(path)['rows']:
            prepared[row['opcode_le'],row['memory_le']] = [path.name,row['id']]
            if 'range' in path.name and row['diagnostic_only']:
                retained.append(dict(id=row['id'],family=row['family'],factor=row['factor'],
                                     software=row['software'],native_result=None))
    assert len(retained)==16
    counts = Counter()
    seen, new, existing = set(), [], []
    for row in select(capture['results']):
        a,b,cw = (int(row[key],16) for key in ('a','b','cw'))
        memory = image(a,b,*row['tags'],row['top'],cw,row['cc'],0).hex().upper()
        key = 'D9FD',memory
        if key in seen:
            continue
        seen.add(key)
        recipe = dict(family=row['family'],opcode_le='D9FD',memory_le=memory,
                      cw=row['cw'],top=row['top'],tags=row['tags'],prior_cc=row['cc'],
                      factor=str(decode_extended(b)),capture_bytes=94,
                      software=row['observed'],earlier_runtime=row.get('earlier_runtime'))
        if key in prepared:
            existing.append(dict(recipe,existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'SDW-{len(new)+1:03d}',native_result=None))
            counts[row['family']]+=1
    result = dict(schema='palim8087-fscale-exponent-word-physical-plan-v1',
                  capture_pending=True,added_to_dos_package=False,
                  existing_campaign_id=manifest['suite_id'],existing_manifest_sha256=digest(manifest_path),
                  previous_plans_sha256={p.name:digest(p) for p in previous_plans},
                  software_reference='E8087 1.3; E8087 1.1 comparison included with recorded input CC',
                  capture_sha256=digest(args.capture),existing_recipes=existing,
                  retained_previous_extreme_cases=retained,counts=counts,rows=new,
                  sequence='Use quiet FRSTOR/FNSAVE control and trap capture from the finite-denormal plan. '
                           'Compare the two bytes of the high word as stored, all 64 significand bits, '
                           'the valid tag, TOP and the raw D/U flags.')
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(existing),'existing;',len(retained),'retained extreme witnesses',dict(counts),flush=True)


if __name__=='__main__':
    main()
