# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze a software-constrained FPTAN hypothesis, then test NEW answers.

Numeric pairs only. This does not qualify native controls, exceptions, timing
or ISA integration, even if every software observation agrees.
"""
import argparse,hashlib,json,random,sys,os
from collections import Counter
from fractions import Fraction
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_software_candidate_reference import evaluate,OFFSETS
from cordic_reduce_reference import constants
from tangent_seed_reference import encode
from tangent_reference import LIMIT

SEED=0x8087C031B


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--isolation',type=Path,required=True);p.add_argument('--search',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8',newline='\n')
    def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    paths=['verification/fptan_software_candidate_reference.py','verification/fptan_constant_isolation_reference.py',
        'verification/fptan_reconstruction_reference.py','tools/check_e8087_software_candidate.py',
        'tools/run_e8087_reference.py','tools/link_omf16.py','tools/inspect_omf16.py','tools/audit_e8087_objects.py',
        'verification/cordic_reduce_reference.py','verification/constant_reference.py','verification/tangent_seed_reference.py',
        'verification/tangent_reference.py','verification/rounding_reference.py','verification/load_reference.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in paths}
    refs=[ROOT/'evidence/e8087-numerics.json',ROOT/'evidence/e8087-reconstruction-comparison.json',a.isolation,a.search]
    old,last,isolated,search=[json.loads(f.read_text(encoding='utf-8')) for f in refs]
    checks=0
    def require(value,label):
        nonlocal checks
        if not value:raise AssertionError(label)
        checks+=1
    require(tuple(search['offsets'])==OFFSETS and not search['remaining'],'candidate equals declared offline fit')
    retained=old['results']+last['fresh_results']+isolated['observations'];retained_gaps=[]
    for row in retained:
        pred=evaluate(int(row['angle'],16))
        if (pred['x'],pred['y'])!=(row['x'],row['y']):retained_gaps.append(row['angle'])
    require(not retained_gaps,'all reused numeric pairs agree before new answers')
    for raw in [-1,1,1<<79,0x3FAC8000000000000000,LIMIT+1,0x3FFF8000000000000000]:
        try:evaluate(raw)
        except ValueError:checks+=1
        else:raise AssertionError('outside candidate domain accepted')
    excluded={row['angle'] for row in retained};seen=set(excluded);plan=[];rng=random.Random(SEED)
    def add(raw,cohort,cw=0x03FF):
        plan.append(dict(angle=f'{raw:020X}',cw=f'{cw:04X}',cohort=cohort))
    random_angles=[]
    for exponent in range(16367,16383):
        n=0
        while n<64:
            raw=(exponent<<64)|(1<<63)|rng.getrandbits(63);angle=f'{raw:020X}'
            if raw>LIMIT or angle in seen:continue
            seen.add(angle);random_angles.append(raw);add(raw,'stratified-random');n+=1
    for i,row in enumerate(constants()):
        center=encode(Fraction(row['lower']),3,0)
        for delta in range(-16,17):
            raw=center+delta;angle=f'{raw:020X}'
            if raw>LIMIT or angle in seen:continue
            seen.add(angle);add(raw,'table-boundary')
    small_angles=[]
    for k in range(17,83):
        n=0
        while n<8:
            raw=((16383-k)<<64)|(1<<63)|rng.getrandbits(63);angle=f'{raw:020X}'
            if angle in seen:continue
            seen.add(angle);small_angles.append(raw);add(raw,'small-seed-random');n+=1
    grids=[random_angles[i] for i in [0,256,512,768]]+[small_angles[i] for i in [0,120,368,376]]
    for raw in grids:
        for pc in [0,2,3]:
            for rc in range(4):
                cw=0xFF|(pc<<8)|(rc<<10)
                if cw!=0x03FF:add(raw,'cw-grid',cw)
    require(len({(v['angle'],v['cw']) for v in plan})==len(plan),'unique angle/CW plan')
    require(not ({v['angle'] for v in plan}&excluded),'no new angle reused from tuning')
    write(out/'frozen-candidate-and-plan.json',dict(offsets=OFFSETS,source_git_lf_sha256=frozen,plan=plan,seed=f'0x{SEED:X}'))
    plan_sha=sha(out/'frozen-candidate-and-plan.json')
    dll=ROOT/'build/suite-test-deps/unicorn/lib/unicorn.dll'
    require(sha(dll)==old['runtime']['unicorn_dll_sha256'],'pinned engine before import')
    from run_e8087_reference import load_reference,evaluate as oracle
    import unicorn
    require(unicorn.__version__==old['runtime']['unicorn'],'pinned Unicorn')
    reference=load_reference();require(reference[1]['derived_image_sha256']==old['linker']['derived_image_sha256'],'same linked reference image')
    answers=[];summary={};gaps=[]
    for index,job in enumerate(plan,1):
        row=oracle(reference,job['angle'],int(job['cw'],16));pred=evaluate(int(job['angle'],16),True)
        require(row['cw_observed']==row['cw_requested']==job['cw'] and row['cw_after_init']=='03FF','CW applied')
        require((int(row['sw'],16)&0x381F)==0x3000 and row['tag']=='0FFF','positive normal pair and TOP')
        same=(pred['x'],pred['y'])==(row['x'],row['y']);row.update(cohort=job['cohort'],bit_match=same)
        if not same:
            row['hypothesis']=pred;gaps.append(row)
        answers.append(row);stats=summary.setdefault(job['cohort'],dict(cases=0,both=0,mismatches=0))
        stats['cases']+=1;stats['both']+=same;stats['mismatches']+=not same
        if index%256==0:print(json.dumps(dict(completed=index,planned=len(plan),mismatches=len(gaps))),flush=True)
    for f,digest in frozen.items():require(hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest,'frozen source '+f)
    require(sha(out/'frozen-candidate-and-plan.json')==plan_sha,'candidate and plan unchanged')
    require(sha(dll)==old['runtime']['unicorn_dll_sha256'],'engine unchanged')
    for filename,digest in old['delivery_sha256'].items():require(sha(Path(os.environ.get('PALIM8087_PCS86_DELIVERY','palim8087-pruebas-PCS86-20261029'))/filename)==digest,'PCS86 delivery unchanged')
    result=dict(schema='palim8087-e8087-software-candidate-v1',tool_checks_passed=True,tool_checks=checks,
        offsets=OFFSETS,retained_pairs=len(retained),retained_gaps=retained_gaps,fresh_plan=plan,frozen_plan_sha256=plan_sha,
        fresh_cohorts=summary,fresh_results=answers,disagreements=gaps,all_numeric_pairs_match=not gaps,
        source_git_lf_sha256=frozen,input_receipts_sha256={str(f):sha(f) for f in refs},
        runtime=dict(python=sys.version,unicorn=unicorn.__version__,unicorn_dll_sha256=sha(dll)),linker=reference[1],
        frozen_before_new_answers=True,software_reference_only=True,native_capture=False,original_ROM_identified=False,
        architectural_numeric_FPTAN_enabled=False,exception_behavior_qualified=False,original_instruction_timing=False,
        limitation='Numeric hypothesis for positive normal inputs, exponents -82..-1 up to pi/4, plus previously observed +0. Global constants fitted from old answers. New validation does not identify original internal controls, authenticate ROM, qualify unmasked exceptions or hardware timing.')
    write(out/'result.json',result)
    print(json.dumps(dict(tool_checks_passed=True,retained_pairs=len(retained),fresh_cases=len(plan),fresh_cohorts=summary,all_numeric_pairs_match=not gaps)))


if __name__=='__main__':main()
