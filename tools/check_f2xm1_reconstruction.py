# SPDX-License-Identifier: GPL-3.0-or-later
"""Certify own identities and retain failed numerical hypotheses honestly."""
import argparse,collections,hashlib,importlib.util,itertools,json,sys
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_reference as model
from f2xm1_reconstruction_candidate_reference import evaluate,CONTROLS
from f2xm1_reference import relative_bounds


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def mathematical_check(raw,answer):
    x=model.decode(raw);ratio=Fraction(answer['value'])/x
    lo,hi,bits,_=relative_bounds(raw)
    a,b=Fraction(lo,1<<bits),Fraction(hi,1<<bits)
    return max(abs(ratio-a),abs(ratio-b))/a<Fraction(3,1<<64)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--observations',type=Path);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);checks=0
    inputs=['evidence/f2xm1-reference.json','evidence/f2xm1-precision-domain.json']
    rows=[r for f in inputs for r in json.loads((ROOT/f).read_text())['results']]
    training=list({r['angle']:r for r in rows if r['pc']==3 and r['rc']==0 and 16320<=int(r['angle'],16)>>64<=16382}.values())
    assert len(training)==113
    constants=model.constants()
    for row in constants:
        low,high=Fraction(row['lower']),Fraction(row['upper']);scale=1<<(66+row['index'])
        assert row['word']<=low*scale<high*scale<row['word']+1;checks+=1
    # Positive coefficients of (exp(z)-1)*(12-6z+z*z)-12z.
    # From n=5 onward the ratio of successive coefficients is <= 1/2.
    for n in range(5,65):
        import math
        coefficient=Fraction((n-3)*(n-4),math.factorial(n))
        if n==5:assert coefficient==Fraction(1,60)
        assert Fraction(n-2,(n+1)*(n-4))<=Fraction(1,2);checks+=1
    z=Fraction(1,1<<16);denominator=12-6*z+z*z
    seed_error_bound=z**4/(60*denominator*(1-z/2))
    assert seed_error_bound<Fraction(1,1<<73);checks+=1
    assert Fraction(constants[-1]['word']+1,1<<82)*Fraction(CONTROLS['coefficient'],1<<72)<z;checks+=1
    for row in training:
        raw=int(row['angle'],16);answer=evaluate(raw,True);x=model.decode(raw);r=Fraction(answer['residual']);v=Fraction(answer['product'])
        thresholds=[Fraction(c['word']+1,1<<(66+c['index'])) for c in constants if c['index'] in answer['decisions']]
        assert x==r+sum(thresholds,Fraction()) and r>=0;checks+=1
        factor=Fraction(1)
        for index in answer['decisions']:factor*=1+model.power2(-index)
        assert Fraction(answer['value'])==(1+6*v/(3-3*v+v*v))*factor-1;checks+=1
        assert mathematical_check(raw,answer);checks+=1
    scores=[]
    for offset,bits,delta in itertools.product([0,1],[0,67,68],range(-64,1)):
        bad=[r['angle'] for r in training if model.evaluate(int(r['angle'],16),(offset,)*16,bits,coefficient=model.UPPER+delta)['result']!=r['result']]
        scores.append(dict(controls=[offset,bits,delta],matched=len(training)-len(bad),mismatches=bad))
    scores.sort(key=lambda r:(-r['matched'],int(r['controls'][1]!=0),abs(r['controls'][2]),r['controls'][0],r['controls'][1]))
    assert scores[0]['controls']==[1,0,-18] and scores[0]['matched']==111;checks+=1
    # These are failures, not approximate passes or an authorization to enable RTL.
    failures=scores[0]['mismatches'];assert len(failures)==2;checks+=1
    text=(ROOT/'verification/f2xm1_reconstruction_reference.py').read_text();faults={
        'wrong-exponential-factor':('numerator+=(numerator+denominator)*power2(-index)','numerator-=(numerator+denominator)*power2(-index)'),
        'wrong-seed-sign':('denominator=3-3*v+v*v','denominator=3+3*v+v*v'),
        'half-seed-argument':('v=residual*Fraction(coefficient,1<<73)','v=residual*Fraction(coefficient,1<<74)'),
    };killed=[]
    for name,(old,new) in faults.items():
        assert text.count(old)==1;path=out/(name+'.py');path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        spec=importlib.util.spec_from_file_location(name,path);mutant=importlib.util.module_from_spec(spec);spec.loader.exec_module(mutant)
        try:answer=mutant.evaluate(0x3ffe8000000000000000,trace=True,**CONTROLS);detected=not mathematical_check(0x3ffe8000000000000000,answer)
        except (ValueError,AssertionError):detected=True
        assert detected,name;killed.append(name);checks+=1
    fresh=None
    if a.observations:
        capture=json.loads(a.observations.read_text());assert capture['capture_checks_passed'] and capture['frozen_before_capture']
        pc3=[r for r in capture['results'] if r['pc']==3]
        for row in pc3:assert evaluate(int(row['angle'],16))['result']==row['prediction']['result'];checks+=1
        for row in {r['angle']:r for r in pc3}.values():
            raw=int(row['angle'],16);answer=evaluate(raw,True)
            assert Fraction(answer['residual'])<=Fraction(constants[-1]['word']+1,1<<82);checks+=1
            assert mathematical_check(raw,answer);checks+=1
        fresh=dict(cases=len(pc3),matches=sum(r['result']==r['prediction']['result'] for r in pc3),
            mismatch_rows=[dict(angle=r['angle'],rc=r['rc'],expected=r['prediction']['result'],actual=r['result'],decisions=r['prediction']['decisions']) for r in pc3 if r['result']!=r['prediction']['result']],
            observations_sha256=sha(a.observations),
            mismatching_angles=len({r['angle'] for r in pc3 if r['result']!=r['prediction']['result']}),
            mismatch_rows_without_reduction=sum(r['result']!=r['prediction']['result'] and not r['prediction']['decisions'] for r in pc3),
            mathematical_RNE64_matches=sum(r['result']==r['mathematical_comparison']['ideal_rne64'] for r in pc3))
        groups=collections.defaultdict(list)
        for row in capture['results']:groups[(row['angle'],row['pc'])].append(row)
        assert all(len(rows)==4 for rows in groups.values());checks+=1
        fresh['RC_groups']=len(groups);fresh['RC_variant_groups']=sum(len({r['result'] for r in rows})!=1 for rows in groups.values())
        fresh['encodings_by_PC']={pc:dict(collections.Counter(r['mathematical_comparison']['output_encoding'] for r in capture['results'] if r['pc']==pc)) for pc in [0,2,3]}

    sources=['verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reconstruction_candidate_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/f2xm1_reference.py','verification/tangent_seed_reference.py',
        'verification/rounding_reference.py','verification/load_reference.py','tools/check_f2xm1_reconstruction.py']
    receipt=dict(schema='palim8087-f2xm1-reconstruction-research-v1',instrument_checks_passed=True,checks=checks,
        training_cases=len(training),profile_count=len(scores),scores=scores,selected=scores[0],candidate_rejected=True,
        constant_certificates=constants,seed_relative_error_bound=str(seed_error_bound),detected_instrument_faults=killed,fresh=fresh,
        input_receipts_sha256={f:sha(ROOT/f) for f in inputs},source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        native_capture=False,numeric_RTL_enabled=False,original_controls_qualified=False,
        limitation='Own identities/constant/seed certificate and failed software hypothesis. Three-phase structure from Nave is not a statement of the original F2XM1 equations. No imported ROM, microcode or arithmetic binary implementation. Mathematical checks do not forgive bit mismatches.')
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(instrument_checks_passed=True,checks=checks,training_matches=111,training_cases=113,candidate_rejected=True,fresh_matches=fresh['matches'] if fresh else None)))


if __name__=='__main__':main()
