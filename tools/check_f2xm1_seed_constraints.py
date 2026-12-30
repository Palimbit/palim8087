# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify exclusions and validate a frozen reciprocal-coordinate seed."""
import argparse,hashlib,itertools,json,random,sys
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_seed_constraints as inverse
from f2xm1_reciprocal_seed_reference import constants,seed
from f2xm1_seed_envelope_reference import evaluate,denominator,A,BLOW,BHIGH
from f2xm1_seed_alias_inputs import generate
from tangent_seed_reference import encode


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['observations','aliases','alias-inputs','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build file required')
    out.mkdir(parents=True)
    inputs=['evidence/f2xm1-reference.json','evidence/f2xm1-precision-domain.json','evidence/f2xm1-reconstruction-observations.json']
    rows=list({r['angle']:r for f in inputs for r in json.loads((ROOT/f).read_text())['results'] if r['pc']==3 and r['rc']==0 and 16320<=int(r['angle'],16)>>64<=16366}.values())
    assert len(rows)==301;checks=0;proofs=[]
    families=[dict(bits=bits,mode=mode) for bits,mode in inverse.FAMILIES]
    families += [dict(bits=bits,mode='floor' if bits else 'exact',numerator_bits=n,denominator_bits=d,
        denominator_mode=dm,coordinate_scale=scale) for bits,n,d,dm,scale in itertools.product([0,67,68],[0,64,67,68],[64,67,68],['floor','nearest','ceil'],[1,3])]
    assert len(families)==231
    for ordinal,controls in enumerate(families):
        bounds=[(inverse.inverse_outer(int(r['angle'],16),int(r['result'],16),**controls),r) for r in rows]
        low=max(bounds,key=lambda v:v[0]['lower']);high=min(bounds,key=lambda v:v[0]['upper'])
        gap=low[0]['lower']-high[0]['upper'];assert gap>0;checks+=1
        proofs.append(dict(controls=controls,coefficient_grid_bits=128,gap=gap,gap_units72=str(Fraction(gap,1<<56)),
            lower_witness=dict(angle=low[1]['angle'],result=low[1]['result'],bounds=low[0]),
            upper_witness=dict(angle=high[1]['angle'],result=high[1]['result'],bounds=high[0])))
        if (ordinal+1)%40==0:print(json.dumps(dict(excluded=ordinal+1)),flush=True)
    scores=[]
    for ma,mb,dbits,dm,chop in itertools.product(['floor','nearest','ceil'],['floor','nearest','ceil'],[0,64,67,68],['floor','nearest','ceil','odd'],[False,True]):
        if dbits==0 and dm!='floor':continue
        aw,bw=constants(ma,mb);bad=[r['angle'] for r in rows if seed(int(r['angle'],16),aw,bw,dbits,dm,chop)!=int(r['result'],16)]
        scores.append(dict(controls=[ma,mb,dbits,dm,chop],matches=301-len(bad),mismatches=bad))
    admitted=[r for r in scores if r['matches']==301];assert len(scores)==234 and len(admitted)==6;checks+=1
    assert constants('nearest','floor')[0]==constants('ceil','floor')[0] and constants('floor','nearest')[1]==BLOW;checks+=1
    fresh=json.loads(a.observations.read_text());aliases=json.loads(a.aliases.read_text())
    assert fresh['capture_checks_passed'] and fresh['frozen_before_capture'] and fresh['admitted_mismatches']==0 and fresh['outside_envelope']==0
    assert aliases['capture_checks_passed'] and aliases['outside_envelope']==0
    for r in rows+fresh['results']+aliases['results']:
        raw=int(r['angle'],16);pred=evaluate(raw);actual=int(r['result'],16)
        assert pred['lower']<=actual<=pred['upper'];checks+=1
        if not pred['unsupported']:assert actual==pred['data'];checks+=1
        x=Fraction(raw&((1<<64)-1))*Fraction(2)**((raw>>64)-16383-63)
        for b in [BLOW,BHIGH]:
            exact=(Fraction(A,1<<66)-x/2+Fraction(b,1<<69)*x*x/4)*(1<<66)
            direct=-(-exact.numerator//exact.denominator)
            assert denominator(raw,b)==direct;checks+=1
    rng=random.Random(0xf2c128)
    for _ in range(128):
        n=rng.randrange(1<<63,1<<64);d=rng.randrange(1<<66,1<<67)
        assert inverse.encode_ratio(n,d)==encode(Fraction(n,d),3,0);checks+=1
    alias_inputs=json.loads(a.alias_inputs.read_text());assert generate()==alias_inputs;checks+=1
    sources=['verification/f2xm1_seed_constraints.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_envelope_reference.py','verification/f2xm1_seed_alias_inputs.py',
        'verification/f2xm1_reference.py','verification/tangent_seed_reference.py','verification/rounding_reference.py',
        'verification/load_reference.py','tools/check_f2xm1_seed_constraints.py']
    result=dict(schema='palim8087-f2xm1-seed-constraint-audit-v1',passed=True,checks=checks,training_inputs=301,
        rejected_families=proofs,reciprocal_scores=scores,admitted_reciprocal_profiles=admitted,
        selected=dict(A=f'{A:017X}',B_lower=f'{BLOW:017X}',B_upper=f'{BHIGH:017X}',denominator_width=67,denominator_rounding='up',final_rounding='nearest-even64'),
        fresh_cases=fresh['cases'],fresh_mismatches=fresh['admitted_mismatches'],alias_cases=aliases['cases'],
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={f:sha(ROOT/f) for f in inputs},observations_sha256=sha(a.observations),aliases_sha256=sha(a.aliases),alias_inputs_sha256=sha(a.alias_inputs),
        native_capture=False,original_controls_qualified=False,
        limitation='Exact outer inverse cells reject the listed scaled-Pade families for all real ln2 coefficients in[1/2,1]. Other algorithms/partial transfers are not excluded. Reciprocal profile is frozen software evidence, not identified native constants or hardware width.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,checks=checks,rejected_families=len(proofs),admitted_reciprocal_profiles=len(admitted))))


if __name__=='__main__':main()
