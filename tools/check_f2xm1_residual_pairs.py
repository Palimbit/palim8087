# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify paired captures and bound all seed tails under a fixed reconstruction."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m
from f2xm1_residual_pair_reference import prepare,decode_normal,seed_prediction
from f2xm1_short_product_reference import denominator
from f2xm1_tiny_precision_reference import evaluate as tiny_profile

def cell(raw):
    e=raw>>64;s=raw&((1<<64)-1);assert 0<e<32767 and s>=1<<63
    prev=raw-1 if s>1<<63 else ((e-1)<<64)|((1<<64)-1)
    nxt=raw+1 if s<(1<<64)-1 else ((e+1)<<64)|(1<<63)
    value=decode_normal(raw)
    return (decode_normal(prev)+value)/2,(value+decode_normal(nxt))/2

def reconstruct(n,d,decisions):
    for i in reversed(decisions):n=m.quantize(n+(n+d)/(1<<i),68,'floor')
    return n/d

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['observations','output']:p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--manifest',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);c=json.loads(a.observations.read_text());assert c['capture_checks_passed'] and c['frozen_before_capture']
    requests=[{k:r[k] for k in ['angle','pc','rc','cw','role','prediction']} for r in c['results']]
    encoded=json.dumps(dict(pairs=c['pairs'],requests=requests),separators=(',',':')).encode()
    assert hashlib.sha256(encoded).hexdigest()==c['plan_sha256']
    for s,h in c['source_git_lf_sha256'].items():assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    for s,h in c['input_receipts_sha256'].items():assert hashlib.sha256(Path(s).read_bytes()).hexdigest()==h
    lookup={(r['angle'],r['rc']):r for r in c['results']};assert len(lookup)==len(c['results'])
    tiny_checks=0;ordinary_checks=0
    for r in c['results']:
        assert r['pc']==3 and r['cw']==f'{0x3ff|(r["rc"]<<10):04X}' and int(r['sw'],16)&0x383f==0x3820
        assert r['matches_prediction']==(r['result']==r['prediction'])
        if r['role']=='residual':
            raw=int(r['angle'],16);assert r['prediction']==seed_prediction(raw)
            if raw>>64<=16319:
                expected=tiny_profile(raw,r['rc'],3)
                assert not expected['unsupported'] and f'{expected["data"]:020X}'==r['result']
                tiny_checks+=1
            else:
                assert r['result']==r['prediction'];ordinary_checks+=1
    cases=[];witnesses=0
    for pair in c['pairs']:
        assert prepare(int(pair['angle'],16),pair['previous_result'])==pair
        original=lookup[pair['angle'],0]['result'];assert original==pair['previous_result']
        responses=[lookup[pair['residual_input'],rc]['result'] for rc in range(4)]
        seed=int(responses[0],16);low,high=cell(seed);r=decode_normal(int(pair['residual_input'],16));d=denominator(r)
        # Closed outer endpoints intentionally retain all even/odd midpoint ties.
        a0,a1=reconstruct(low*d,d,pair['decisions']),reconstruct(high*d,d,pair['decisions'])
        target0,target1=cell(int(original,16));assert a0<=a1
        for fraction in [m.F(1,4),m.F(1,2),m.F(3,4)]:
            assert m.packet(low+(high-low)*fraction)==seed
            y=reconstruct((low+(high-low)*fraction)*d,d,pair['decisions'])
            assert a0<=y<=a1;witnesses+=1
        disjoint=a1<target0 or target1<a0
        cases.append(dict(angle=pair['angle'],residual_input=pair['residual_input'],software_original=original,
            software_residual=responses[0],seed_matches_profile=responses[0]==pair['predicted_residual'],
            residual_RC_results=responses,external_tiny_domain=(int(pair['residual_input'],16)>>64)<=16319,
            RC_dependent=len(set(responses))>1,
            original_matches_profile=original==pair['predicted_original'],
            seed_cell=[str(low),str(high)],reconstruction_outer=[str(a0),str(a1)],
            target_cell=[str(target0),str(target1)],disjoint_closed_outer=disjoint))
    coverage=None
    if a.manifest:
        manifest=json.loads(a.manifest.read_text())
        previous=json.loads((ROOT/'evidence/dos-campaign-f2xm1-grs.json').read_text())
        prior=json.loads((Path(previous['delivery_directory'])/'manifest.json').read_text())
        fields='group name code stack80 memory_le capture cw timing note'.split()
        def manifest_cases(data):return {(v['group'],v['name']):{k:v[k] for k in fields} for mod in data['modules'] if mod['kind']=='suite' for v in mod['cases']}
        before,after=manifest_cases(prior),manifest_cases(manifest);assert all(after[k]==v for k,v in before.items())
        assert manifest['files']['P87BCD.COM']==prior['files']['P87BCD.COM']
        present={(v['stack80'][0],v['cw']) for v in after.values() if v['code']==['d9 f0'] and len(v['stack80'])==1}
        for pair in c['pairs']:
            assert (pair['angle'],'03FF') in present
            for pc in [0,2,3]:
                for rc in range(4):assert (pair['residual_input'],f'{0xff|(pc<<8)|(rc<<10):04X}') in present
        coverage=dict(suite_id=manifest['suite_id'],new_cases=len(after)-len(before),original_inputs=440,
                      residual_inputs=c['unique_residuals'],residual_PC_RC_combinations=c['unique_residuals']*12,
                      prior_cases_preserved=True,bcd_unchanged=True,manifest_sha256=hashlib.sha256(a.manifest.read_bytes()).hexdigest())
    sources=['tools/check_f2xm1_residual_pairs.py','verification/f2xm1_residual_pair_reference.py',
        'verification/f2xm1_tiny_precision_reference.py',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
        'verification/load_reference.py','verification/rounding_reference.py']
    result=dict(schema='palim8087-f2xm1-residual-pair-check-v1',passed=True,pairs=len(cases),
        original_discrepancies=sum(not v['original_matches_profile'] for v in cases),
        residual_discrepancies=sum(not v['seed_matches_profile'] for v in cases),
        RC_dependent_pairs=sum(v['RC_dependent'] for v in cases),
        unchanged_tiny_profile_checks=tiny_checks,ordinary_short_seed_checks=ordinary_checks,
        disjoint_outer_cases=[v for v in cases if v['disjoint_closed_outer']],cases=cases,monotonicity_witnesses=witnesses,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        input_receipts_sha256={str(a.observations):hashlib.sha256(a.observations.read_bytes()).hexdigest()},
        DOS_coverage=coverage,native_capture=False,original_controls_qualified=False,RTL_changed=False,qualified_fix_selected=False,
        qualification='Closed outer RNE64 seed cells propagated through fixed short-profile D and floor68 N reconstruction. Exclusions are conditional on the standalone residual sharing the internal seed. Tiny external inputs can follow a different RC-dependent path; that equivalence is NOT established. Prediction is a common RNE comparator, not a directed-RC tiny oracle. No internal-state observation or native proof.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(pairs=len(cases),original_failures=result['original_discrepancies'],residual_failures=result['residual_discrepancies'],disjoint=len(result['disjoint_outer_cases']))))

if __name__=='__main__':main()
