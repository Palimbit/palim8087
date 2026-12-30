# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare prepared cases against store hypotheses and factor-two negative controls."""
import argparse,hashlib,json,sys
from itertools import combinations
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from tangent64_reference import evaluate as uniform
from fptan_scale_reference import copy_exit
from tangent_frontend_reference import evaluate as frontend

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    manifest=json.loads(a.manifest.read_text(encoding='utf-8'));cases={}
    for module in manifest['modules']:
        for case in module.get('cases',[]):
            cw=int(case['cw'],16)
            if case['code']!=['d9 f2'] or len(case['stack80'])!=1 or cw&63!=63 or (cw>>8)&3==1:continue
            raw=int(case['stack80'][0],16)
            if frontend(raw)[-1]:continue
            cases.setdefault(raw,[]).append(dict(module=module['tag'],id=case['id'],crc16=case['crc16'],name=case['name'],cw=case['cw']))
    labels=[f'{family}-xrc{rc}' for family in ['uniform-store','literal-exit','double-scale-negative-control'] for rc in range(4)]
    predictions={}
    for raw in cases:
        u=[uniform(raw,rc) for rc in range(4)];c=[copy_exit(raw,rc) for rc in range(4)]
        assert not any(v[2] for v in u+c)
        predictions[raw]=[(v[0],v[1]) for v in u+c]+[(v[0]+(1<<64),v[1]+(1<<64)) for v in c]
    all_pairs=set(combinations(range(12),2))
    distinctions={r:{pair for pair in all_pairs if v[pair[0]]!=v[pair[1]]} for r,v in predictions.items()}
    uncovered=set().union(*distinctions.values());possible=uncovered.copy();selected=[]
    while uncovered:
        raw=max(sorted(cases),key=lambda r:len(distinctions[r]&uncovered));new=distinctions[raw]&uncovered;assert new
        selected.append(dict(angle80=f'{raw:020x}',prepared_cases=cases[raw],newly_distinguished_pairs=sorted(new),
            predictions=[dict(label=label,x80=f'{v[0]:020x}',y80=f'{v[1]:020x}',
                negative_control=index>=8) for index,(label,v) in enumerate(zip(labels,predictions[raw]))]))
        uncovered-=new
    sources=['tools/plan_fptan_exit_observations.py','verification/fptan_scale_reference.py','verification/tangent64_reference.py',
        'verification/temporary64_reference.py','verification/grs_shift_reference.py','verification/grs_add_reference.py',
        'verification/tangent_frontend_reference.py','verification/cordic_reduce_reference.py','verification/tangent_seed_reference.py',
        'verification/tangent_reference.py','verification/constant_reference.py','verification/load_reference.py',
        'verification/rounding_reference.py','verification/transcendental_pack_reference.py']
    result=dict(schema='palim8087-fptan-exit-observation-plan-v1',suite_id=manifest['suite_id'],manifest_sha256=sha(a.manifest),
        labels=labels,eligible_cases=sum(map(len,cases.values())),eligible_angles=len(cases),selected_angles=len(selected),
        distinguishable_pairs=len(possible),indistinguishable_pairs=[[labels[i],labels[j]] for i,j in sorted(all_pairs-possible)],questions=selected,
        hardware_observations=False,original_chip_expected_values=False,DOS_campaign_modified=False,
        limitation='Explicit producer hypotheses; literal copies do not establish earlier round controls. Factor-two predictions are negative controls; matching a case is not qualification.',
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources})
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open('x',encoding='utf-8',newline='\n') as f:f.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:result[k] for k in ['eligible_cases','eligible_angles','selected_angles','distinguishable_pairs']}))
if __name__=='__main__':main()
