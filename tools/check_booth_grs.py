# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the integer Booth/GRS instrument against independent exact products."""
import argparse
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from booth_grs_reference import compact, product_grs, increment_decision
from transcendental_product_reference import cases


def exact_word(a,b,bits):
    # Direct product, independently extracting G, R and OR of the lower tail.
    value = a*b
    cut = bits-2
    return ((value >> cut) << 1) | int(bool(value & ((1 << cut)-1)))


def validate(a,b,bits,counts,coverage):
    word, trace = product_grs(a,b,bits)
    assert word == exact_word(a,b,bits),(a,b,bits,word)
    for step in trace:
        used=2*(step['index']+1)
        prefix=b & ((1 << used)-1)
        # Exact rational invariant with a power-of-two denominator; signed
        # compact() is independent of the main/G/R/S update implementation.
        exact_numerator=a*(prefix-step['balance']*(1 << used))
        assert step['word']==compact(exact_numerator,used-3),(a,b,bits,step)
        assert -(1 << 68) <= step['main'] < 1 << 68
        assert -(1 << 69) <= step['summed']*8 < 1 << 69
        coverage['negative_partial'] += step['main'] < 0
        coverage['sticky_set'] += bool(step['grs'] & 1)
        coverage['digit_'+str(step['digit'])] += 1
    counts['products'] += 1
    counts['partial_invariants'] += len(trace)
    coverage['terminal_balance_set'] += trace[-1]['balance']
    coverage['exact_GRS_zero'] += word & 7 == 0
    coverage['RNE_tie_even'] += word & 15 == 4
    coverage['RNE_tie_odd'] += word & 15 == 12
    denominator=1 << bits
    q,r=divmod(a*b,denominator)
    for sign in [0,1]:
        for rc in range(4):
            expected=(2*r>denominator or (2*r==denominator and q&1)) if rc==0 else (
                bool(r and sign) if rc==1 else bool(r and not sign) if rc==2 else False)
            assert (word >> 3)+increment_decision(word,rc,sign)==q+expected
            counts['explicit_increment_checks'] += 1
    return word


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    if not args.output.resolve().is_relative_to(ROOT/'build'):
        parser.error('output must be a new directory below build')
    args.output.mkdir(parents=True,exist_ok=False)
    counts=dict(products=0,partial_invariants=0,explicit_increment_checks=0,short_path_equalities=0)
    coverage=dict(negative_partial=0,sticky_set=0,**{'digit_'+str(v):0 for v in [-1,0,1,2]})
    coverage.update(terminal_balance_set=0,exact_GRS_zero=0,RNE_tie_even=0,RNE_tie_odd=0)
    corpus=[]
    for bits in [4,6,8]:
        for a in range(1 << bits):
            for b in range(1 << bits):
                validate(a,b,bits,counts,coverage)
                if bits==4:corpus.append((a,b,bits))
    mask=(1 << 64)-1
    full_pairs=[(v >> 192,(v >> 128)&mask) for v in cases()]
    for a,b in full_pairs:
        validate(a,b,64,counts,coverage)
    rng=random.Random(0x8087B007)
    short_samples=[]
    for discarded,remaining in [(30,34),(40,24)]:
        for i in range(1100):
            base=[0,1,(1 << remaining)-1,1 << (remaining-1)][i] if i<4 else rng.getrandbits(remaining)
            b=base << discarded
            a=b if discarded==30 else rng.getrandbits(64)
            full=validate(a,b,64,counts,coverage)
            short=validate(a,base,remaining,counts,coverage)
            assert full==short
            counts['short_path_equalities'] += 1
            if i<4:short_samples.append(dict(discarded_zero_bits=discarded,multiplicand=f'{a:016X}',
                multiplier=f'{b:016X}',word=f'{full:017X}'))
    faults=['drop-sticky','sticky-xor','omit-terminal-balance','negative-complement-without-carry',
            'logical-negative-shift','sticky-as-integer-carry','premature-increment']
    killed={}
    for fault in faults:
        for a,b,bits in corpus+[(a,b,64) for a,b in full_pairs]:
            observed,_=product_grs(a,b,bits,fault)
            expected=exact_word(a,b,bits)
            if observed!=expected:
                killed[fault]=dict(a=f'{a:X}',b=f'{b:X}',quotient_bits=bits,expected=f'{expected:X}',observed=f'{observed:X}')
                break
        assert fault in killed,fault
    assert all(coverage.values())
    result=dict(schema='palim8087-booth-grs-instrument-v1',passed=True,counts=counts,coverage=coverage,
        deliberate_faults=killed,short_path_examples=short_samples,
        original_hardware=False,RTL_tested=False,numeric_FPTAN_enabled=False,
        original_instruction_timing=False,original_short_path_predicate_known=False,
        original_square_control_words_decoded=False,
        limits=['Mathematical recurrence/invariants, not native-chip data or decoded nanomachine controls.',
            'Short paths are conditional identities when omitted bits are zero; neither the branch predicate nor loop scheduling is qualified.',
            'RC/sign are explicit mathematical inputs; no FPTAN CW coupling, IEEE normalization, flags or silicon clock count is inferred.'],
        source_git_lf_sha256={p:hashlib.sha256((ROOT/p).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for p in
            ['verification/booth_grs_reference.py','verification/transcendental_product_reference.py','tools/check_booth_grs.py']})
    (args.output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(passed=True,counts=counts,faults_detected=len(killed))))


if __name__=='__main__':main()
