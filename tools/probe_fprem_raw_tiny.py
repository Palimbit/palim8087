# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe FPREM raw exits and gradual underflow with historical E8087."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from probe_f2xm1_neighborhood import ROOT, SOURCE_FILES, canonical_json, load_reference, source_hashes
from probe_scale_denormal_finite import J, SIGN, observe, row
from remainder_denormal_observations import observations
from remainder_reference import evaluate

INFINITY = 0x7fff8000000000000000
MASKS = range(16)


def request(family,a,b,ta,tb,index,um,dm,cc):
    cw = 0x00ed | dm<<1 | um<<4 | (0,2,3)[index%3]<<8 | (index>>2&3)<<10 | (index>>4&1)<<12
    return row(family,a,b,[ta,tb],cw,index%8,cc,0xf8)


def plan():
    rng = Random(0x8087F8)
    exponents = sorted(set((1,2,63,64,65,16383,32766,*rng.sample(range(3,32766),24))))
    for i,(exp,sa,sb,um,dm) in enumerate(product(exponents,(0,SIGN),(0,SIGN),range(2),range(2))):
        yield request('pseudo',exp<<64|sa,INFINITY|sb,0,2,i,um,dm,i%16)
    for i,(exp,sa,cc) in enumerate(product((1,32766),(0,SIGN),MASKS)):
        yield request('pseudo-history',exp<<64|sa,INFINITY|(SIGN if i&1 else 0),0,2,i,1,1,cc)
    for leading in range(1,64):
        for i,(exp,sa,sb,um) in enumerate(product((max(1,leading//2),leading+1,32766),
                                                  (0,SIGN),(0,SIGN),range(2))):
            sig = (1<<(63-leading)) | rng.randrange(1<<(63-leading))
            family = 'tiny' if exp<=leading else 'normalizable'
            yield request(family,exp<<64|sig|sa,INFINITY|sb,0,2,i+leading,um,i>>1&1,(leading+i)%16)
    for i,(exp,gap,sa,sb,um,prior) in enumerate(product((65,16383,30000),
            (-64,-1,0,1,62,63,64,65),(0,SIGN),(0,SIGN),range(2),(0,15))):
        a,b=((exp+gap)<<64)|sa,(exp<<64)|J|sb
        yield request('finite-pseudo',a,b,0,0,i,um,i>>1&1,prior)
    # A nonzero tiny numerator with a finite modulus and canonical D use
    # separate validation domains.
    for i,(exp,b,sign,um) in enumerate(product((1,2,63,64,65,32766),
                                               (1<<64|J,16383<<64|J),(0,SIGN),range(2))):
        yield request('finite-diagnostic',exp<<64|1|sign,b,0,0,i,um,1,i%16)
    for i,(sign,um,dm) in enumerate(product((0,SIGN),range(2),range(2))):
        yield request('D-diagnostic',1|sign,INFINITY,2,2,i,um,dm,i%16)
        yield request('zero-control',sign,INFINITY,1,2,i,um,dm,i%16)
        yield request('normal-control',1<<64|J|sign,INFINITY,0,2,i,um,dm,i%16)


def finite_plan():
    rng = Random(0x87000F8)
    for leading in range(1,64):
        for i,(exp,delta,um,sign) in enumerate(product(
                sorted({1,max(1,leading//2),leading}),(-1,0,1,16383),range(2),(0,SIGN))):
            divisor_exp=max(1,exp+delta)
            sig=(1<<(63-leading)) | rng.randrange(1<<(63-leading))
            family='tiny-copy' if divisor_exp>exp else 'tiny-wrap' if not um else 'tiny-gradual'
            yield request(family,sign|exp<<64|sig,divisor_exp<<64|J|rng.randrange(J)|
                          (SIGN if i&2 else 0),0,0,i+leading,um,i>>1&1,(leading+i)%16)
        for exp in (leading+1, 0x3fff, 0x7ffd):
            sig=(1<<(63-leading)) | rng.randrange(1<<(63-leading))
            yield request('normalizable-copy',exp<<64|sig|rng.choice((0,SIGN)),
                          (exp+1)<<64|J|rng.randrange(J)|rng.choice((0,SIGN)),0,0,leading,0,1,leading%16)

    # Build witnesses directly in units of the least extended denormal.
    # Exponent 1 and J clear represent those same units as an unnormal.
    for pc in (0,2):
        unit=1<<{0:40,2:11}[pc]
        values=sorted({1,J-1,*((n*unit+unit//2+offset)
                               for n in (0,1,2,J//unit-1) for offset in (-1,0,1))})
        for i,(sig,sign,rc,pm,um) in enumerate(product(values,(0,SIGN),range(4),range(2),range(2))):
            cw=0x00cf|pc<<8|rc<<10|pm<<5|um<<4
            yield row('tiny-gradual-edge' if um else 'tiny-wrap-edge',sign|1<<64|sig,
                      1<<64|J|rng.randrange(J)|(SIGN if i&2 else 0),[0,0],cw,i%8,(i>>2)%16,0xf8)

    for i,(sig,sign,b_sign,dm,um,pc,rc) in enumerate(product(
            (1,0x1512,J-1),(0,SIGN),(0,SIGN),range(2),range(2),(0,2,3),range(4))):
        cw=0x00ed|pc<<8|rc<<10|um<<4|dm<<1
        yield row('D-infinity' if dm else 'D-infinity-pre',sig|sign,INFINITY|b_sign,
                  [2,2],cw,i%8,(i>>2)%16,0xf8)


def denormal_normal_plan():
    rng = Random(0xD8087)
    for leading in range(1,64):
        for i,(exp,um,dm,sign) in enumerate(product((1,2,3,16383,32766),range(2),range(2),(0,SIGN))):
            a=sign|(1<<(63-leading))|rng.randrange(1<<(63-leading))
            b=exp<<64|J|rng.randrange(J)|(SIGN if i>>2&1 else 0)
            family='D-normal-pre' if not dm else 'D-normal-copy' if exp>1 else 'D-normal-gradual' if um else 'D-normal-wrap'
            yield request(family,a,b,2,0,i+leading,um,dm,(i+leading)%16)

    # Exact half, either side of the midpoint, and the carry into J at exp 0.
    # Include P unmasked at exponent 1 and controls across the raw exponent cutoff.
    for pc in (0,2):
        unit=1<<{0:40,2:11}[pc]
        values=sorted({1,J-1,*((n*unit+unit//2+offset)
                               for n in (0,1,J//unit-1) for offset in (-1,0,1))})
        for i,(sig,sign,rc,pm,exp) in enumerate(product(values,(0,SIGN),range(4),range(2),(1,2))):
            cw=0x00df|pc<<8|rc<<10|pm<<5
            yield row('D-normal-gradual-edge' if exp==1 else 'D-normal-copy-edge',
                      sign|sig,exp<<64|J|rng.randrange(J)|(SIGN if i&2 else 0),
                      [2,0],cw,i%8,(i>>2)%16,0xf8)


def historical_denormal_plan():
    # Keep the exact 58 contexts selected by the original November software probe.
    for i,(identifier,image) in enumerate(observations()):
        cw=int.from_bytes(image[:2],'little')
        if cw&63!=63 or i//2%13:
            continue
        a=int.from_bytes(image[14:24],'little')
        b=int.from_bytes(image[24:34],'little')
        status=int.from_bytes(image[2:4],'little')
        denormal=a>>64&0x7fff==0
        prefix='D-normal' if denormal else 'tiny'
        family=prefix+('-gradual' if (b>>64&0x7fff)==1 else '-copy')
        yield dict(row(family,a,b,[2 if denormal else 0,0],cw,status>>11&7,
                       cc(f'{status:04X}'),0xf8),historic_case=identifier)


def cc(sw):
    sw=int(sw,16)
    return (sw>>11&8)|(sw>>8&7)


def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build output required')
    hashes=source_hashes((*SOURCE_FILES,'tools/probe_fprem_raw_tiny.py',
        'tools/probe_scale_denormal_finite.py','tools/check_e8087_revision_controls.py',
        'verification/remainder_reference.py','verification/scale_nan_remainder_c2_reference.py',
        'verification/context_reference.py','verification/load_reference.py',
        'verification/rounding_reference.py','verification/remainder_denormal_observations.py'))
    requests=[*plan(),*finite_plan(),*denormal_normal_plan(),*historical_denormal_plan()]
    frozen=canonical_json(requests)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference(start=0x75f00,segment_gap=192)
    prior=hybrid_reference(json.loads((ROOT/'private/e8087/intake.json').read_bytes()),0x7d000,128)
    results,failures,version_deltas,counts=[],[],[],Counter()
    for i,r in enumerate(requests):
        current=observe(ref,r)
        counts[r['family']]+=1
        modeled=r['family'] not in ('finite-diagnostic','D-diagnostic','zero-control','normal-control')
        item=dict(r,observed=current,modeled=modeled)
        if modeled:
            a,b,cw=(int(r[key],16) for key in ('a','b','cw'))
            data,tag,flags,unsupported,raw_cc,known_cc,_=evaluate(a,b,*r['tags'],r['cc'],15,cw>>4&1,cw>>1&1,cw&1,
                                                                precision=cw>>8&3,rounding=cw>>10&3)
            assert not unsupported and known_cc in (0,4)
            before_exception=bool(flags&3&~cw)
            assert before_exception==r['family'].endswith('-pre')
            expected=(f'{a if before_exception else data:020X}',r['tags'][0] if before_exception else tag,
                      flags,None if before_exception else raw_cc)
            def fields(v):
                return v['result'],v['tag'],v['flags'],None if before_exception else cc(v['sw'])
            if fields(current)!=expected:
                failures.append(dict(item,expected=expected))
            if i%17==0 or 'historic_case' in r:
                common=dict(r,cc=r['cc'] & ~6)
                latest=current if common==r else observe(ref,common)
                assert fields(latest)==fields(current)
                earlier=observe(prior,common)
                counts['runtime-1.1-repeated']+=1
                item['earlier_runtime']={'input_cc':common['cc'],**earlier}
                if fields(earlier)!=expected:
                    version_deltas.append(dict(common,current=latest,earlier=earlier,expected=expected))
        results.append(item)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-fprem-raw-tiny-software-v3',passed=not failures,native_capture=False,
                plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256={'1.3':ref[1]['derived_image_sha256'],'1.1':prior[1]['derived_image_sha256']},
                sources_sha256=hashes,counts=counts,results=results,failures=failures,version_deltas=version_deltas)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts,len(failures),'disagreements,',len(version_deltas),'earlier runtime differences',flush=True)
    return int(bool(failures))


if __name__=='__main__':
    raise SystemExit(main())
