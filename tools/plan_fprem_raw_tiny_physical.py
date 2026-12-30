# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve FPREM raw-format witnesses in the joint PCS 86 DOS campaign."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
from random import Random

from plan_scale_denormal_finite_physical import ROOT, campaign_cases, digest, read
from scale_nan_remainder_c2_reference import image

PREVIOUS = ('fscale-denormal-finite','fscale-denormal-range','fscale-exponent-word',
            'fscale-normal-extreme','fscale-masked-normal','fprem-raw-tiny','fprem-finite-tiny')


def select(rows):
    groups={}
    for entry in rows:
        a,b,cw=(int(entry[key],16) for key in ('a','b','cw'))
        family=entry['family']
        if 'historic_case' in entry:
            yield entry
            continue
        if family.startswith('D-normal-gradual'):
            result=int(entry['observed']['result'],16)
            form='zero' if entry['observed']['tag']==1 else 'J' if result>>63&1 else 'fraction'
            key=family,cw>>8&3,cw>>10&3,form,bool(entry['observed']['flags']&32&~cw)
        elif family.startswith('D-normal-'):
            exponent=b>>64&0x7fff
            key=family,a>>79,b>>79,cw>>4&1,exponent==1
        else:
            continue
        groups.setdefault(key,[]).append(entry)
    rng=Random(0x8087_F8)
    for group in groups.values():
        yield rng.choice(group)
    yield from (row for row in rows if row.get('earlier_runtime') and
                row['earlier_runtime']['flags']!=row['observed']['flags'] and
                row['family']=='D-normal-wrap')


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--capture',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    capture=read(args.capture)
    assert capture['schema']=='palim8087-fprem-raw-tiny-software-v3'
    assert capture['passed'] and not capture['native_capture']
    package=read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path=Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest=read(manifest_path)
    prepared=dict(campaign_cases(manifest))
    for module in manifest['modules']:
        for entry in module.get('cases',[]):
            if entry.get('group')!='RDN':
                continue
            code=entry['compiled_code_le'].upper()
            memory=entry['memory_le'].upper()
            # RDN has no extra memory capture. The collector records the
            # pre-clear environment and the complete saved stack for each row.
            if code.startswith('DD26') and code[8:]=='9BD9F8' and len(memory)==188:
                prepared['D9F8',memory]=[module['tag'],entry['id']]
    previous=[ROOT/'evidence'/f'{name}-physical-plan-20261214.json' for name in PREVIOUS]
    for path in previous:
        for entry in read(path)['rows']:
            prepared[entry['opcode_le'],entry['memory_le']]=[path.name,entry['id']]

    counts,seen,new,reused=Counter(),set(),[],[]
    for entry in select(capture['results']):
        a,b,cw=(int(entry[k],16) for k in ('a','b','cw'))
        memory=image(a,b,*entry['tags'],entry['top'],cw,entry['cc'],0).hex().upper()
        key='D9F8',memory
        if key in seen:
            continue
        seen.add(key)
        recipe=dict(family=entry['family'],opcode_le='D9F8',memory_le=memory,
                    cw=entry['cw'],top=entry['top'],tags=entry['tags'],prior_cc=entry['cc'],
                    capture_bytes=94,diagnostic_only=not entry['modeled'],historic_case=entry.get('historic_case'),
                    software=entry['observed'],earlier_runtime=entry.get('earlier_runtime'))
        if key in prepared:
            reused.append(dict(recipe,existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'FDN-{len(new)+1:03d}',native_result=None))
            counts[entry['family']]+=1
    result=dict(schema='palim8087-fprem-denormal-normal-physical-plan-v1',
                capture_pending=True,added_to_dos_package=False,
                existing_campaign_id=manifest['suite_id'],existing_manifest_sha256=digest(manifest_path),
                previous_plans_sha256={p.name:digest(p) for p in previous},
                software_reference='E8087 1.3 and repeated observations from the 1.1 runtime',
                capture_sha256=digest(args.capture),existing_recipes=reused,counts=counts,rows=new,
                sequence='Use quiet FRSTOR/FNSAVE control and trap capture from the finite-denormal plan. '
                         'Compare full word, tag, raw CC and D/U/P across modulus exponents 1 and 2. '
                         'Include masked U with P unmasked, and wrapped-U differences between runtimes.')
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(reused),'existing;',dict(counts),flush=True)


if __name__=='__main__':
    main()
