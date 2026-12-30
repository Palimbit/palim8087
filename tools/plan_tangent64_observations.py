# SPDX-License-Identifier: GPL-3.0-or-later
"""Find already-prepared DOS cases which distinguish explicit rounding hypotheses."""
import argparse,hashlib,json,sys
from itertools import combinations
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from tangent64_reference import evaluate
from tangent_frontend_reference import evaluate as frontend

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();output=a.output.resolve()
    if not output.is_relative_to(ROOT/'build'):p.error('output must be below build')
    manifest=json.loads(a.manifest.read_text(encoding='utf-8'));cases={}
    for module in manifest['modules']:
        for case in module.get('cases',[]):
            cw=int(case['cw'],16)
            if case['code']!=['d9 f2'] or len(case['stack80'])!=1 or cw&63!=63 or (cw>>8)&3==1:continue
            raw=int(case['stack80'][0],16)
            if frontend(raw)[-1]:continue
            cases.setdefault(raw,[]).append(dict(module=module['tag'],id=case['id'],crc16=case['crc16'],name=case['name'],cw=case['cw']))
    predictions={}
    for raw in cases:
        profiles=[evaluate(raw,rc) for rc in range(4)];assert not any(v[2] for v in profiles)
        predictions[raw]=[(v[0],v[1]) for v in profiles]
    distinguish={raw:{pair for pair in combinations(range(4),2) if values[pair[0]]!=values[pair[1]]} for raw,values in predictions.items()}
    uncovered=set().union(*distinguish.values());all_pairs=uncovered.copy();selected=[]
    while uncovered:
        raw=max(sorted(cases),key=lambda r:len(distinguish[r]&uncovered));new=distinguish[raw]&uncovered;assert new
        selected.append(dict(angle80=f'{raw:020x}',prepared_cases=cases[raw],newly_distinguished_pairs=sorted(new),
            hypotheses=[dict(uniform_rc=rc,x80=f'{values[0]:020x}',y80=f'{values[1]:020x}') for rc,values in enumerate(predictions[raw])]))
        uncovered-=new
    result=dict(schema='palim8087-tangent64-observation-plan-v1',suite_id=manifest['suite_id'],manifest_sha256=sha(a.manifest),
        eligible_cases=sum(map(len,cases.values())),eligible_angles=len(cases),selected_angles=len(selected),questions=selected,
        distinguishable_hypothesis_pairs=sorted(all_pairs),indistinguishable_hypothesis_pairs=sorted(set(combinations(range(4),2))-all_pairs),
        original_chip_expected_values=False,hardware_observations=False,DOS_campaign_modified=False,
        limitation='Hypotheses only. Uniform RC is not assumed to follow CW RC or PC. Original constants/transfers/flags remain unqualified.',
        sources_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in [
            'tools/plan_tangent64_observations.py','verification/tangent64_reference.py','verification/temporary64_reference.py',
            'verification/grs_shift_reference.py','verification/grs_add_reference.py','verification/tangent_frontend_reference.py',
            'verification/cordic_reduce_reference.py','verification/tangent_seed_reference.py','verification/tangent_reference.py',
            'verification/constant_reference.py','verification/load_reference.py','verification/rounding_reference.py','verification/transcendental_pack_reference.py']})
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8',newline='\n') as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['eligible_cases','eligible_angles','selected_angles','indistinguishable_hypothesis_pairs']}))
if __name__=='__main__':main()
