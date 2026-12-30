# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve masked gradual FSCALE witnesses for the joint PCS 86 DOS campaign."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from random import Random

from load_reference import decode_extended
from plan_scale_denormal_finite_physical import ROOT, campaign_cases, digest, read
from scale_nan_remainder_c2_reference import image

PREVIOUS = ('fscale-denormal-finite','fscale-denormal-range','fscale-exponent-word','fscale-normal-extreme')


def select(rows, deltas):
    # Reuse the exact current-runtime stimulus, including the common input CC.
    for entry in deltas:
        yield dict(entry,observed=entry['current'],earlier_runtime=entry['earlier']), 'runtime-difference'
    groups = {}
    for entry in rows:
        a,cw = (int(entry[k],16) for k in ('a','cw'))
        d,pc,rc = entry['distance'],cw>>8&3,cw>>10&3
        if d==1 and entry['family']=='boundary':
            key = d,pc,rc,a>>79,entry['rounded_up']
        elif d in (63,64,65) and pc==3 and entry['family']=='boundary':
            key = d,pc,rc,a>>79,entry['rounded_up']
        elif d==32768:
            key = d,pc,rc,a>>79
        else:
            continue
        groups.setdefault(key,[]).append(entry)
    rng=Random(0x808764)
    for group in groups.values():
        entry=rng.choice(group)
        yield entry,entry['family']


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    capture=read(args.capture)
    assert capture['schema']=='palim8087-fscale-masked-normal-software-v1'
    assert capture['passed'] and not capture['native_capture']
    package=read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path=Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest=read(manifest_path)
    prepared=dict(campaign_cases(manifest))
    previous=[ROOT/'evidence'/f'{name}-physical-plan-20261214.json' for name in PREVIOUS]
    for path in previous:
        for entry in read(path)['rows']:
            prepared[entry['opcode_le'],entry['memory_le']] = [path.name,entry['id']]

    counts,seen,new,reused=Counter(),set(),[],[]
    for entry,family in select(capture['results'],capture['version_deltas']):
        a,b,cw=(int(entry[k],16) for k in ('a','b','cw'))
        memory=image(a,b,*entry['tags'],entry['top'],cw,entry['cc'],0).hex().upper()
        key='D9FD',memory
        if key in seen:
            continue
        seen.add(key)
        recipe=dict(family=family,opcode_le='D9FD',memory_le=memory,
                    cw=entry['cw'],top=entry['top'],tags=entry['tags'],prior_cc=entry['cc'],
                    factor=str(decode_extended(b)),distance=entry['distance'],capture_bytes=94,
                    software=entry['observed'],earlier_runtime=entry.get('earlier_runtime'))
        if key in prepared:
            reused.append(dict(recipe,existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'SGM-{len(new)+1:03d}',native_result=None))
            counts[family]+=1
    result=dict(schema='palim8087-fscale-masked-normal-physical-plan-v1',
                capture_pending=True,added_to_dos_package=False,
                existing_campaign_id=manifest['suite_id'],existing_manifest_sha256=digest(manifest_path),
                previous_plans_sha256={p.name:digest(p) for p in previous},
                software_reference='E8087 1.3 and repeated observations from the 1.1 runtime',
                capture_sha256=digest(args.capture),existing_recipes=reused,counts=counts,rows=new,
                sequence='Use quiet FRSTOR/FNSAVE control and trap capture from the finite-denormal plan. '
                         'Compare the full word, tag, raw C1 and U/P, also when the final significand sets J '
                         'with exponent zero or the only nonzero remainder comes from a 64-bit shift.')
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(reused),'existing;',dict(counts),flush=True)


if __name__=='__main__':
    main()
