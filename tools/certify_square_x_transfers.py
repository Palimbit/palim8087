# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact transfer/borrow identities and project reduction-word characterisation."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from square_x_fields_reference import C, evaluate, square_word
from tangent_frontend_reference import inputs
from cordic_reduce_reference import evaluate as reduce
from tangent_reference import LIMIT


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build'):p.error('output must be below build')
    counts=dict(reduction_words=0,copies_discarding_low_bits=0,zero_fraction_copies=0,
        fraction_alias_checks=0,square_increment_changes_Q=0)
    zeros=[]
    for raw in inputs():
        exponent=raw >> 64;sig=raw & ((1 << 64)-1)
        if not 16367<=exponent<=16382 or not sig >> 63 or raw>LIMIT:continue
        word,_,_,bad=reduce(sig << 3,16382-exponent);assert not bad
        fraction=word >> 3
        counts['reduction_words']+=1;counts['copies_discarding_low_bits']+=bool(word & 7)
        counts['zero_fraction_copies']+=fraction==0
        for low in range(8):
            alias=(word & ~7)|low
            assert alias >> 3 == fraction
            counts['fraction_alias_checks']+=1
        assert 0<=Fraction(word,1 << 82)-Fraction(fraction,1 << 79)<Fraction(1,1 << 79)
        high=fraction*fraction >> 64
        assert high >> 32 == fraction*fraction >> 96
        counts['square_increment_changes_Q']+=(high >> 32)!=((high+1) >> 32)
        if fraction==0:zeros.append(dict(input80=f'{raw:020X}',project_residual_word=f'{word:017X}'))
    matrix={}
    for carry in range(2):
        borrowed=0
        for left in range(8):
            for right in range(8):
                q,x,g,_,bad=evaluate(0,16,left,right,carry);assert not bad and q==0
                borrow=int(left+carry<=right);assert x==C-borrow
                assert g==(left-right-1+carry)%8
                borrowed+=borrow
        matrix[str(carry)]=dict(low_field_pairs=64,borrowed_fraction_unit=borrowed,
            no_fraction_borrow=64-borrowed)
    manifest=json.loads(a.manifest.read_text(encoding='utf-8'));angle=0x3FE18000000000000000
    prepared=[]
    for module in manifest['modules']:
        for case in module.get('cases',[]):
            if case['stack80']==[f'{angle:020X}'] and case.get('compiled_code_le')=='D9F2' and int(case['cw'],16)&63==63:
                prepared.append(dict(module=module['tag'],id=case['id'],crc16=case['crc16'],cw=case['cw']))
    assert len(prepared)==12
    w=square_word(1 << 63);q=w >> 3 >> 60;assert q==4 and w & 7==0
    x_cases=[dict(fraction_borrow=borrow,x80=f'{(16383 << 64)|(C-q-borrow):020X}') for borrow in [0,1]]
    files=['tools/certify_square_x_transfers.py','verification/square_x_fields_reference.py',
        'verification/tangent_frontend_reference.py','verification/cordic_reduce_reference.py',
        'verification/tangent_reference.py','verification/tangent_seed_reference.py',
        'verification/constant_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-square-X-transfer-certificate-v1',counts=counts,
        low_field_borrow_matrix=matrix,zero_fraction_copy_examples=zeros,
        existing_observation=dict(input80=f'{angle:020X}',cases=prepared,conditional_X_predictions=x_cases,
            assumptions='Input fraction reaches the square unchanged; count is 30; exact product without hidden prefix change; no inverse rotation; displayed X exponent assignment applies. Low-field behavior remains explicit.',
            original_chip_expected_values=False),
        identities=['floor(floor(P/2^64)/2^k/2^k)=floor(P/2^(64+2k))',
            'X=C-Q-1+floor((7+sum_grs-B_grs+carry_in)/8)',
            'fraction_borrow=(sum_grs+carry_in<=B_grs)'],
        hardware_observations=False,original_field_masks_qualified=False,original_controls_qualified=False,
        architectural_numeric_FPTAN_enabled=False,DOS_campaign_modified=False,
        limit='Own mathematical reduction words use generated constants and literal low bits, not certified native GRS. The former normalized-RNE profile remains a separate hypothesis.',
        manifest_sha256=hashlib.sha256(a.manifest.read_bytes()).hexdigest(),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in files})
    with a.output.open('x',encoding='utf-8',newline='\n') as out:out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(counts=counts,prepared_cases=len(prepared),low_field_borrow_matrix=matrix)))


if __name__=='__main__':main()
