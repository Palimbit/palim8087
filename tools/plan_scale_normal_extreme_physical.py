# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve normal FSCALE exception-word comparisons for the joint PCS 86 campaign."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from random import Random

from plan_scale_denormal_finite_physical import ROOT, campaign_cases, digest, read
from scale_nan_remainder_c2_reference import image

TRIPLES = (-32767,-24577,-24576,-24575,57342,57343,57344,65533)
PREVIOUS = ('fscale-denormal-finite','fscale-denormal-range','fscale-exponent-word')


def select(rows):
    buckets = {}
    for entry in rows:
        a,cw = (int(entry[k],16) for k in ('a','cw'))
        total = entry['exponent_sum']
        family = entry['family']
        if family=='boundary' and total in TRIPLES:
            key = family,total,a>>79,cw>>10&3
        elif family=='fractional':
            key = family,total,a>>79,cw>>5&1
        else:
            continue
        buckets.setdefault(key,[]).append(entry)
    rng = Random(0x6000)
    for group in buckets.values():
        yield rng.choice(group)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    capture = read(args.capture)
    assert capture['schema']=='palim8087-fscale-normal-extreme-software-v1'
    assert capture['passed'] and not capture['native_capture']
    package = read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest = read(manifest_path)
    prepared = dict(campaign_cases(manifest))
    previous = [ROOT/'evidence'/f'{name}-physical-plan-20261214.json' for name in PREVIOUS]
    for path in previous:
        for entry in read(path)['rows']:
            prepared[entry['opcode_le'],entry['memory_le']] = [path.name,entry['id']]

    counts, seen, new, reused = Counter(), set(), [], []
    for entry in select(capture['results']):
        a,b,cw = (int(entry[k],16) for k in ('a','b','cw'))
        memory = image(a,b,*entry['tags'],entry['top'],cw,entry['cc'],0).hex().upper()
        key = 'D9FD',memory
        if key in seen:
            continue
        seen.add(key)
        recipe = dict(family=entry['family'],opcode_le='D9FD',memory_le=memory,
                      cw=entry['cw'],top=entry['top'],tags=entry['tags'],prior_cc=entry['cc'],
                      factor=entry['factor'],exponent_sum=entry['exponent_sum'],capture_bytes=94,
                      software=entry['observed'],earlier_runtime=entry.get('earlier_runtime'))
        if key in prepared:
            reused.append(dict(recipe,existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'SNE-{len(new)+1:03d}',native_result=None))
            counts[entry['family']]+=1
    result = dict(schema='palim8087-fscale-normal-extreme-physical-plan-v1',
                  capture_pending=True,added_to_dos_package=False,
                  existing_campaign_id=manifest['suite_id'],existing_manifest_sha256=digest(manifest_path),
                  previous_plans_sha256={p.name:digest(p) for p in previous},
                  software_reference='E8087 1.3 and repeated observations from the 1.1 runtime',
                  capture_sha256=digest(args.capture),existing_recipes=reused,counts=counts,rows=new,
                  sequence='Use quiet FRSTOR/FNSAVE control and trap capture from the finite-denormal plan. '
                           'Compare both exponent/sign bytes, the 64-bit significand, physical tag, TOP '
                           'and the raw O/U/P flags in the 94-byte response.')
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(reused),'existing;',dict(counts),flush=True)


if __name__=='__main__':
    main()
