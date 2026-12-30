# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze an E8087 FBSTP sweep with controlled binary quotient residues."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from fbstp_fractional_reference import DECIMAL_MODULUS, packed_bcd
from load_reference import encode_normal
from probe_fbstp_midpoints import CANONICALIZE, capture

D=DECIMAL_MODULUS
M=5**18
TAILS=(0,1,2,3,4,5,7,9,12,15,16,17,21,24,28,31,32,33,39,47,63,64,65,79,95,111,127,128,
       129,147,159,175,191,207,223,239,247,251,254,255,256,257,287,303,383,511,777,1023)
PHASES=tuple(Fraction(n,16) for n in (1,5,9,13))


def ceil_div(n,d):
    return -(-n//d)


def integer_at_residue(rng, exponent, ratio_exponent, tail, phase):
    """Choose an integer from a cell of n*2**79 / 10**18."""
    bits=max(0,13+ratio_exponent)
    span=1<<bits
    lo=max(1<<exponent,ceil_div(D,1<<(1-ratio_exponent)))
    hi=min(1<<(exponent+1),D,ceil_div(D,1<<(-ratio_exponent)))
    if lo>=hi:
        return None
    if exponent>=43:
        residue=int((tail+phase)*M/span)
        candidate=(residue*pow(2,bits-61,M))%M
        low_period=ceil_div(lo-candidate,M)
        high_period=(hi-1-candidate)//M
        if low_period<=high_period:
            n=candidate+M*rng.randint(low_period,high_period)
            assert ((n<<79)//D)%span==tail
            return n
    else:
        for _ in range(5):
            n=rng.randrange(lo,hi)
            if ((n<<79)//D)%span==tail:
                return n
    return None


def plan():
    rng=Random(0x80759_128)
    rows={}
    for exponent in range(30,60):
        for ratio_exponent in range(-31,1):
            for tail in TAILS:
                if tail>=1<<max(0,13+ratio_exponent):
                    continue
                for phase in PHASES:
                    n=integer_at_residue(rng,exponent,ratio_exponent,tail,phase)
                    if n is not None:
                        rows[n]=exponent,ratio_exponent,tail
    for n,(exponent,ratio_exponent,tail) in sorted(rows.items()):
        raw=encode_normal(Fraction(2*n-1,2))
        q,remainder=divmod(n<<79,D)
        predicted=packed_bcd(raw)
        assert predicted is not None
        yield dict(angle=f'{raw:020X}',control='03FF',integer=n,exponent=exponent,
                   ratio_exponent=ratio_exponent,tail=tail,quotient=q,
                   quotient_remainder=remainder,predicted=f'{predicted:020X}')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    hashes=source_hashes([*CANONICALIZE,'tools/probe_fbstp_modular_midpoints.py',
                         'verification/fbstp_fractional_reference.py'])
    inputs=list(plan())
    frozen=canonical_json(inputs)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    reference=load_reference()
    rows=[]
    counts=Counter()
    for i,row in enumerate(inputs,1):
        observed=capture(reference,row)
        assert int(observed['sw'],16)&63==0
        counts[row['exponent'],observed['bcd']!=row['predicted']]+=1
        rows.append(dict(row,**observed))
        if i%512==0:
            print(i,len(inputs),flush=True)
    assert source_hashes(hashes)==hashes and (out/'plan.json').read_bytes()==frozen
    summary=[dict(exponent=exponent,match=counts[exponent,False],disagree=counts[exponent,True])
             for exponent in sorted({key[0] for key in counts})]
    report=dict(schema='palim8087-fbstp-modular-half-software-v1',native_capture=False,
                plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,
                linked_image_sha256=reference[1]['derived_image_sha256'],summary=summary,results=rows)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(summary,flush=True)


if __name__=='__main__':
    main()
