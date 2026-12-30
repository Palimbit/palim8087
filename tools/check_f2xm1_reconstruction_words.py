# SPDX-License-Identifier: GPL-3.0-or-later
"""Check explicit transfer/reconstruction RTL; retain numerical profile failures."""
import argparse, hashlib, itertools, json, os, random, re, shutil, subprocess, sys
from fractions import Fraction as F
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as model
from f2xm1_reciprocal_seed_reference import constants as seed_constants


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','observations','output']:
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations']]
    old={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results']
         if r['pc']==3 and r['rc']==0 and 16320<=int(r['angle'],16)>>64<=16382}
    assert len(old)==497
    fresh=json.loads(a.observations.read_text());assert fresh['capture_checks_passed'] and fresh['candidate_already_rejected']
    assert not old.keys() & {r['angle'] for r in fresh['results']}
    plan=[{k:r[k] for k in ['angle','cw','pc','rc','cohort','prediction']} for r in fresh['results']]
    assert hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest()==fresh['plan_sha256']
    scores=[]
    def score(controls):
        matches=sum(model.evaluate(int(s,16),**controls)['result']==r['result'] for s,r in old.items())
        scores.append(dict(controls=controls,matches=matches,total=len(old)))
    for transfer,bits,mode,seed_first in itertools.product(['exact','floor64','nearest64','ceil64'],[0,64,67,68],['floor','nearest','ceil'],[False,True]):
        if bits==0 and mode!='floor':continue
        score(dict(transfer=transfer,bits=bits,mode=mode,seed_first=seed_first))
    for table_offset,bits,add_bits,add_mode,policy in itertools.product([0,1],[67,68,69,70],[0,64,67,68],['floor','nearest','ceil'],['combined','separate']):
        if not add_bits and (add_mode!='floor' or policy!='combined'):continue
        score(dict(table_offset=table_offset,bits=bits,add_bits=add_bits,add_mode=add_mode,policy=policy))
    assert len(scores)==232 and max(s['matches'] for s in scores)==491
    failed=[]
    for r in list(old.values())+fresh['results']:
        predicted=model.evaluate(int(r['angle'],16))
        if predicted['result']!=r['result']:
            failed.append(dict(angle=r['angle'],rc=r['rc'],expected=r['result'],prediction=predicted))
    assert len(failed)==6+fresh['pc3_mismatches']
    # Contract vectors include non-captured words, ties, carries and every decision bit.
    rng=random.Random(0xf268831);values={0,(1<<67)-1,1<<67,(1<<68)-1}
    for bit in range(67):
        values.update(v for v in [(1<<bit)-1,1<<bit,(1<<bit)+1] if v<1<<68)
    values.update((1<<66)+(retained<<3)+tail for retained in range(16) for tail in range(8))
    values.update(rng.getrandbits(68) for _ in range(1024))
    triples={(rng.getrandbits(83),rng.getrandbits(67),rng.getrandbits(16)) for _ in range(1200)}
    for n in [0,1,(1<<67)-1,1<<67,(1<<82),(1<<83)-1]:
        for d in [0,(1<<66)-1,1<<66,(1<<67)-1]:
            for mask in [0,65535]+[1<<bit for bit in range(16)]:triples.add((n,d,mask))
    coupled=0
    for r in {r['angle']:r for r in list(old.values())+fresh['results']}.values():
        raw=int(r['angle'],16)
        if raw>>64<16367:continue
        residual,decisions=model.reduction(raw);word=residual*(1<<82)
        assert word.denominator==1;values.add(int(word));t=model.transfer(int(word))
        for b in [model.B,seed_constants('nearest','ceil')[1]]:
            diagnostic=model.evaluate(raw,b=b);d=diagnostic['denominator']
            mask=sum(1<<(16-i) for i in decisions);triple=t['numerator'],d,mask
            oracle=model.reconstruct(*triple)
            assert F(oracle['numerator'],1<<83)==F(diagnostic['numerator'])
            triples.add(triple);coupled+=1
    transfer_rows=[];reconstruction_rows=[]
    for value in sorted(values):
        pred=model.transfer(value);frame=value
        for name,width in [('data',80),('numerator',69),('unsupported',1),('cycles',7)]:frame=(frame<<width)|pred[name]
        transfer_rows.append(frame)
    for n,d,mask in sorted(triples):
        pred=model.reconstruct(n,d,mask);frame=(n<<83)|(d<<16)|mask
        for name,width in [('numerator',87),('unsupported',1),('cycles',5)]:frame=(frame<<width)|pred[name]
        reconstruction_rows.append(frame)
    tf=out/'transfer.hex';rf=out/'reconstruct.hex'
    tf.write_text(''.join(f'{v:057x}\n' for v in transfer_rows),encoding='ascii',newline='\n')
    rf.write_text(''.join(f'{v:065x}\n' for v in reconstruction_rows),encoding='ascii',newline='\n')
    sources=['rtl/experimental/palim8087_f2xm1_residual_transfer.sv','rtl/experimental/palim8087_f2xm1_reconstruct_words.sv',
             'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/f2xm1_reconstruction_words_tb.sv','verification/f2xm1_reconstruction_words_reference.py',
             'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
             'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
             'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py',
             'tools/check_f2xm1_reconstruction_words.py']
    for f in sources:
        target=out/'source'/f;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,target)
    rtl=[out/'source'/f for f in sources[:3]];bench=out/'source'/sources[3]
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator');steps={}
    def run(name,cmd):
        r=subprocess.run([str(v) for v in cmd],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in cmd],exit_code=r.returncode,log_sha256=sha(log))
    for name,top,files in [('transfer','palim8087_f2xm1_residual_transfer',[rtl[0],rtl[2]]),('reconstruct','palim8087_f2xm1_reconstruct_words',[rtl[1]])]:
        r,steps[name+'-lint']=run(name+'-lint',[lint,'--lint-only','-Wall','--top-module',top,*files]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','f2xm1_reconstruction_words_tb','-o',out/'test.vvp',*rtl,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    args=['+transfer='+str(tf),'+reconstruct='+str(rf),'+nt='+str(len(transfer_rows)),'+nr='+str(len(reconstruction_rows))]
    r,steps['simulate']=run('simulate',[runtime,out/'test.vvp',*args]);match=re.search(rb'PASS F2XM1 reconstruction words: (\d+) checks',r.stdout)
    assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    faults={
        'transfer-scale':(0,'carry ? 5 : 4','carry ? 4 : 3'),
        'transfer-carry':(0,"+{15'd0,carry}","+16'd0"),
        'transfer-sticky':(0,'.significand_grs(fraction)',".significand_grs({fraction[66:1],1'b0})"),
        'transfer-pause':(0,'else if(active && step_enable)','else if(active)'),
        'transfer-cancel':(0,'active<=0;pending<=0;','if(active)active<=1;else active<=0;pending<=0;'),
        'inverse-order':(1,"5'd16-{1'b0,cursor}","5'd1+{1'b0,cursor}"),
        'inverse-scale':(1,"{20'd0,denominator,17'd0}","{21'd0,denominator,16'd0}"),
        'inverse-width':(1,"highest-7'd67","highest-7'd66"),
        'inverse-live-mask':(1,'if(decisions[cursor])','if(request_decisions[cursor])'),
        'inverse-pause':(1,'else if(active && step_enable)','else if(active)'),
        'inverse-cancel':(1,'active<=0;pending<=0;','if(active)active<=1;else active<=0;pending<=0;'),
    };killed={}
    for name,(index,old_text,new_text) in faults.items():
        text=rtl[index].read_text();assert text.count(old_text)==1,(name,text.count(old_text))
        path=out/(name+'.sv');path.write_text(text.replace(old_text,new_text),encoding='utf-8',newline='\n')
        files=rtl.copy();files[index]=path
        r,_=run(name+'-compile',[compiler,'-g2012','-s','f2xm1_reconstruction_words_tb','-o',out/(name+'.vvp'),*files,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run(name,[runtime,out/(name+'.vvp'),*args]);assert r.returncode!=0 and b'FATAL' in r.stdout,name
        if name.endswith('-cancel'):assert b'canceled work' in r.stdout,name
        killed[name]=meta
    result=dict(schema='palim8087-f2xm1-reconstruction-words-v1',passed=True,
        transfer_vectors=len(transfer_rows),reconstruction_vectors=len(reconstruction_rows),coupled_seed_endpoint_vectors=coupled,
        RTL_checks=int(match[1]),detected_faults=killed,steps=steps,calibration_profiles=scores,
        known_arguments=len(old),selected_known_matches=491,selected_known_failures=6,
        fresh_cases=fresh['cases'],fresh_failures=fresh['pc3_mismatches'],numerical_failures=failed,
        candidate_rejected=True,native_capture=False,instruction_F2XM1_enabled=False,original_controls_qualified=False,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in inputs+[a.observations]},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},
        fixtures_sha256={f.name:sha(f) for f in [tf,rf]},
        qualification='Verified explicit Q82-to-RNE64 transfer and Q83/Q66 floor68 inverse-word contracts. Rational seed endpoints couple to word oracle, not to the narrower existing seed RTL. Numerical diagnostic is rejected; no ISA/flags/native timing or physical constant qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','transfer_vectors','reconstruction_vectors','RTL_checks','fresh_failures','candidate_rejected']}))


if __name__=='__main__':main()
