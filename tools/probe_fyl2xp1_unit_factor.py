# SPDX-License-Identifier: GPL-3.0-or-later
"""Test whether E8087 FYL2XP1 with tiny X and Y=1 has a fixed coefficient."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from binary_transcendental_reference import log2_bounds
from f2xm1_reference import PRECISIONS, ln2_words
from load_reference import decode_extended
from tangent_seed_reference import encode

J=1<<63


def plan():
    rng=Random(0x8087_1F91)
    for exponent in (-4000,-128,-66,-65,-64,-63):
        fractions={0,1,J-1}
        fractions.update(rng.randrange(J) for _ in range(21))
        for fraction,sign,pc,rc in product(sorted(fractions),range(2),(0,2,3),range(4)):
            raw=normal(exponent,fraction,sign)
            yield dict(operation='fyl2xp1',x=f'{raw:020X}',y=f'{normal(0,0):020X}',exponent=exponent,sign=sign,pc=pc,rc=rc,
                       control=f'{0xff|pc<<8|rc<<10:04X}')


def magnitude_rc(sign,rc):
    return 3-rc if sign and rc in (1,2) else rc


def possible_coefficient(word,input_magnitude,pc,rc):
    """Conservative closed bounds for exact multiply and final rounding."""
    magnitude=abs(decode_extended(word))
    exponent=(word>>64)&0x7fff
    assert 0<exponent<0x7fff and word&J
    forward=Fraction(2)**(exponent-16383+1-PRECISIONS[pc])
    back=forward/2 if word&((1<<64)-1)==J else forward
    if rc==0:
        return (magnitude-back/2)/input_magnitude,(magnitude+forward/2)/input_magnitude
    if rc==2:
        return (magnitude-back)/input_magnitude,magnitude/input_magnitude
    return magnitude/input_magnitude,(magnitude+forward)/input_magnitude


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output under build required')
    frozen=canonical_json(list(plan()))
    hashes=source_hashes([*SOURCE_FILES,'tools/probe_fyl2xp1_unit_factor.py'])
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    ln_low,ln_high=ln2_words()
    factor=Fraction(1<<193,ln_low+ln_high)
    bins=defaultdict(list)
    counts=Counter()
    results=[]
    for index,item in enumerate(json.loads(frozen),1):
        stated=observe(ref,item)
        raw=int(item['x'],16)
        val=decode_extended(raw)
        word=int(stated['result'],16)
        rc=magnitude_rc(item['sign'],item['rc'])
        pc=item['pc']
        assert word>>79==item['sign'] and stated['tag']=='3FFF' and int(stated['sw'],16)&0x383f==0x3820
        low,high=sorted(abs(v) for v in log2_bounds(val,True))
        first=encode(low,pc,rc)|(item['sign']<<79)
        last=encode(high,pc,rc)|(item['sign']<<79)
        assert first==last
        linear=encode(abs(val)*factor,pc,rc)|(item['sign']<<79)
        group=item['exponent'],item['sign'],pc
        cell=possible_coefficient(word,abs(val),pc,rc)
        bins[group].append(cell)
        counts[group,'rows']+=1
        counts[group,'exact-log-differences']+=int(first!=word)
        counts[group,'linear-differences']+=int(linear!=word)
        results.append(dict(item,**stated,mathematical=f'{first:020X}',linear=f'{linear:020X}'))
        if index%576==0:
            print(index,flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    summary=[]
    for group,cells in sorted(bins.items()):
        lo=max(l for l,h in cells)
        hi=min(h for l,h in cells)
        e,sign,pc=group
        summary.append(dict(exponent=e,sign=sign,pc=pc,
                            rows=counts[group,'rows'],exact_log_differences=counts[group,'exact-log-differences'],
                            linear_differences=counts[group,'linear-differences'],any_fixed_coefficient_possible=lo<=hi,
                            excess_lower_bound_ulps_64=float((lo-factor)*(1<<63)),
                            excess_upper_bound_ulps_64=float((hi-factor)*(1<<63))))
    assert any(not r['any_fixed_coefficient_possible'] for r in summary)
    receipt=dict(schema='palim8087-fyl2xp1-unit-factor-v1',native_capture=False,
                 plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,
                 linked_image_sha256=ref[1]['derived_image_sha256'],summary=summary,results=results)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(len(results),sum(not r['any_fixed_coefficient_possible'] for r in summary),flush=True)


if __name__=='__main__':
    main()
