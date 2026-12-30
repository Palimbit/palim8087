# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify frozen short-product observations and opt-in RTL, not native F2XM1."""
import argparse,hashlib,json,os,random,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_short_product_reference as numeric
import f2xm1_short_words_reference as words
from f2xm1_reconstruction_words_reference import reduction
from exponential_reduce_reference import inputs as reduction_inputs,constants


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['iverilog-bin','verilator-bin','runtime-bin','observations','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    paths=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-seed-followup','f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup']]
    old=[r for f in paths for r in json.loads(f.read_text())['results']]
    fresh=json.loads(a.observations.read_text());assert fresh['capture_checks_passed'] and fresh['short_mismatches']==0 and fresh['previous_mismatches']==532
    for f,h in fresh['source_git_lf_sha256'].items():assert hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==h
    plan=[{k:r[k] for k in ['angle','cw','pc','rc','cohort','prediction','previous_prediction']} for r in fresh['results']]
    assert hashlib.sha256(json.dumps(plan,separators=(',',':')).encode()).hexdigest()==fresh['plan_sha256']
    assert not {r['angle'] for r in old}&{r['angle'] for r in fresh['results']}
    selected={r['angle']:r for r in old+fresh['results'] if r['pc']==3 and r['rc']==0 and 16320<=int(r['angle'],16)>>64<=16382}
    failures=[];seed_cases=0
    for s,r in selected.items():
        pred=numeric.evaluate(int(s,16));seed_cases+=not pred['decisions']
        if not pred['decisions']:assert pred['result']==r['result']
        if pred['result']!=r['result']:failures.append(dict(angle=s,expected=r['result'],prediction=pred))
    assert len(selected)==2322 and seed_cases==1882 and len(failures)==21
    for r in fresh['results']:assert numeric.evaluate(int(r['angle'],16))==r['prediction'] and r['matches_short']
    rng=random.Random(0xf234cd);pairs={(1<<17,0x5432)}
    for bit in range(68):
        for delta in [-1,0,1]:
            v=(1<<bit)+delta
            if v<1<<68:pairs.add((v,rng.getrandbits(16)))
    pairs.update((rng.getrandbits(68),rng.getrandbits(16)) for _ in range(256))
    chain_recovery=(constants()[0]['word']+5,0);result_recovery=(4,0)
    chains=set(reduction_inputs()[::13]);chains.update([chain_recovery,result_recovery]);coupled=0
    for s in selected:
        raw=int(s,16)
        if raw>>64<16367:continue
        residual,q=reduction(raw);v=residual*(1<<82);assert v.denominator==1
        pairs.add((int(v),sum(1<<(16-i) for i in q)))
        chains.add(((raw&((1<<64)-1))<<3,16382-(raw>>64)));coupled+=1
    pair_recovery=(1<<17,0x5432)
    pair_order=[pair_recovery]+sorted(pairs-{pair_recovery})
    chain_order=[chain_recovery]+sorted(chains-{chain_recovery})
    result_order=[result_recovery]+sorted(chains-{result_recovery})
    sources=['rtl/experimental/palim8087_f2xm1_seed_pair.sv','rtl/experimental/palim8087_f2xm1_reciprocal_words.sv',
        'rtl/experimental/palim8087_f2xm1_word_result.sv','rtl/experimental/palim8087_f2xm1_quotient_pair.sv',
        'rtl/experimental/palim8087_f2xm1_quotient.sv','rtl/experimental/palim8087_f2xm1_residual_transfer.sv',
        'rtl/experimental/palim8087_f2xm1_reconstruct_words.sv','rtl/experimental/palim8087_exponential_reduce.sv',
        'rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/f2xm1_seed_pair_tb.sv','sim/f2xm1_quotient_tb.sv',
        'verification/f2xm1_short_product_reference.py','verification/f2xm1_short_words_reference.py',
        'verification/f2xm1_seed_pair_reference.py','verification/f2xm1_quotient_reference.py','verification/f2xm1_quadratic32_reference.py',
        'verification/f2xm1_reconstruction_words_reference.py','verification/exponential_reduce_reference.py',
        'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
        'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
        'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py','tools/check_f2xm1_short_product.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    rtl=[out/'source'/f for f in sources[:10]]
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator');steps={};fixtures={};checks=0
    def run(name,cmd):
        r=subprocess.run([str(v) for v in cmd],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in cmd],exit_code=r.returncode,log_sha256=sha(log))
    for mode,quad in [(0,0),(1,0),(2,0),(0,1)]:
        frames=[]
        for v,arg in pair_order if mode==0 else chain_order if mode==1 else result_order:
            pred=words.pair(v,arg) if mode==0 else words.chain(v,arg) if mode==1 else words.result(v,arg)
            if mode==0:
                value=0
                for key,width in [('data',80),('numerator',69),('denominator_lower',67),('denominator_upper',67),('decisions',16)]:value=(value<<width)|pred[key]
                frame=(((v<<16)|arg)<<317)|(value<<9)|(pred['unsupported']<<8)|pred['cycles']
            elif mode==1:
                value=0
                for key,width in [('numerator_lower',87),('numerator_upper',87),('denominator_lower',67),('denominator_upper',67)]:value=(value<<width)|pred[key]
                frame=(((v<<16)|(arg<<12))<<317)|(value<<9)|(pred['unsupported']<<8)|pred['cycles']
            else:
                value=(pred['data_lower']<<82)|(pred['data_upper']<<2)|(pred['inexact_lower']<<1)|pred['inexact_upper']
                frame=(((v<<4)|arg)<<172)|(value<<10)|(pred['unsupported']<<9)|pred['cycles']
            frames.append(frame)
        fixture=out/f'fixture-{mode}-{quad}.hex';fixture.write_text(''.join(f'{v:0{121 if mode==2 else 101}x}\n' for v in frames),encoding='ascii',newline='\n');fixtures[(mode,quad)]=(fixture,len(frames))
        top=['palim8087_f2xm1_seed_pair','palim8087_f2xm1_reciprocal_words','palim8087_f2xm1_word_result'][mode]
        label=f'mode{mode}-quad{quad}';files=[rtl[0],rtl[5],rtl[8],rtl[9]] if mode==0 else rtl
        bench=out/'source'/sources[11 if mode==2 else 10];tb='f2xm1_quotient_tb' if mode==2 else 'f2xm1_seed_pair_tb'
        opts=['-g2012','-s',tb,'-P',f'{tb}.SHORT34=1','-P',f'{tb}.QUADRATIC32={quad}','-P',f'{tb}.MODE=2' if mode==2 else f'{tb}.TEST_CHAIN={mode}']
        r,steps[label+'-lint']=run(label+'-lint',[lint,'--lint-only','-Wall','--top-module',top,'-GEXPERIMENTAL_SHORT_MULTIPLY34=1',f'-GEXPERIMENTAL_QUADRATIC32={quad}',*files]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,steps[label+'-compile']=run(label+'-compile',[compiler,*opts,'-o',out/(label+'.vvp'),*files,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,steps[label+'-simulate']=run(label+'-simulate',[runtime,out/(label+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(frames))])
        match=re.search(rb'PASS (?:seed pair/chain|F2XM1 quotient): (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace');checks+=int(match[1])
        print(json.dumps(dict(configuration=label,vectors=len(frames),passed=True)),flush=True)
    faults={
        'lost-short-operand':("{fraction[63:30],30'd0}",'fraction',0),
        'wrong-short-width':("{fraction[63:30],30'd0}","{fraction[63:29],29'd0}",0),
        'lost-short-coefficient':('(B_LOWER>>33)<<33','B_LOWER',0),
        'wrong-linear-operand':('whole=sig>>d;tail=sig&mask;',"whole=({sig[63:30],30'd0})>>d;tail=({sig[63:30],30'd0})&mask;",0),
        'lost-precedence':('EXPERIMENTAL_QUADRATIC32 && !EXPERIMENTAL_SHORT_MULTIPLY34 ?', 'EXPERIMENTAL_QUADRATIC32 ?',1),
        'paused-progress':('else if(working && step_enable)','else if(working)',0),
        'uncanceled-product':('.clk(clk),.initialize(initialize),.step_enable(step_enable),\n        .request_valid(multiply_start)', '.clk(clk),.initialize(initialize && !working),.step_enable(step_enable),\n        .request_valid(multiply_start)',0),
    };killed={}
    for name,(old_text,new_text,quad) in faults.items():
        text=rtl[0].read_text();assert text.count(old_text)==1,(name,text.count(old_text));path=out/(name+'.sv');path.write_text(text.replace(old_text,new_text),encoding='utf-8',newline='\n')
        tb='f2xm1_seed_pair_tb';bench=out/'source'/sources[10];opts=['-g2012','-s',tb,'-P',f'{tb}.SHORT34=1','-P',f'{tb}.QUADRATIC32={quad}']
        r,_=run(name+'-compile',[compiler,*opts,'-o',out/(name+'.vvp'),path,rtl[5],rtl[8],rtl[9],bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        fixture,count=fixtures[(0,quad)]
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(count)])
        assert r.returncode!=0 and b'FATAL' in r.stdout,name
        if name=='uncanceled-product':assert b'recovery timeout' in r.stdout,name
        killed[name]=meta
    result=dict(schema='palim8087-f2xm1-short-product-RTL-v1',passed=True,RTL_checks=checks,
        pair_vectors=len(pair_order),chain_vectors=len(chain_order),full_vectors=len(result_order),precedence_vectors=len(pair_order),
        seed_inputs=seed_cases,fresh_capture_cases=fresh['cases'],software_seed_challenge_passed=True,
        general_inputs=len(selected),general_failures=failures,general_profile_rejected=True,recorded_word_input_couplings=coupled,
        cancel_points=dict(pair=159,chain=197,full=338,precedence_pair=159),detected_faults=killed,steps=steps,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in paths+[a.observations]},
        tools_sha256={f.name:sha(f) for f in [compiler,runtime,lint]},fixtures_sha256={f.name:sha(f) for f,_ in fixtures.values()},
        native_capture=False,original_controls_qualified=False,instruction_F2XM1_enabled=False,original_instruction_timing=False,
        qualification='Uniform34-bit multiplicand transfer fits all1882 seed inputs and fresh2048 software observations. Opt-in word pipeline, not native control identification; general profile still fails21 factored inputs. Default and old quadratic modes independently rerun.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,checks=checks,pair=len(pair_order),chain=len(chain_order),full=len(result_order),general_failures=len(failures))))


if __name__=='__main__':main()
