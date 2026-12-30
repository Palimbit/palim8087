# SPDX-License-Identifier: GPL-3.0-or-later
"""Own constant-isolation experiments, not recovered Intel ROM or chip controls."""
from fractions import Fraction
import random
from fptan_reconstruction_reference import Profile,angle_words,reconstruct_fields
from cordic_reduce_reference import constants
from tangent_seed_reference import encode
from tangent_reference import LIMIT

CONTROL=Profile(constants='floor67',include_equal=True)
OFFSETS=tuple(range(-8,9))
SEED=0x8087C031


def prepare(raw,offsets):
    if len(offsets)!=16 or any(value not in OFFSETS for value in offsets):raise ValueError('offset vector')
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw>>79 or not sig>>63 or not 16367<=exponent<=16382 or raw>LIMIT:raise ValueError('domain')
    residual=sig<<(exponent-16364);q=0
    for i in range(16382-exponent,16):
        threshold=(angle_words('floor67')[i]+offsets[i])<<(15-i)
        if residual>=threshold:residual-=threshold;q|=1<<(15-i)
    assert 0<=residual<1<<67
    return residual,q


def evaluate(raw,offsets,trace=False):
    residual,q=prepare(raw,offsets)
    return reconstruct_fields(residual,q,CONTROL,trace)


def single(raw,index,offset):
    offsets=[0]*16;offsets[index]=offset
    residual,q=prepare(raw,tuple(offsets))
    if q!=1<<(15-index):raise ValueError('probe is not single-rotation for this hypothesis')
    return reconstruct_fields(residual,q,CONTROL)


def jobs(excluded):
    used=set(excluded);rng=random.Random(SEED);result=[]
    for i in range(1,16):
        center=Fraction(constants()[i]['lower']);n=0
        while n<32:
            tail=Fraction((1<<63)|rng.getrandbits(63),1<<83)
            raw=encode(center+tail,3,0)
            if raw in used:continue
            # Establish the isolated mask for EVERY candidate before asking the oracle.
            for offset in OFFSETS:single(raw,i,offset)
            result.append(dict(angle=f'{raw:020X}',index=i,ordinal=n,
                cohort='calibration' if n<16 else 'single-validation'))
            used.add(raw);n+=1
    result.sort(key=lambda row:(row['cohort']!='calibration',row['index'],row['ordinal']))
    for exponent in range(16367,16383):
        n=0
        while n<16:
            raw=(exponent<<64)|(1<<63)|rng.getrandbits(63)
            if raw>LIMIT or raw in used:continue
            result.append(dict(angle=f'{raw:020X}',cohort='mixed-validation'))
            used.add(raw);n+=1
    assert len(result)==736 and len({row['angle'] for row in result})==736
    return result


def fit(observations):
    rows=[];representative=[0]*16
    floor=angle_words('floor67');nearest=angle_words('nearest67')
    for i in range(1,16):
        probes=[v for v in observations if v['cohort']=='calibration' and v['index']==i]
        if len(probes)!=16:raise ValueError('incomplete calibration')
        scores=[]
        for offset in OFFSETS:
            xy=xs=ys=0
            for row in probes:
                predicted=single(int(row['angle'],16),i,offset)
                x,y=predicted['x']==row['x'],predicted['y']==row['y'];xs+=x;ys+=y;xy+=x and y
            scores.append(dict(offset=offset,x=xs,y=ys,both=xy))
        admitted=[v['offset'] for v in scores if v['both']==16]
        selected=min(admitted,key=lambda d:(abs(d-(nearest[i]-floor[i])),abs(d),d)) if admitted else None
        representative[i]=selected
        rows.append(dict(index=i,admitted_offsets=admitted,representative=selected,scores=scores))
    return dict(indices=rows,representative_offsets=representative if None not in representative else None,
        all_indices_consistent=all(row['admitted_offsets'] for row in rows),
        selection='Among offsets fitting ALL calibration pairs, nearest the mathematically generated nearest67 constant; then smallest magnitude, then signed order. Not inferred ROM contents.')
