# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent frozen challenge of the uniform34-bit short-product hypothesis."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_short_product_reference import evaluate,SHORT_B
from f2xm1_reconstruction_words_reference import A,B,reduction
from f2xm1_reconstruction_reference import constants
from f2xm1_seed_constraints import encode_ratio


def integer_prediction(raw,short):
    exponent=(raw>>64)-16383;sig=raw&((1<<64)-1);q=exponent-63;scale=71-2*q
    operand=(sig>>30)<<30 if short else sig
    product=sig*operand*(SHORT_B if short else B)
    d=(A<<(scale-66))-(sig<<(scale+q-1))+product
    k=(d+(1<<(scale-66))-1)>>(scale-66)
    return encode_ratio(sig,k<<(-exponent-3))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    names=['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations','f2xm1-seed-followup',
           'f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']
    used={r['angle'] for name in names for r in json.loads((ROOT/'evidence'/f'{name}.json').read_text())['results']}
    base=json.loads((ROOT/'evidence/f2xm1-reference.json').read_text());sources=list(base['source_git_lf_sha256'])+[
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','tools/probe_f2xm1_short_product.py']
    frozen={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources}
    rng=random.Random(0xf2346483);angles={};upper=(constants()[-1]['word']+1)>>3;trials=0
    def add(raw,label):
        if f'{raw:020X}' in used or raw in angles:return False
        angles[raw]=label;return True
    while sum(c=='short-discriminator' for c in angles.values())<128:
        raw=(16367<<64)|rng.randrange(1<<63,upper);trials+=1
        if integer_prediction(raw,False)!=integer_prediction(raw,True):add(raw,'short-discriminator')
        assert trials<2000000
    while sum(c=='short-boundary' for c in angles.values())<128:
        base_sig=rng.randrange((1<<63)>>30,upper>>30)<<30
        for delta in [-1,0,1,1<<29]:
            if sum(c=='short-boundary' for c in angles.values())>=128:break
            sig=base_sig+delta
            if 1<<63<=sig<upper:add((16367<<64)|sig,'short-boundary')
    while sum(c=='random-upper' for c in angles.values())<128:add((16367<<64)|rng.randrange(1<<63,upper),'random-upper')
    while len(angles)<512:add((rng.randrange(16320,16367)<<64)|rng.randrange(1<<63,1<<64),'random-exponents')
    assert len(angles)==512
    plan=[]
    for raw in sorted(angles):
        prediction=evaluate(raw);assert not prediction['decisions']
        assert int(prediction['result'],16)==integer_prediction(raw,True)
        for rc in range(4):plan.append(dict(angle=f'{raw:020X}',cw=f'{0x3ff|(rc<<10):04X}',pc=3,rc=rc,
            cohort=angles[raw],prediction=prediction,previous_prediction=f'{integer_prediction(raw,False):020X}'))
    a.output.parent.mkdir(parents=True,exist_ok=True);plan_path=a.output.with_suffix('.plan.json');assert not plan_path.exists()
    encoded=json.dumps(plan,separators=(',',':')).encode();plan_path.write_bytes(encoded)
    reference=load_reference();rows=[]
    for index,entry in enumerate(plan):
        cw=int(entry['cw'],16);m=ExponentialMachine(reference);m.put(0x100,real80(entry['angle']));m.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=m.run(body);env=m.get(0x160,14);actual=display80(m.get(0x110,10))
        assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(env[2:4],'little')&0x383f==0x3820 and not m.events
        rows.append(dict(**entry,result=actual,matches_short=actual==entry['prediction']['result'],matches_previous=actual==entry['previous_prediction'],
                         sw=f'{int.from_bytes(env[2:4],"little"):04X}',**run))
        if (index+1)%400==0:print(json.dumps(dict(captured=index+1)),flush=True)
    for f,h in frozen.items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    assert plan_path.read_bytes()==encoded
    result=dict(schema='palim8087-f2xm1-short-product-observations-v1',capture_checks_passed=True,cases=len(rows),angles=len(angles),results=rows,
        frozen_before_capture=True,plan_sha256=hashlib.sha256(encoded).hexdigest(),source_git_lf_sha256=frozen,prior_inputs_excluded=True,
        discriminator_search_trials=trials,short_mismatches=sum(not r['matches_short'] for r in rows),previous_mismatches=sum(not r['matches_previous'] for r in rows),
        native_capture=False,original_controls_qualified=False,software_reference_only=True,
        qualification='Independent four-cohort PC3 seed challenge,512 new arguments/all RC/masks/IEM. Uniform34 significant bits in one multiplicand per quadratic product is a software hypothesis; no native short-multiply width, microcode, reduced-PC, exception-entry or timing qualification.')
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['cases','angles','short_mismatches','previous_mismatches']}))


if __name__=='__main__':main()
