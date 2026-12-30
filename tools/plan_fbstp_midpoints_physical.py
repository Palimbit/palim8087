# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve FBSTP midpoint and phase witnesses for a single PCS 86 DOS run."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'evidence'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def campaign_cases(manifest):
    for module in manifest['modules']:
        for row in module.get('cases', []):
            op = row.get('compiled_code_le', '')
            if len(op)==8 and op.startswith('DF36') and len(row['stack80'])==1 and row['capture']==10:
                yield (row['stack80'][0],row['cw']),[module['tag'],row['id']]
        if module['tag']=='P87BCD':
            for trial,mode in product(module['manifest']['cases'],range(4)):
                yield (trial['input80'], f'{0x3ff | mode<<10:04X}'),['P87BCD',trial['id'],mode]


def select(exact, phase):
    for e,pc,sign in product(range(52,60),(0,2,3),range(2)):
        rows=[row for row in exact if row['exponent']==e and row['family']=='exact'
              and int(row['control'],16)>>8&3==pc and int(row['angle'][0],16)>>3==sign]
        yield 'exact',rows[(e+pc+sign)%len(rows)]
    for e,sign in product(range(52,60),range(2)):
        rows=sorted((r for r in exact if r['exponent']==e and r['family']=='retained'
                     and int(r['angle'][0],16)>>3==sign),key=lambda r:(r['tail'],r['remainder']))
        yield 'near-zero-residue',rows[0]
        yield 'nonzero-cell-edge',rows[-1]
    groups=defaultdict(dict)
    paired=defaultdict(list)
    for row in phase:
        key=(row['exponent'],row['tail'],row['prefix'])
        value=Fraction(row['phase'])
        groups[key].setdefault(value,row)
        paired[*key,value].append(row)
    for items in groups.values():
        ordered=[items[key] for key in sorted(items)]
        experiments=[(left,mid,right) for left,mid,right in combinations(ordered,3)
                     if left['bump']!=mid['bump'] and mid['bump']!=right['bump']]
        if experiments:
            for row in experiments[0]:
                yield 'phase-transition',row
    covered=set()
    for rows in paired.values():
        exp=rows[0]['exponent']
        if len(rows)==2 and exp not in covered:
            assert rows[0]['ratio_exponent']!=rows[1]['ratio_exponent']
            covered.add(exp)
            for row in rows:
                yield 'normalization-control',row


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('exact','phase','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args()
    exact,phase=read(args.exact),read(args.phase)
    assert exact['schema']=='palim8087-fbstp-exact-midpoints-v1' and exact['passed'] and not exact['native_capture']
    assert phase['schema']=='palim8087-fbstp-midpoint-phases-v1' and not phase['native_capture']
    package=read(EVIDENCE/'pcs86-transcendental-precision-dos-20261119.json')
    path=Path(package['export'])/'manifest.json'
    assert digest(path)==package['archives']['manifest.json']
    manifest=read(path)
    prepared=dict(campaign_cases(manifest))
    counts=Counter()
    new,existing,seen=[],[],set()
    for family,r in select(exact['results'],phase['results']):
        key=r['angle'],r['control']
        if key in seen:
            continue
        seen.add(key)
        recipe=dict(family=family,exponent=r['exponent'],opcode_le='DF36',stack80=[r['angle']],cw=r['control'],
                    capture_bytes=10,diagnostic_only=family!='exact',
                    software=dict(bcd80=r['bcd'],sw=r['sw'],tag=r['tag']))
        if 'prefix' in r:
            recipe['quotient_cell']={key:r[key] for key in ('tail','prefix','phase','ratio_exponent')}
        if key in prepared:
            existing.append(dict(recipe,existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe,id=f'FBM-{len(new)+1:03d}',native_result=None))
            counts[family]+=1
    report=dict(schema='palim8087-fbstp-midpoint-physical-plan-v1',capture_pending=True,
                added_to_dos_package=False,existing_campaign_id=manifest['suite_id'],
                existing_manifest_sha256=digest(path),software_reference='E8087 1.3',
                input_sha256={'exact':digest(args.exact),'phase':digest(args.phase)},counts=counts,
                existing_recipes=existing,rows=new)
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(report,stream,indent=2)
        stream.write('\n')
    print(len(new),'new;',len(existing),'existing;',dict(counts),flush=True)


if __name__=='__main__':
    main()
