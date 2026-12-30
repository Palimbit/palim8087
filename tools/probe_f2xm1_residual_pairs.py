# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze paired seed/reconstruction requests before guarded E8087 observation."""
import argparse,hashlib,json,sys
from pathlib import Path
from probe_f2xm1_reference import ExponentialMachine,load_reference,fp,word,real80,display80
from probe_f2xm1_short_product import integer_prediction
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_residual_pair_reference import prepare,seed_prediction
from f2xm1_reconstruction_words_reference import reduction

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('new build file required')
    inputs=[ROOT/'evidence'/(n+'.json') for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup','f2xm1-short-product-followup']]
    rows={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
          16320<=int(r['angle'],16)>>64<=16382}
    pairs=[prepare(int(s,16),r['result']) for s,r in sorted(rows.items()) if reduction(int(s,16))[1]]
    assert len(pairs)==440
    sources=list(json.loads(inputs[0].read_text())['source_git_lf_sha256'])+[
        'tools/probe_f2xm1_short_product.py','tools/probe_f2xm1_residual_pairs.py',
        'verification/f2xm1_residual_pair_reference.py','verification/f2xm1_short_product_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py']
    frozen={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources}
    requests={}
    for pair in pairs:
        requests[pair['angle'],0]=dict(angle=pair['angle'],pc=3,rc=0,cw='03FF',role='original-replay',prediction=pair['predicted_original'])
        raw=int(pair['residual_input'],16);prediction=seed_prediction(raw)
        assert prediction==f'{integer_prediction(raw,True):020X}'
        for rc in range(4):requests[pair['residual_input'],rc]=dict(angle=pair['residual_input'],pc=3,rc=rc,
            cw=f'{0x3ff|(rc<<10):04X}',role='residual',prediction=prediction)
    plan=dict(pairs=pairs,requests=[requests[k] for k in sorted(requests)])
    encoded=json.dumps(plan,separators=(',',':')).encode();a.output.parent.mkdir(parents=True,exist_ok=True)
    planpath=a.output.with_suffix('.plan.json');assert not planpath.exists();planpath.write_bytes(encoded)
    reference=load_reference();results=[]
    for index,entry in enumerate(plan['requests']):
        cw=int(entry['cw'],16);machine=ExponentialMachine(reference)
        machine.put(0x100,real80(entry['angle']));machine.put(0x140,word(cw))
        body=b'\xcd\xf6'+fp(0xd9,0x2e,0x140)+fp(0xdb,0x2e,0x100)+b'\xcd\xf2'+fp(0xd9,0xf0)
        body+=b'\xcd\xf3'+fp(0xd9,0x36,0x160)+b'\xcd\xf4'+fp(0xdb,0x3e,0x110)
        run=machine.run(body);env=machine.get(0x160,14);actual=display80(machine.get(0x110,10))
        assert int.from_bytes(env[:2],'little')==cw and int.from_bytes(env[2:4],'little')&0x383f==0x3820 and not machine.events
        results.append(dict(**entry,result=actual,matches_prediction=actual==entry['prediction'],sw=f'{int.from_bytes(env[2:4],"little"):04X}',**run))
        if (index+1)%200==0:print(json.dumps(dict(captured=index+1,total=len(requests))),flush=True)
    assert planpath.read_bytes()==encoded
    for s,h in frozen.items():assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    lookup={(r['angle'],r['rc']):r for r in results}
    replays=[p['angle'] for p in pairs if lookup[p['angle'],0]['result']!=p['previous_result']]
    residual_bad=[r for r in results if r['role']=='residual' and not r['matches_prediction']]
    result=dict(schema='palim8087-f2xm1-residual-pair-observations-v1',capture_checks_passed=True,
        pairs=pairs,results=results,cases=len(results),unique_residuals=len({p['residual_input'] for p in pairs}),
        replay_changes=replays,residual_mismatches=residual_bad,frozen_before_capture=True,
        plan_sha256=hashlib.sha256(encoded).hexdigest(),source_git_lf_sha256=frozen,
        input_receipts_sha256={str(f):hashlib.sha256(f.read_bytes()).hexdigest() for f in inputs},
        native_capture=False,original_controls_qualified=False,RTL_changed=False,
        qualification='Paired external observations of original inputs and their own-model RNE64 residuals. A matching standalone seed does not identify internal numerator/denominator, GRS or original reduction. No private arithmetic source read or adapted.')
    a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(cases=len(results),pairs=440,residuals=result['unique_residuals'],replay_changes=len(replays),residual_mismatches=len(residual_bad))))

if __name__=='__main__':main()
