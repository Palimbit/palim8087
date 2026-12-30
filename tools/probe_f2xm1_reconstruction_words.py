# SPDX-License-Identifier: GPL-3.0-or-later
"""Fresh challenge of reciprocal N/D transfers, still rejected by known cases."""
import argparse,hashlib,json,random,sys
from fractions import Fraction
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_reconstruction_reference import constants,decode
from f2xm1_reconstruction_words_reference import evaluate
from tangent_seed_reference import encode
from f2xm1_reference import compare


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    prior=json.loads((ROOT/'evidence/f2xm1-precision-domain.json').read_text());base=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text())
    used={r['angle'] for name in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations','f2xm1-seed-followup','f2xm1-seed-alias-capture'] for r in json.loads((ROOT/'evidence'/f'{name}.json').read_text())['results']}
    sources=list(prior['source_git_lf_sha256'])+['verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py','verification/tangent_seed_reference.py',
        'verification/rounding_reference.py','tools/probe_f2xm1_reconstruction_words.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    rng=random.Random(0xf2c6831);angles={}
    def add(raw,cohort):
        if f'{raw:020X}' in used or raw in angles:return
        try:decode(raw)
        except ValueError:return
        angles[raw]=cohort
    for exponent in range(16367,16383):
        for sig in [1<<63,(1<<63)+1,(1<<64)-1,(1<<64)-2,rng.randrange(1<<63,1<<64)]:add((exponent<<64)|sig,'exponent-grid')
    for delta in range(17,49):add(0x3ffe8000000000000000-delta,'half-neighbor')
    for row in constants()[1:]:
        center=encode(Fraction(row['word']+1,1<<(66+row['index'])),3,0)
        for delta in [-6,-5,-4,-3,3,4,5,6]:add(center+delta,'single-factor-boundary')
    count=0
    while count<32:
        value=sum((Fraction(row['word']+1,1<<(66+row['index'])) for row in constants()[1:] if rng.randrange(4)==0),Fraction())+Fraction(rng.randrange(1,128),1<<40)
        if not Fraction(0)<value<Fraction(1,2):continue
        before=len(angles);add(encode(value,3,0),'mixed-factors');count+=len(angles)>before
    while len(angles)<256:add((rng.randrange(16367,16382)<<64)|rng.randrange(1<<63,1<<64),'fresh-random')
    ordered=sorted(angles);survey=set()
    plan=[dict(angle=f'{raw:020X}',cw=f'{0xff|(pc<<8)|(rc<<10):04X}',pc=pc,rc=rc,cohort=angles[raw],
        prediction=evaluate(raw) if pc==3 else None)
        for raw in ordered for pc in ([0,2,3] if raw in survey else [3]) for rc in range(4)]
    a.output.parent.mkdir(parents=True,exist_ok=True);plan_path=a.output.with_suffix('.plan.json');assert not plan_path.exists()
    encoded=json.dumps(plan,separators=(',',':')).encode();plan_path.write_bytes(encoded);plan_sha=hashlib.sha256(encoded).hexdigest()
    reference=load_reference();rows=[];checks=0
    for index,entry in enumerate(plan):
        raw=int(entry['angle'],16);cw=int(entry['cw'],16);m=ExponentialMachine(reference)
        m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=int(display80(m.get(0x110,10)),16)
        assert int.from_bytes(env[:2],'little')==cw;checks+=1
        assert int.from_bytes(env[2:4],'little')&0x3800==0x3800;checks+=1
        assert not m.events;checks+=1
        rows.append(dict(**entry,result=f'{actual:020X}',matches_candidate=entry['prediction']['result']==f'{actual:020X}' if entry['pc']==3 else None,
            mathematical_comparison=compare(raw,actual),sw=f'{int.from_bytes(env[2:4],"little"):04X}',
            tag=f'{int.from_bytes(env[4:6],"little"):04X}',**run))
        if (index+1)%400==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,d in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==d;checks+=1
    assert hashlib.sha256(plan_path.read_bytes()).hexdigest()==plan_sha;checks+=1
    receipt=dict(schema='palim8087-f2xm1-reciprocal-reconstruction-observations-v1',capture_checks_passed=True,cases=len(rows),checks=checks,angles=len(angles),results=rows,
        frozen_before_capture=True,plan_sha256=plan_sha,training_inputs_excluded=True,candidate_already_rejected=True,
        pc3_cases=sum(r['pc']==3 for r in rows),pc3_mismatches=sum(r['matches_candidate'] is False for r in rows),
        source_git_lf_sha256=frozen,linker=reference[1],software_reference_only=True,native_capture=False,
        numeric_RTL_enabled=False,original_controls_qualified=False,
        limitation='Independent reduced-domain challenge of a known failed reciprocal reconstruction hypothesis, not an accepted implementation. All masks/IEM set. No native entry-state/IRQ/timing or reduced-PC implementation claim.')
    a.output.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:receipt[k] for k in ['cases','angles','pc3_cases','pc3_mismatches']}))


if __name__=='__main__':main()
