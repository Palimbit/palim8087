# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare explicit reconstruction hypotheses; retain every disagreement.

Fresh reference answers are requested only after FOLLOWUP and its source hash
are frozen. This reports software agreement, never physical 8087 qualification.
"""
import argparse,os
from collections import Counter
from dataclasses import asdict
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_reconstruction_reference import FOLLOWUP,Profile,prepare,profiles,reconstruct,small_seed
from cordic_reduce_reference import evaluate as old_reduce
from tangent_field_frontend_reference import evaluate as frontend
from tangent_seed_reference import encode
from load_reference import decode_extended
from tangent_reference import LIMIT


def digest(path):return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def compare(row,trace=False):
    predicted=reconstruct(int(row['angle'],16),FOLLOWUP,trace)
    same=all(predicted[k]==row[k] for k in ['x','y'])
    if same:return True,None
    details=dict(angle=row['angle'],software_x=row['x'],software_y=row['y'],hypothesis=predicted)
    for k in ['x','y']:
        data=int(row[k],16);exponent=((data>>64)&32767)-16383
        delta=(decode_extended(int(predicted[k],16))-decode_extended(data))/Fraction(2)**(exponent-63)
        details[k+'_delta_in_software_ulp']=str(delta)
    return False,details


def holdout_jobs(old_angles,mismatches):
    # Random samples and targeted neighbours are kept as DISTINCT cohorts.
    used=set(old_angles);jobs=[];rng=random.Random(0x8087E130A)
    for exponent in range(16367,16383):
        n=0
        while n<16:
            raw=(exponent<<64)|(1<<63)|rng.getrandbits(63)
            if raw>LIMIT or raw in used:continue
            jobs.append((raw,'stratified-random'));used.add(raw);n+=1
    for row in mismatches:
        for delta in [-4,-3,-2,-1,1,2,3,4]:
            raw=int(row['angle'],16)+delta
            if raw in used or raw>LIMIT or not 16367<=raw>>64<=16382:continue
            jobs.append((raw,'counterexample-neighbours'));used.add(raw)
    for k in range(17,83):
        n=0
        while n<4:
            raw=((16383-k)<<64)|(1<<63)|rng.getrandbits(63)
            if raw in used:continue
            jobs.append((raw,'small-seed-random'));used.add(raw);n+=1
    assert len({raw for raw,_ in jobs})==len(jobs) and not ({raw for raw,_ in jobs}&old_angles)
    return jobs


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fresh',action='store_true',help='Run scanned, pinned E8087 1.3 on fresh follow-up cases')
    a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('output must be a new build file')
    sources=['verification/fptan_reconstruction_reference.py','tools/compare_e8087_reconstruction.py',
        'verification/cordic_reduce_reference.py','verification/constant_reference.py','verification/tangent_seed_reference.py',
        'verification/tangent_field_frontend_reference.py','verification/tangent_frontend_reference.py',
        'verification/tangent_reference.py','verification/rounding_reference.py','verification/load_reference.py',
        'verification/square_x_fields_reference.py','tools/run_e8087_reference.py','tools/link_omf16.py',
        'tools/inspect_omf16.py','tools/audit_e8087_objects.py']
    frozen={f:digest(ROOT/f) for f in sources};retained_path=ROOT/'evidence/e8087-numerics.json'
    retained=json.loads(retained_path.read_text(encoding='utf-8'));training=[];small=[];checks=0
    def require(value,label):
        nonlocal checks
        if not value:raise AssertionError(label)
        checks+=1
    require(retained['software_reference_only'] and not retained['native_8087_capture'],'reference provenance')
    for row in retained['results']:
        if row['cw_requested']!='03FF':continue
        raw=int(row['angle'],16)
        if not frontend(raw,0,0,0,0)[6]:training.append(row)
        elif raw and 17<=16383-(raw>>64)<=82:small.append(row)
    require(len(training)==1952 and len(small)==264,'retained cohort sizes')
    for row in training:
        raw=int(row['angle'],16);r,s,q=prepare(raw,'floor67',False)
        previous=old_reduce((raw&((1<<64)-1))<<3,16382-(raw>>64))
        require((r,q)==previous[:2] and s==r//8,'independent legacy reduction baseline')
    ranking=[]
    for profile in profiles():
        count_x=count_y=count_both=0;stream=hashlib.sha256()
        for row in training:
            prediction=reconstruct(int(row['angle'],16),profile)
            x,y=prediction['x'],prediction['y'];same_x=x==row['x'];same_y=y==row['y']
            count_x+=same_x;count_y+=same_y;count_both+=same_x and same_y
            stream.update((x+y+'\n').encode('ascii'))
        ranking.append(dict(profile=asdict(profile),identity=profile.identity(),both=count_both,
            x=count_x,y=count_y,mismatches=len(training)-count_both,prediction_sha256=stream.hexdigest()))
    ranking.sort(key=lambda row:(-row['both'],-row['x']-row['y'],row['identity']))
    followup=next(row for row in ranking if row['identity']==FOLLOWUP.identity())
    mismatches=[detail for row in training for same,detail in [compare(row,True)] if not same]
    require(len(mismatches)==followup['mismatches'],'all counterexamples retained')
    floor_matches=nearest_matches=discriminating=0
    for row in small:
        raw=int(row['angle'],16);prediction=small_seed(raw)
        require(prediction==(row['x'],row['y']),'retained small software seed')
        if 17<=16383-(raw>>64)<=63:
            value=Fraction(3,2)*decode_extended(raw);floor=encode(value,3,3);nearest=encode(value,3,0)
            floor_matches+=int(row['y'],16)==floor;nearest_matches+=int(row['y'],16)==nearest
            discriminating+=floor!=nearest
    fresh=[];cohorts={};reference_report=None
    jobs=holdout_jobs({int(row['angle'],16) for row in retained['results']},mismatches) if a.fresh else []
    plan=[dict(angle=f'{raw:020X}',cohort=cohort) for raw,cohort in jobs]
    plan_sha=hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest()
    runtime=dict(python=sys.version,guest_executed=bool(jobs))
    if jobs:
        from run_e8087_reference import load_reference,evaluate
        import unicorn
        dll=ROOT/'build/suite-test-deps/unicorn/lib/unicorn.dll'
        dll_sha=hashlib.sha256(dll.read_bytes()).hexdigest()
        require(unicorn.__version__==retained['runtime']['unicorn'],'pinned Unicorn version')
        require(dll_sha==retained['runtime']['unicorn_dll_sha256'],'pinned integer execution engine')
        runtime.update(unicorn=unicorn.__version__,unicorn_dll_sha256=dll_sha)
        reference=load_reference();reference_report=reference[1]
        for index,(raw,cohort) in enumerate(jobs,1):
            row=evaluate(reference,f'{raw:020X}')
            require(row['cw_observed']==row['cw_requested']=='03FF' and row['cw_after_init']=='03FF','fresh CW applied')
            require((int(row['sw'],16)&0x381F)==0x3000,'fresh normal domain and stack')
            if cohort=='small-seed-random':
                prediction=small_seed(raw);same=prediction==(row['x'],row['y'])
                detail=None if same else dict(angle=row['angle'],hypothesis_x=prediction[0],hypothesis_y=prediction[1])
            else:same,detail=compare(row,True)
            row.update(cohort=cohort,bit_match=same)
            if detail is not None:row['disagreement']=detail
            fresh.append(row);stats=cohorts.setdefault(cohort,dict(cases=0,both=0,mismatches=0))
            stats['cases']+=1;stats['both']+=same;stats['mismatches']+=not same
            if index%128==0:print(json.dumps(dict(fresh_completed=index,fresh_planned=len(jobs))),flush=True)
        require(hashlib.sha256(dll.read_bytes()).hexdigest()==dll_sha,'execution engine unchanged')
    for f,d in frozen.items():require(digest(ROOT/f)==d,'source frozen across follow-up '+f)
    # The fixture plan and FOLLOWUP were frozen before requesting any fresh answers.
    delivery=retained['delivery_sha256']
    for filename,d in delivery.items():
        file=Path(os.environ.get('PALIM8087_PCS86_DELIVERY','palim8087-pruebas-PCS86-20261029'))/filename
        require(hashlib.sha256(file.read_bytes()).hexdigest()==d,'PCS86 delivery unchanged '+filename)
    result=dict(schema='palim8087-e8087-reconstruction-comparison-v1',tool_checks_passed=True,tool_checks=checks,
        retained_reference_sha256=hashlib.sha256(retained_path.read_bytes()).hexdigest(),
        retained_reconstruction_cases=len(training),profiles=ranking,followup_profile=asdict(FOLLOWUP),
        followup_retained=followup,retained_disagreements=mismatches,
        small_seed_comparison=dict(cases=len(small),all_bit_match=True,nonunit_Y_floor_matches=floor_matches,
            nonunit_Y_nearest_matches=nearest_matches,nonunit_Y_discriminating_cases=discriminating),
        fresh_plan_seed='0x8087E130A',fresh_plan_sha256=plan_sha,fresh_plan=plan,fresh_cohorts=cohorts,runtime=runtime,
        fresh_results=fresh,fresh_reference_linker=reference_report,source_git_lf_sha256=frozen,
        frozen_before_fresh_answers=True,full_reconstruction_match=not mismatches and all(row['bit_match'] for row in fresh),
        native_capture=False,original_hardware_controls_qualified=False,architectural_numeric_FPTAN_enabled=False,
        qualification='Completed comparison of explicit mathematical hypotheses to manufacturer SOFTWARE only; disagreements are failures of those hypotheses, not suppressed by a tolerance.',
        limitations=['Profile chosen using retained data. Fresh stratified random cases are separate from targeted neighbours.',
            'No internal E8087/8087 register traces, timing or microcode/ROM imported.',
            'Constants generated from rational intervals; best agreement does not establish original ROM width or entries.',
            'Neither agreement nor a mismatch localizes the error uniquely to constants, reduction, square, fields or reconstruction.'])
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8',newline='\n') as output:output.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(tool_checks_passed=True,retained_matches=followup['both'],retained_cases=len(training),
        profiles=len(ranking),retained_mismatches=len(mismatches),fresh_cohorts=cohorts,
        full_reconstruction_match=result['full_reconstruction_match'])))


if __name__=='__main__':main()
