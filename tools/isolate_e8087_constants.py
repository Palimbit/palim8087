# SPDX-License-Identifier: GPL-3.0-or-later
"""Single-rotation numerical probes: constrain constants separately from controls.

Calibration is saved before validation executes. Empty candidate sets are
reported; there is no closest-answer fallback or ROM-authenticity claim.
"""
import argparse,os
from collections import Counter
from dataclasses import asdict
import hashlib,json,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_constant_isolation_reference import CONTROL,OFFSETS,SEED,jobs,fit,evaluate,single
from fptan_reconstruction_reference import reconstruct


def read(path):return json.loads(path.read_text(encoding='utf-8'))
def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True);group.add_argument('--capture',action='store_true');group.add_argument('--observations',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('output must be a new directory under build')
    out.mkdir(parents=True)
    paths=['verification/fptan_constant_isolation_reference.py','verification/fptan_reconstruction_reference.py',
        'tools/isolate_e8087_constants.py','tools/run_e8087_reference.py','tools/link_omf16.py','tools/inspect_omf16.py',
        'tools/audit_e8087_objects.py','verification/cordic_reduce_reference.py','verification/constant_reference.py',
        'verification/tangent_seed_reference.py','verification/rounding_reference.py','verification/load_reference.py','verification/tangent_reference.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in paths}
    old=read(ROOT/'evidence/e8087-numerics.json');last=read(ROOT/'evidence/e8087-reconstruction-comparison.json')
    checks=0
    def require(value,label):
        nonlocal checks
        if not value:raise AssertionError(label)
        checks+=1
    # Regression of the shared-field extraction against actual saved predictions.
    stream=hashlib.sha256();cached=[]
    for row in old['results']:
        raw=int(row['angle'],16)
        if row['cw_requested']=='03FF' and 16367<=raw>>64<=16382:
            pred=reconstruct(raw);stream.update((pred['x']+pred['y']+'\n').encode());cached.append(row)
    require(len(cached)==1952 and stream.hexdigest()==last['followup_retained']['prediction_sha256'],'legacy retained predictions unchanged')
    for row in last['fresh_results']:
        if row['cohort']=='small-seed-random':continue
        pred=reconstruct(int(row['angle'],16));expected=row if row['bit_match'] else row['disagreement']['hypothesis']
        require((pred['x'],pred['y'])==(expected['x'],expected['y']),'legacy follow-up prediction unchanged');cached.append(row)
    excluded={int(row['angle'],16) for row in old['results']+last['fresh_results']}
    if a.capture:plan=jobs(excluded)
    else:plan=read(a.observations)['plan']
    require(len(plan)==736 and len({row['angle'] for row in plan})==736,'complete unique plan')
    require(not ({int(row['angle'],16) for row in plan}&excluded),'new plan disjoint from retained answers')
    write(out/'plan.json',plan);plan_sha=sha(out/'plan.json')
    observations=[];runtime=dict(python=sys.version,captured_now=a.capture);linker=None
    if a.capture:
        dll=ROOT/'build/suite-test-deps/unicorn/lib/unicorn.dll'
        require(sha(dll)==old['runtime']['unicorn_dll_sha256'],'pinned engine before import')
        from run_e8087_reference import load_reference,evaluate as oracle
        import unicorn
        require(unicorn.__version__==old['runtime']['unicorn'],'pinned Unicorn version')
        runtime.update(unicorn=unicorn.__version__,unicorn_dll_sha256=sha(dll))
        reference=load_reference();linker=reference[1]
        require(linker['derived_image_sha256']==old['linker']['derived_image_sha256'],'same Intel image')
        def observe(job):
            row=oracle(reference,job['angle']);row.update(job)
            require(row['cw_requested']==row['cw_observed']==row['cw_after_init']=='03FF','CW applied')
            require(int(row['sw'],16)&0x381F==0x3000 and row['tag']=='0FFF','normal output state')
            return row
    else:
        prior=read(a.observations);lookup={row['angle']:row for row in prior['observations']}
        def observe(job):return dict(lookup[job['angle']])
    for job in plan:
        if job['cohort']!='calibration':continue
        observations.append(observe(job))
    calibration=fit(observations);write(out/'calibration-before-validation.json',calibration)
    calibration_sha=sha(out/'calibration-before-validation.json');vector=calibration['representative_offsets']
    print(json.dumps(dict(calibration_cases=len(observations),indices_with_candidates=sum(bool(v['admitted_offsets']) for v in calibration['indices']),full_vector_available=vector is not None)),flush=True)
    skipped=[]
    for job in plan:
        if job['cohort']=='calibration':continue
        if job['cohort']=='mixed-validation' and vector is None:skipped.append(job);continue
        observations.append(observe(job))
    validation=[];stages=Counter()
    for row in observations:stages[row['cohort']]+=1
    for c in calibration['indices']:
        probes=[row for row in observations if row['cohort']=='single-validation' and row['index']==c['index']]
        require(len(probes)==16,'complete single validation')
        surviving=[]
        for offset in c['admitted_offsets']:
            if all((lambda predicted:(predicted['x'],predicted['y'])==(row['x'],row['y']))(single(int(row['angle'],16),c['index'],offset)) for row in probes):surviving.append(offset)
        selected=c['representative'];matched=None
        if selected is not None:
            matched=sum((lambda predicted:(predicted['x'],predicted['y'])==(row['x'],row['y']))(single(int(row['angle'],16),c['index'],selected)) for row in probes)
        validation.append(dict(index=c['index'],cases=16,representative_matches=matched,offsets_still_consistent=surviving))
    cached_result=mixed_result=None
    if vector is not None:
        def compare(rows):
            matches=0;gaps=[]
            for row in rows:
                pred=evaluate(int(row['angle'],16),tuple(vector),True)
                if (pred['x'],pred['y'])==(row['x'],row['y']):matches+=1
                else:gaps.append(dict(angle=row['angle'],software_x=row['x'],software_y=row['y'],hypothesis=pred))
            return dict(cases=len(rows),both=matches,mismatches=len(gaps),disagreements=gaps)
        cached_result=compare(cached)
        mixed_result=compare([v for v in observations if v['cohort']=='mixed-validation'])
    require(sha(out/'plan.json')==plan_sha and sha(out/'calibration-before-validation.json')==calibration_sha,'plan and calibration frozen')
    for f,digest in frozen.items():require(hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest,'source frozen '+f)
    if a.capture:require(sha(dll)==runtime['unicorn_dll_sha256'],'engine unchanged')
    for filename,digest in old['delivery_sha256'].items():require(sha(Path(os.environ.get('PALIM8087_PCS86_DELIVERY','palim8087-pruebas-PCS86-20261029'))/filename)==digest,'PCS86 delivery unchanged')
    result=dict(schema='palim8087-e8087-constant-isolation-v1',tool_checks_passed=True,tool_checks=checks,
        control_profile=asdict(CONTROL),candidate_offsets=list(OFFSETS),generator_seed=f'0x{SEED:X}',plan=plan,plan_sha256=plan_sha,
        observations=observations,observed_cohorts=dict(stages),skipped_plan=skipped,calibration=calibration,
        calibration_sha256=calibration_sha,validation=validation,cached_crosscheck=cached_result,mixed_validation=mixed_result,
        runtime=runtime,linker=linker,source_git_lf_sha256=frozen,
        input_receipts_sha256={f:sha(ROOT/f) for f in ['evidence/e8087-numerics.json','evidence/e8087-reconstruction-comparison.json']},
        capture_calibration_saved_before_validation=a.capture,original_ROM_identified=False,native_capture=False,
        architectural_numeric_FPTAN_enabled=False,original_instruction_timing=False,
        limitations=['Offset candidates perturb mathematically generated floor67 constants by -8..8 units. No ROM bytes read or recovered.',
            'Empty sets reject this constants-only explanation under the fixed reconstruction controls; they do not identify which control is wrong.',
            'Aliases remain aliases: a representative fitting outputs is not an authentic Intel constant.',
            'Cached multi-rotation answers were previously explored; fresh mixed-validation is separate.',
            'Software emulator observations only, not a native 8087 or exception/timing qualification.'])
    write(out/'result.json',result)
    print(json.dumps(dict(tool_checks_passed=True,observed_cohorts=dict(stages),
        calibration_indices=sum(bool(v['admitted_offsets']) for v in calibration['indices']),
        validation_indices=sum(bool(v['offsets_still_consistent']) for v in validation),
        cached=None if cached_result is None else {k:v for k,v in cached_result.items() if k!='disagreements'},
        mixed=None if mixed_result is None else {k:v for k,v in mixed_result.items() if k!='disagreements'})))


if __name__=='__main__':main()
