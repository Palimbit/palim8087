# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe the normalized FYL2X result and handler at the overflow boundary."""
import argparse
from pathlib import Path
from collections import Counter
from itertools import product
from fractions import Fraction as F
from random import Random
from hashlib import sha256
from probe_fyl2x_normalization import normal, observe, load_reference, canonical_json, exponent_of, factor, J
from load_reference import decode_extended
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES
from probe_f2xm1_neighborhood import ROOT, source_hashes
from rounding_reference import round_value

def prediction(x,y,pc,rc,om):
    v=factor(x,pc)*decode_extended(y)
    e=exponent_of(abs(v))
    sign=v<0
    sig,carry,_,c1=round_value(abs(v)/F(2)**e+F(1,1<<140),sign,pc,rc)
    b=e+carry+16383
    flags=32
    tag=0
    if b>=32767:
        if not om:
            b-=24576
            flags=40
        elif rc in (0,3) or rc==(1 if sign else 2):
            b,sig,tag=32767,J,2
            flags=40 if rc in (0,3) else 32
        else:
            b,sig=32766,2*J-1
    return (int(sign)<<79|b<<64|sig),0x3fff|tag<<14,flags,c1

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    out = parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_fyl2x_normalization_overflow.py',
                            'tools/probe_fyl2x_normalization.py', 'tools/check_log_precision_exception.py',
                            'verification/rounding_reference.py', 'verification/fyl2x_normalization_reference.py',
                            'verification/log_factor_fixed.py', 'verification/log_precision_reference.py'))
    out.mkdir(parents=True)
    rng=Random(0x80876369)
    plan=[]
    for ex,frac,pc,rc,om in product((-16382,-4096,-2,2,4096,16383),(J//7,J//2),(0,2,3),range(4),range(2)):
        x=normal(ex,frac)
        v=abs(factor(x,pc))
        e=16383-exponent_of(v)
        sig=int(F(1<<64)/v*F(2)**(16383-e))
        if sig<J:
            e-=1
            sig*=2
        if e>16383:
            continue
        for dy in (-1,0,1):
            m=min(2*J-1,max(J,sig+dy))
            y=normal(e,m-J,rng.randrange(2))
            cw=0x77 | pc<<8 | rc<<10 | om<<3
            word,tag,flags,c1=prediction(x,y,pc,rc,om)
            pending = ['logarithm'] if flags & ~cw else []
            plan.append(dict(x=f'{x:020X}',y=f'{y:020X}',control=f'{cw:04X}',result_expected=f'{word:020X}',
                             tag_expected=f'{tag:04X}',flags=flags,c1=c1,events_expected=pending))
    frozen=canonical_json(plan)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x75c00,segment_gap=192)
    rows=[]
    stats=Counter()
    for r in plan:
        x,y,cw=(int(r[k],16) for k in ('x','y','control'))
        obs=observe(ref,'fyl2x',x,y,cw)
        sw=int(obs['sw'],16)
        z=obs['result']==r['result_expected'] and obs['tag']==r['tag_expected']
        flags=sw&63==r['flags']
        c1=sw>>9&1==r['c1']
        stats['total']+=1
        stats['value_tag']+=z
        stats['flags']+=flags
        stats['both']+=z and flags
        events=obs['events']==r['events_expected'] and obs['saved_control']==r['control']
        stats['all']+=z and flags and c1 and events
        rows.append(dict(r,**obs,word_tag_match=z,flags_match=flags,c1_match=c1))
    assert (out/'plan.json').read_bytes()==frozen and source_hashes(hashes)==hashes
    report=dict(schema='palim8087-fyl2x-normalized-overflow-scout-v1',counts=stats,results=rows,rtl_tested=False,
                native_capture=False,source_sha256=hashes,plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256=ref[1]['derived_image_sha256'],recipe_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(stats)


if __name__ == '__main__':
    main()

