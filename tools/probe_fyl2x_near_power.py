# SPDX-License-Identifier: GPL-3.0-or-later
"""Challenge the PC53 guarded FYL2X approximation on both sides of powers."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import bounds
from build_storage import is_build_output
from fyl2x_near_power_reference import J, near_power, qualified
from fyl2x_power_two_reference import evaluate
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes


def plan():
    rng=Random(0x8087_F1A)
    boundary=(0,1,64,65,959,960,1023,1024,1025,1088,1089,1983,1984,1985,2047)
    for power,upper,sy,rc in product((-16381,-1024,-257,-32,32,257,1024,16382),range(2),range(2),range(4)):
        for tail in (*boundary,*(rng.randrange(2048) for _ in range(8))):
            word=J-1-rng.randrange(8) if upper else 1+rng.randrange(8)
            x=normal(power-upper,word)
            y=normal(rng.randrange(-14000,14000),(rng.randrange(1<<52)<<11)|tail,sy)
            assert near_power(x)==power
            approximation=qualified(x,y,rc)
            exact=power*decode_extended(y)
            lo,hi=bounds('fyl2x',x,y)
            assert max(abs(lo-exact),abs(hi-exact))* (1<<58) < abs(exact)
            raw_power=normal(power,0)
            generic=evaluate(raw_power,y,2,rc)[0]
            yield dict(operation='fyl2x',x=f'{x:020X}',y=f'{y:020X}',rc=rc,
                       control=f'{0x2ff|rc<<10:04X}',power=power,upper=bool(upper),tail=tail,
                       approximation=f'{generic:020X}',qualified=approximation is not None)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'tools/probe_fyl2x_near_power.py','verification/fyl2x_near_power_reference.py',
           'verification/fyl2x_power_two_reference.py')
    hashes=source_hashes(paths)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x60010,segment_gap=64)
    counts=Counter()
    result=[]
    for r in json.loads(frozen):
        observed=observe(ref,r)
        match=observed['result']==r['approximation']
        assert observed['tag']=='3FFF' and int(observed['sw'],16)&0x383f==0x3820
        if r['qualified']:
            assert match,(r,observed)
        counts['qualified' if r['qualified'] else 'ambiguous']+=1
        counts['disagree']+=int(not match)
        result.append(dict(r,**observed,agrees=match))
    assert counts['disagree'] and source_hashes(paths)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fyl2x-pc53-near-power-v1',passed=True,native_capture=False,
                sources_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=result)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(dict(counts),flush=True)


if __name__=='__main__':
    main()
