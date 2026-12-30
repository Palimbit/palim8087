# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast a common masked F2XM1 interval in PC24 and PC53."""
import argparse
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from f2xm1_division_exact_reference import FRACTION_MASK, INTEGER_BIT, potentially_exact
from build_storage import is_build_output
from f2xm1_full_directed_reference import LOWER, UPPER as HIGH
from f2xm1_masked_grid_reference import admission as old_word
from f2xm1_nearest_boundary_reference import nearest_choices, preliminary
from f2xm1_nearest_divisor_reference import HIGHER as EARLY_HIGH, LOWER as EARLY_LOW
from f2xm1_nearest_divisor_reference import product_bounds, rounding_direction as earlier_nearest
from f2xm1_nearest_underflow_reference import NORMAL_PRODUCT
from f2xm1_reference import PRECISIONS
from probe_f2xm1_directed_conditions import observe

LOW = LOWER + 8


def old_direction(raw, pc, rc, word):
    if word is None:
        return None
    if rc == 0:
        return earlier_nearest(raw, pc, rc, word)
    if rc in (1, 3):
        return 0
    low, high, quantum = product_bounds(raw, pc)
    return 1 if low // quantum == high // quantum and high % quantum <= quantum // 2 else None


def selection(raw,pc,rc):
    if potentially_exact(raw):
        return None,None
    shift=64-PRECISIONS[pc]
    q=1<<(72+shift)
    frac=raw&FRACTION_MASK
    low,high=frac*LOW,frac*HIGH
    if high>=NORMAL_PRODUCT:
        return None,None
    floor=low//q
    if rc==0:
        first,last=min(nearest_choices(low,q)),max(nearest_choices(high,q))
        first_high=preliminary(high,q)
        if first*q==NORMAL_PRODUCT and first_high>=NORMAL_PRODUCT:
            return None,None
        direction=first-floor if first_high//q==floor else None
    elif rc==2:
        if high>NORMAL_PRODUCT-q//2:
            return None,None
        first,last=((i+q-1)//q for i in (low,high))
        direction=1 if high<=floor*q+q//2 else None
    else:
        first,last=floor,high//q
        direction=0
    return (first<<shift,direction) if first==last else (None,None)

def compare_case(row,rc,c1,word):
    flags=48 if rc in (0,3) else 32
    return (int(row['result'],16)==word and row['flags']==flags
            and row['tags']=='BFFF' and (c1 is None or c1==row['c1']))



def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--historical-build-root',type=Path,required=True)
    args=parser.parse_args()
    folder=args.output.resolve()
    pool=args.historical_build_root.resolve()
    if not is_build_output(folder,ROOT) or folder.exists():
        parser.error('new build directory required')
    files=(*SOURCE_FILES,'tools/probe_f2xm1_reduced_narrow_bound.py','tools/probe_f2xm1_directed_conditions.py',
           'verification/f2xm1_division_exact_reference.py','verification/f2xm1_full_directed_reference.py',
           'verification/f2xm1_masked_grid_reference.py','verification/f2xm1_nearest_divisor_reference.py',
           'verification/f2xm1_nearest_boundary_reference.py')
    hashes=source_hashes(files)
    inputs=(
        'palim8087-f2xm1-nearest-20261118/build/nearest-capture/result.json',
        'palim8087-f2xm1-double-round-20261118/build/software-quarters-lf/result.json',
        'palim8087-f2xm1-divisor-20261118/build/binary-neighbors-lf/result.json',
        'palim8087-f2xm1-directed-20261118/build/software-lf/result.json',
        'palim8087-f2xm1-pc53-chop-20261118/build/reduced-capture/result.json',
    )
    assert (-(-NORMAL_PRODUCT//LOW),-(-NORMAL_PRODUCT//HIGH))==(-(-NORMAL_PRODUCT//EARLY_LOW),-(-NORMAL_PRODUCT//EARLY_HIGH))
    historical=defaultdict(Counter)
    hist_failures=[]
    for name in inputs:
        rows=json.loads((pool/name).read_bytes())['results']
        for row in rows:
            pc,rc,raw=row['pc'],row.get('rc',0),int(row['raw'],16)
            if pc not in (0,2) or raw>>64!=1 or potentially_exact(raw):
                continue
            count=historical[pc,rc]
            count['total']+=1
            word,direction=selection(raw,pc,rc)
            prior=old_word(raw,pc,rc)
            if prior is not None:
                assert prior==word
            if word is None:
                continue
            count['admitted']+=1
            count['new-word']+=prior is None
            earlier=old_direction(raw,pc,rc,prior)
            count['new-C1']+=direction is not None and earlier is None
            if 'f2xm1' in row:
                observed=row['f2xm1']
            else:
                observed=dict(result=row['result'],tags=row['tag'],flags=row['flags'],c1=(int(row['sw'],16)>>9)&1)
            if not compare_case(observed,rc,direction,word):
                count['disagrees']+=1
                hist_failures.append(dict(raw=f'{raw:020X}',pc=pc,rc=rc,candidate=f'{word:020X}',old=None if prior is None else f'{prior:020X}',candidate_c1=direction,observed=observed))
    print('historical',json.dumps({f'{pc}-{rc}':value for (pc,rc),value in historical.items()}),flush=True)
    rng=Random(0x8053_2472)
    groups=defaultdict(list)
    for pc in (0,2):
        q=1<<(136-PRECISIONS[pc])
        units=range((INTEGER_BIT*HIGH)//q+1,NORMAL_PRODUCT//q)
        fractions=set()
        for unit in [*rng.sample(units,256),NORMAL_PRODUCT//q-1,NORMAL_PRODUCT//q]:
            for part in (0,1,2,3):
                for coeff in (LOW,HIGH,EARLY_LOW,EARLY_HIGH):
                    target=(unit*q+part*q//4)//coeff
                    fractions.update(range(target-2,target+3))
        for frac in sorted(fractions):
            if not INTEGER_BIT<=frac<NORMAL_PRODUCT//HIGH:
                continue
            raw=1<<64|frac
            for rc in range(4):
                word,direction=selection(raw,pc,rc)
                before=old_word(raw,pc,rc)
                if before is not None:
                    assert word==before
                if word is None:
                    grp='ambiguous'
                elif before is None:
                    grp='new-word'
                elif direction is not None and old_direction(raw,pc,rc,before) is None:
                    grp=f'new-C1-{direction}'
                else:
                    grp='previous'
                groups[pc,rc,grp].append((raw,word,direction))
    plan=[]
    for (pc,rc,group),cases in sorted(groups.items()):
        for raw,word,direction in rng.sample(cases,min(len(cases),64)):
            plan.append(dict(raw=f'{raw:020X}',pc=pc,rc=rc,group=group,cw=f'{0xff|pc<<8|rc<<10:04X}',
                             candidate=f'{word:020X}' if word is not None else None,candidate_c1=direction))
    folder.mkdir(parents=True)
    frozen=canonical_json(plan)
    (folder/'plan.json').write_bytes(frozen)
    ref=load_reference()
    new=defaultdict(Counter)
    results=[]
    for index,row in enumerate(json.loads(frozen),1):
        raw=int(row['raw'],16)
        pc,rc,group=row['pc'],row['rc'],row['group']
        count=new[pc,rc,group]
        count['total']+=1
        a,b=(observe(ref,row,bit) for bit in (0,1))
        assert a==b
        if row['candidate'] is not None:
            count['agrees']+=compare_case(a,rc,row['candidate_c1'],int(row['candidate'],16))
        results.append(dict(row,observed=a))
        if index%256==0: print(index,flush=True)
    assert source_hashes(files)==hashes and (folder/'plan.json').read_bytes()==frozen
    receipt=dict(schema='palim8087-reduced-masked-narrow-qualification-probe-v1',sources_sha256=hashes,
        ran=True, passed_word_and_c1=not hist_failures and all(r['agrees']==r['total'] for k,r in new.items() if k[-1]!='ambiguous'),
        native_capture=False, script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        plan_sha256=sha256(frozen).hexdigest(), historical_sha256={i:sha256((pool/i).read_bytes()).hexdigest() for i in inputs},
        historical_counts={f'{pc}-{rc}':v for (pc,rc),v in historical.items()}, historical_failures=hist_failures,
        new_counts={f'{pc}-{rc}-{group}':v for (pc,rc,group),v in new.items()}, cases=len(results), results=results)
    (folder/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps({k:receipt[k] for k in ('passed_word_and_c1','cases','new_counts')}))


if __name__=='__main__':
    main()
