# SPDX-License-Identifier: GPL-3.0-or-later
"""Separate output precision from the small-logarithm coefficient and product controls."""
import argparse
from collections import Counter
from fractions import Fraction
import json
from itertools import product
from pathlib import Path
from random import Random

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from log_pc53_reference import logarithm_offset, quotient_fields
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J
from probe_log_signed_holdout import normal_state
from tangent_seed_reference import encode

WITNESSES = (0xBFC690DBFF499C11B2B7, 0xBFC6CA4FF9CEEA57DD70, 0xBFC6D0A2F665033E571B,
             0x3FC6EF78944C40325AD5, 0xBFC58000000000000000, 0x3FC4949E35A12AB81EE3,
             0xBFD28D88756578C7AB5C)
PRECISIONS = {0: 24, 2: 53, 3: 64}


def near_boundary(coefficient, rng, pc, rc):
    best = None
    for _ in range(32):
        estimate = rng.randrange(J+J//8, 2*J-J//8)
        product_value = coefficient * estimate
        quantum = Fraction(2) ** (exponent_of(product_value) + 1 - PRECISIONS[pc])
        boundary = (product_value // quantum + Fraction(rc == 0,2)) * quantum
        sig = round(boundary / coefficient)
        error = abs(boundary - coefficient*sig)
        if best is None or error < best[0]:
            best = error, sig
    return best[1]


def inspect(op, x, y, pc, rc):
    delta = logarithm_offset(x, op=='fyl2xp1')
    f, *_, c = quotient_fields(delta)
    value = c * Fraction(2) ** (f-65) * abs(decode_extended(y))
    negative = (y>>79) ^ (delta < 0)
    eff = magnitude_rc(negative,rc)
    exact = negative<<79 | encode(value,pc,eff)
    round64 = abs(decode_extended(encode(value,3,eff)))
    q = Fraction(2) ** (exponent_of(value)-66)
    sticky = int(value / q) | int(value % q != 0)
    jam = (negative<<79) | encode(sticky*q,pc,eff)
    trunc = (negative<<79) | encode(int(value/q)*q,pc,eff)
    return dict(direct=f'{exact:020X}', through_64=f'{(negative<<79) | encode(round64,pc,eff):020X}',
                jam67=f'{jam:020X}', chop67=f'{trunc:020X}')


def requests(rng, compact):
    samples = set()
    for exponent, negative in product((-78,-73,-67,-64,-63,-59,-58,-57,-55,-51,-47,-45,-39,-36,-33,-32), (False,True)):
        raw = {0, J-1, *(rng.getrandbits(63) for _ in range(1 if compact else 3))}
        if exponent >= -63:
            align = 1 << (-exponent-negative)
            raw.add(rng.randrange(J)//align*align)
        samples.update((exponent,Fraction(J+v,J),negative) for v in raw)
    for x in WITNESSES:
        delta = decode_extended(x)
        e = exponent_of(abs(delta))
        samples.add((e,abs(delta)/Fraction(2)**e,delta<0))
    for e,m,negative in sorted(samples):
        delta, x, alternate = operands(e,m,negative)
        exp, *_, c = quotient_fields(delta)
        coefficient = c * Fraction(2) ** (exp-e-65)
        for pc,rc in product((0,3),range(4)):
            sign = rc%2 ^ negative
            effective = magnitude_rc(sign^negative,rc)
            near = near_boundary(coefficient,rng,pc,effective)
            if compact:
                mantissas = (near+(-1,1)[rc&1],)
            else:
                mantissas = (near-1,near,near+1,J)
            for mantissa in mantissas:
                scale = (-198,267)[sign]
                y = normal(scale,mantissa-J,sign)
                for name,arg in [('fyl2xp1',x)]+([('fyl2x',alternate)] if alternate is not None else []):
                    yield dict(operation=name,x=f'{arg:020X}',y=f'{y:020X}',control=f'{0xff|pc<<8|rc<<10:04X}',
                               pc=pc,rc=rc,source_offset=f'{x:020X}',boundary=mantissa==near)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    parser.add_argument('--compact',action='store_true')
    parser.add_argument('--seed',type=lambda s:int(s,0),default=0x8087_2464)
    args = parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    paths=(*SOURCE_FILES,'verification/log_pc53_reference.py','tools/probe_log_precision.py',
           'tools/probe_log_signed_holdout.py','tools/probe_log_exponent58.py',
           'tools/probe_log_intermediate_coefficient.py','tools/probe_fyl2xp1_unit_factor.py')
    hashes=source_hashes(paths)
    rng=Random(args.seed)
    ref=load_reference(start=0x85100,segment_gap=144)
    counts={pc:Counter() for pc in (0,3)}
    measured,failures=[],[]
    for row in requests(rng,args.compact):
        pc=row['pc']
        alternatives=inspect(row['operation'],int(row['x'],16),int(row['y'],16),pc,row['rc'])
        obs=observe(ref,row)
        measured.append(dict(row,**obs,alternatives=alternatives))
        group=counts[pc]
        group['observations']+=1
        group['normal_state']+=normal_state(obs)
        for name,expected in alternatives.items():
            group[name]+=normal_state(obs) and expected==obs['result']
        if alternatives['direct']!=obs['result'] or not normal_state(obs):
            failures.append(measured[-1])
    assert source_hashes(hashes)==hashes
    report=dict(schema='palim8087-log-precision-v1',native_capture=False,seed=args.seed,compact=args.compact,
                sources_sha256=hashes,linked_image_sha256=ref[1]['derived_image_sha256'],
                totals=counts,failures=failures,results=measured)
    out.mkdir(parents=True)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print({k:dict(v) for k,v in counts.items()},flush=True)
    for pc in (0,3):
        print(pc,[row for row in failures if row['pc']==pc][:3],flush=True)


if __name__=='__main__':
    main()
