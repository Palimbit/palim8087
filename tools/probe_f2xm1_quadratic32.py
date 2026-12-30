# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh discriminating challenge of the frozen floor32 quadratic hypothesis."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_quadratic32_reference import evaluate
from f2xm1_reconstruction_words_reference import A,B,reduction
from f2xm1_reconstruction_reference import constants
from f2xm1_seed_constraints import encode_ratio


def integer_prediction(sig,cut):
    p=sig*sig*B;scale=229 # 71-2*(-16-63)
    if cut:
        drop=p.bit_length()-32;p=(p>>drop)<<drop
    d=(A<<(scale-66))-(sig<<(scale-80))+p
    dword=(d+(1<<(scale-66))-1)>>(scale-66)
    return encode_ratio(sig,dword<<13)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    names=['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
           'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup']
    used={r['angle'] for name in names for r in json.loads((ROOT/'evidence'/f'{name}.json').read_text())['results']}
    base=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    sources=list(base['source_git_lf_sha256'])+['verification/f2xm1_quadratic32_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py','tools/probe_f2xm1_quadratic32.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    rng=random.Random(0xf232083);angles={};trials=0;upper=(constants()[-1]['word']+1)>>3
    while sum(v=='quadratic-discriminator' for v in angles.values())<128:
        sig=rng.randrange(1<<63,upper);raw=(16367<<64)|sig;trials+=1
        if f'{raw:020X}' in used or raw in angles:continue
        if integer_prediction(sig,False)!=integer_prediction(sig,True):angles[raw]='quadratic-discriminator'
        assert trials<2000000,'bounded discriminator search exhausted'
    while len(angles)<256:
        raw=(16367<<64)|rng.randrange(1<<63,upper)
        if f'{raw:020X}' not in used and raw not in angles:angles[raw]='random-upper-seed'
    plan=[]
    for raw in sorted(angles):
        prediction=evaluate(raw);assert not reduction(raw)[1]
        assert int(prediction['result'],16)==integer_prediction(raw&((1<<64)-1),True)
        for rc in range(4):plan.append(dict(angle=f'{raw:020X}',cw=f'{0x3ff|(rc<<10):04X}',pc=3,rc=rc,
            cohort=angles[raw],prediction=prediction,previous_prediction=f'{integer_prediction(raw&((1<<64)-1),False):020X}'))
    a.output.parent.mkdir(parents=True,exist_ok=True);plan_path=a.output.with_suffix('.plan.json');assert not plan_path.exists()
    encoded=json.dumps(plan,separators=(',',':')).encode();plan_path.write_bytes(encoded)
    reference=load_reference();rows=[]
    for index,entry in enumerate(plan):
        cw=int(entry['cw'],16);m=ExponentialMachine(reference);m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=display80(m.get(0x110,10))
        assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(env[2:4],'little')&0x383f==0x3820 and not m.events
        rows.append(dict(**entry,result=actual,matches_candidate=actual==entry['prediction']['result'],
                         matches_previous=actual==entry['previous_prediction'],sw=f'{int.from_bytes(env[2:4],"little"):04X}',**run))
        if (index+1)%400==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,h in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    assert plan_path.read_bytes()==encoded
    result=dict(schema='palim8087-f2xm1-quadratic32-observations-v1',capture_checks_passed=True,cases=len(rows),angles=len(angles),
        results=rows,discriminator_search_trials=trials,frozen_before_capture=True,
        plan_sha256=hashlib.sha256(encoded).hexdigest(),source_git_lf_sha256=frozen,prior_inputs_excluded=True,
        candidate_mismatches=sum(not r['matches_candidate'] for r in rows),previous_mismatches=sum(not r['matches_previous'] for r in rows),
        native_capture=False,original_controls_qualified=False,software_reference_only=True,
        qualification='Independent PC3 upper-seed test,128 planned discriminators and128 random inputs, all RC and masks/IEM set. No full-reconstruction, native exception/timing or physical32-bit control claim.')
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['cases','angles','candidate_mismatches','previous_mismatches','discriminator_search_trials']}))


if __name__=='__main__':main()
