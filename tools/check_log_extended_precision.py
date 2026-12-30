# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate selected PC24/PC64 divider widths on archived and new final boundaries."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from load_reference import decode_extended
from log_pc53_reference import SCALE_SIGNIFICAND
from log_precision_reference import DIVISION_BITS, admitted, fields, result
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J
from probe_log_precision import WITNESSES, near_boundary
from probe_log_signed_holdout import normal_state


def plan(seed):
    rng = Random(seed)
    for exponent, negative, choice, pc, rc in product(
            (-78,-72,-66,-64,-63,-62,-59,-57,-53,-46,-43,-38,-34,-32), (0,1), range(2), (0,3), range(4)):
        fraction = rng.getrandbits(63)
        if choice and exponent >= -64 + (not negative):
            align = 1 << (-exponent-negative)
            fraction = fraction // align * align
        delta, x, alternate = operands(exponent, Fraction(J+fraction,J), negative)
        reduced, _, _, coefficient = fields(delta,*DIVISION_BITS[pc])
        c = coefficient * Fraction(2)**(reduced-exponent)
        sign = (choice ^ rc) & 1
        effective = magnitude_rc(sign ^ negative, rc)
        near = near_boundary(c,rng,pc,effective)
        for distance in (-1,0,1):
            y_exponent = 2-16383-exponent if choice and distance==0 else (127 if sign else -294)
            y = normal(y_exponent,near-J+distance,sign)
            cw = 0xff | pc << 8 | rc << 10
            for op,a in [('fyl2xp1',x)]+([('fyl2x',alternate)] if alternate is not None else []):
                yield dict(operation=op,x=f'{a:020X}',y=f'{y:020X}',control=f'{cw:04X}')
    for x, pc, rc, sign in product(WITNESSES,(0,3),range(4),(0,1)):
        y=normal(-29,0,sign)
        yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|pc<<8|rc<<10:04X}')


def sticky_boundaries(seed):
    rng=Random(seed)
    # At -78 the negative-offset Q59 quotient is floor(significand/48).
    # Propose candidates on that lattice, then check them with the full model.
    for pc, precision in ((2,53),(3,64)):
        selected=Counter()
        for _ in range(350000):
            if pc==2:
                hypothesis=rng.randrange(J//48+1,2*J//48-1)
                significand=48*hypothesis
                coefficient=(hypothesis*SCALE_SIGNIFICAND)>>55
            else:
                significand=rng.randrange(J,2*J)
                hypothesis=(significand<<67)//(3*J)
                coefficient=(hypothesis*SCALE_SIGNIFICAND)>>63
            for unsigned_y in (J,3*J//2,7*J//4):
                product_value=coefficient*unsigned_y
                bits=product_value.bit_length()-precision
                kept,tail=divmod(product_value,1<<bits)
                if not tail:
                    family='exact'
                elif tail==1<<(bits-1) and kept%2==0:
                    family='even-half'
                else:
                    continue
                if selected[family]>=12:
                    continue
                offset=-Fraction(significand,J*2**78)
                if fields(offset,*DIVISION_BITS[pc])[-1]!=Fraction(coefficient,1<<65):
                    continue
                selected[family]+=1
                for sign in (0,1):
                    rc=0 if family=='even-half' else (2 if sign else 1)
                    x=normal(-78,significand-J,1)
                    y=normal(0,unsigned_y-J,sign)
                    yield dict(operation='fyl2xp1',x=f'{x:020X}',y=f'{y:020X}',
                               control=f'{0xff|pc<<8|rc<<10:04X}',sticky_family=family)
            if sum(selected.values())==24:
                break
        assert dict(selected)=={'exact':12,'even-half':12}, (pc,selected)


def evaluate(row, sticky=True):
    x,y,cw = (int(row[key],16) for key in ('x','y','control'))
    one_plus = row['operation']=='fyl2xp1'
    assert admitted(x,y,one_plus,cw),row
    predicted = result(x,y,one_plus,cw,sticky=sticky)
    return f'{predicted:020X}'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pc53',type=Path,required=True)
    parser.add_argument('--captures',type=Path,nargs='+',required=True)
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    files=(*SOURCE_FILES,'tools/check_log_extended_precision.py','tools/probe_log_precision.py',
           'tools/probe_log_exponent58.py','verification/log_precision_reference.py','verification/log_pc53_reference.py')
    hashes=source_hashes(files)
    archived, holdout, failures = [], [], []
    totals={k:Counter() for k in ('archived','holdout')}
    inputs={}
    for path in (args.pc53,*args.captures):
        raw=path.read_bytes()
        capture=json.loads(raw)
        assert not capture['native_capture'] and source_hashes(capture['sources_sha256']) == capture['sources_sha256']
        inputs[path.parent.name]=sha256(raw).hexdigest()
        archived.extend(capture['archived']+capture['holdout'] if path==args.pc53 else capture['results'])
    reference=load_reference(start=0x92700,segment_gap=192)
    sticky_controls=Counter()
    planned=[*plan(0x8087_A246),*sticky_boundaries(0x80875364)]
    for group,rows in (('archived',archived),('holdout',planned)):
        for row in rows:
            expected=evaluate(row)
            obs=row if group=='archived' else dict(row,**observe(reference,row))
            pc=(int(row['control'],16)>>8)&3
            totals[group][pc]+=1
            if group=='holdout':
                holdout.append(obs)
            if row.get('sticky_family'):
                sticky_controls[f'{pc}-{row["sticky_family"]}']+=1
                assert evaluate(row,sticky=False)!=obs['result'],row
            if not normal_state(obs) or expected!=obs['result']:
                failures.append(dict(obs,predicted=expected,group=group))
    assert source_hashes(hashes)==hashes
    report=dict(schema='palim8087-log-extended-precision-v1',native_capture=False,
                sources_sha256=hashes,inputs_sha256=inputs,linked_image_sha256=reference[1]['derived_image_sha256'],
                totals=totals,sticky_negative_controls=sticky_controls,failures=failures,archived=archived,holdout=holdout)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print({group:dict(n) for group,n in totals.items()},len(failures),failures[:4],flush=True)
    assert not failures


if __name__=='__main__':
    main()
