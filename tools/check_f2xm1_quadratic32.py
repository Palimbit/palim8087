# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate negative challenge and exact inverse constraints on a global A."""
import argparse,hashlib,json,sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as old
from f2xm1_quadratic32_reference import evaluate
from f2xm1_seed_constraints import encode_ratio
from f2xm1_reciprocal_seed_reference import constants


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['observations','survey','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);fresh=json.loads(a.observations.read_text());survey=json.loads(a.survey.read_text())
    assert fresh['capture_checks_passed'] and fresh['candidate_mismatches']==328 and fresh['previous_mismatches']==200
    assert survey['unique_seed_inputs']==1114 and survey['fitting_profiles']==1
    assert survey['scores'][0]['quadratic']==[32,'floor'] and survey['scores'][0]['matches']==1114
    for f,h in fresh['source_git_lf_sha256'].items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    plan=[{k:r[k] for k in ['angle','cw','pc','rc','cohort','prediction','previous_prediction']} for r in fresh['results']]
    assert hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest()==fresh['plan_sha256']
    names=['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
           'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup']
    inputs=[ROOT/'evidence'/f'{n}.json' for n in names]
    all_old=[r for f in inputs for r in json.loads(f.read_text())['results']]
    assert not {r['angle'] for r in all_old}&{r['angle'] for r in fresh['results']}
    checks=0
    for r in fresh['results']:
        raw=int(r['angle'],16);assert evaluate(raw)==r['prediction'];assert not old.reduction(raw)[1]
        assert old.evaluate(raw)['result']==r['previous_prediction']
        assert r['matches_candidate']==(r['result']==r['prediction']['result'])
        assert r['matches_previous']==(r['result']==r['previous_prediction']);checks+=5
    rows={r['angle']:r for r in all_old+fresh['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16367 and not old.reduction(int(r['angle'],16))[1]}
    assert len(rows)==1370
    lower=upper=None;lw=uw=None
    b_upper=constants('nearest','ceil')[1];assert b_upper==old.B+1
    for s,r in rows.items():
        x=old.decode(int(s,16));target=int(r['result'],16)
        def code(k):return encode_ratio(x.numerator<<66,x.denominator*k)
        lo,hi=1,1<<67
        while lo<hi:
            mid=(lo+hi)//2
            if code(mid)<=target:hi=mid
            else:lo=mid+1
        first=lo;lo,hi=1,1<<67
        while lo<hi:
            mid=(lo+hi+1)//2
            if code(mid)>=target:lo=mid
            else:hi=mid-1
        last=lo
        assert first<=last and code(first)==target and code(last)==target
        assert code(first-1)>target and code(last+1)<target;checks+=4
        # Widen each cell over the complete coefficient interval. Empty
        # intersection excludes A even if B could vary inside it per input.
        l=first-1+x*(1<<65)-F(b_upper,1<<5)*x*x
        u=last+x*(1<<65)-F(old.B,1<<5)*x*x
        witness=dict(angle=s,result=r['result'],denominator_first=first,denominator_last=last,
                     A_lower_open=str(l),A_upper_closed=str(u))
        if lower is None or l>lower:lower=l;lw=witness
        if upper is None or u<upper:upper=u;uw=witness
    assert lower>upper;checks+=1
    sources=['tools/check_f2xm1_quadratic32.py','verification/f2xm1_quadratic32_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-quadratic32-negative-analysis-v1',passed=True,checks=checks,
        fresh_cases=1024,candidate_mismatches=328,previous_mismatches=200,candidate_rejected=True,
        seed_inputs=len(rows),global_A_interval_empty=True,lower_witness=lw,upper_witness=uw,
        B_lower=old.B,B_upper=b_upper,
        gap=str(lower-upper),lower_minus_nearest67_A=str(lower-old.A),upper_minus_nearest67_A=str(upper-old.A),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in inputs+[a.observations,a.survey]},
        native_capture=False,original_controls_qualified=False,
        qualification='All-real A excluded only for exact reciprocal quadratic with B anywhere between the two generated neighbors and ceil67 denominator, no reduction. Inverse allowed integer-D cells are exact RNE64; not a proof about other transfer algorithms, constants, E8087 internals or physical8087.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,checks=checks,seed_inputs=len(rows),global_A_interval_empty=True)))


if __name__=='__main__':main()
