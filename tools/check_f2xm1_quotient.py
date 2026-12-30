# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact quotient/dual-latency/full-result RTL contracts, numerical profile rejected."""
import argparse,hashlib,json,os,random,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_quotient_reference as model
from exponential_reduce_reference import inputs as reduction_inputs,constants
from f2xm1_reconstruction_words_reference import evaluate as baseline
from f2xm1_quadratic32_reference import evaluate as quadratic32


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['iverilog-bin','verilator-bin','runtime-bin','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True);rng=random.Random(0xf2d1667);dmin=1<<66;dmax=(1<<67)-1
    ns={0,1,(1<<87)-1}
    for bit in range(87):ns.update(v for v in [(1<<bit)-1,1<<bit,(1<<bit)+1] if v<1<<87)
    single={(n,d,rc) for n in ns for d in [dmin,dmin+1,dmax] for rc in range(4)}
    single.update((rng.getrandbits(87),rng.getrandbits(67),rc) for _ in range(128) for rc in range(4))
    for k in range(8):
        for delta in [-1,0,1]:
            for rc in range(4):single.add(((1<<83)+(k<<20)+(1<<19)+delta,dmin,rc))
    single.update((n,d,rc) for n in [0,1,(1<<87)-1] for d in [0,dmin-1] for rc in range(4))
    pair={(rng.getrandbits(87),rng.getrandbits(67),rng.getrandbits(87),rng.getrandbits(67),rc)
          for _ in range(192) for rc in range(4)}
    for n in [0,1,(1<<86),(1<<87)-1]:
        for other in [0,1,(1<<86),(1<<87)-1]:
            for dlo,dhi in [(dmin,dmax),(0,dmin),(dmin,0)]:
                for rc in range(4):pair.add((n,dlo,other,dhi,rc))
    single_recovery=(1,dmin,0);pair_recovery=(1,dmin,1<<86,dmin,0)
    single_order=[single_recovery]+sorted(single-{single_recovery})
    pair_order=[pair_recovery]+sorted(pair-{pair_recovery})
    inputs=[ROOT/'evidence'/f'{n}.json' for n in ['f2xm1-reference','f2xm1-precision-domain','f2xm1-reconstruction-observations',
        'f2xm1-reconstruction-words-followup','f2xm1-quadratic32-followup','f2xm1-seed-alias-capture']]
    observed={r['angle']:r for f in inputs for r in json.loads(f.read_text())['results'] if r['pc']==3 and r['rc']==0 and
              16367<=int(r['angle'],16)>>64<=16382}
    chains=set(reduction_inputs()[::13]);recovery=(4,0);chains.add(recovery)
    for s in observed:
        raw=int(s,16);chains.add(((raw&((1<<64)-1))<<3,16382-(raw>>64)))
    for s in {r['angle'] for r in json.loads(inputs[-1].read_text())['results']}:
        raw=int(s,16);v=(raw&((1<<64)-1))<<((raw>>64)-16383+19)
        chains.add((constants()[14]['word']+1+v//2,14))
    chain_order=[recovery]+sorted(chains-{recovery})
    numeric_failures={}
    for profile in [0,1]:
        failed=[]
        for s,r in observed.items():
            raw=int(s,16);v=(raw&((1<<64)-1))<<3;first=16382-(raw>>64)
            result=model.result(v,first,bool(profile));pred=(quadratic32 if profile else baseline)(raw)
            assert result['data_lower']==int(pred['result'],16)
            if result['data_lower']!=int(r['result'],16):failed.append(s)
        numeric_failures[profile]=failed
    assert len(observed)==707 and len(numeric_failures[0])==72 and len(numeric_failures[1])==103
    sources=['rtl/experimental/palim8087_f2xm1_quotient.sv','rtl/experimental/palim8087_f2xm1_quotient_pair.sv',
        'rtl/experimental/palim8087_f2xm1_word_result.sv','rtl/experimental/palim8087_f2xm1_reciprocal_words.sv',
        'rtl/experimental/palim8087_f2xm1_seed_pair.sv','rtl/experimental/palim8087_f2xm1_residual_transfer.sv',
        'rtl/experimental/palim8087_f2xm1_reconstruct_words.sv','rtl/experimental/palim8087_exponential_reduce.sv',
        'rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/f2xm1_quotient_tb.sv',
        'verification/f2xm1_quotient_reference.py','verification/f2xm1_seed_pair_reference.py',
        'verification/f2xm1_quadratic32_reference.py','verification/f2xm1_reconstruction_words_reference.py',
        'verification/exponential_reduce_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_reciprocal_seed_reference.py','verification/f2xm1_seed_constraints.py',
        'verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py','verification/tangent_seed_reference.py',
        'verification/load_reference.py','verification/rounding_reference.py','tools/check_f2xm1_quotient.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    rtl=[out/'source'/f for f in sources[:10]];bench=out/'source'/sources[10]
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator');steps={};fixtures={};checks=0
    def run(name,cmd):
        r=subprocess.run([str(v) for v in cmd],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in cmd],exit_code=r.returncode,log_sha256=sha(log))
    def files(mode,allfiles):return [allfiles[0],allfiles[9]] if mode==0 else [allfiles[0],allfiles[1],allfiles[9]] if mode==1 else allfiles
    for mode,profile in [(0,0),(1,0),(2,0),(2,1)]:
        vectors=[]
        for row in single_order if mode==0 else pair_order if mode==1 else chain_order:
            if mode==0:
                n,d,rc=row;pred=model.quotient(n,d,rc);request=(n<<69)|(d<<2)|rc
                value=(pred['data']<<2)|pred['inexact']
            else:
                if mode==1:
                    nlo,dlo,nhi,dhi,rc=row;pred=model.pair(*row);request=0
                    for part,width in [(nlo,87),(dlo,67),(nhi,87),(dhi,67),(rc,2)]:request=(request<<width)|part
                else:
                    v,first=row;pred=model.result(v,first,bool(profile));request=(v<<4)|first
                value=(pred['data_lower']<<82)|(pred['data_upper']<<2)|(pred['inexact_lower']<<1)|pred['inexact_upper']
            vectors.append((request<<172)|(value<<10)|(pred['unsupported']<<9)|pred['cycles'])
        assert len(vectors)<=8192 and all(v<1<<482 for v in vectors)
        fixture=out/f'fixture-{mode}-{profile}.hex';fixture.write_text(''.join(f'{v:0121x}\n' for v in vectors),encoding='ascii',newline='\n');fixtures[(mode,profile)]=(fixture,len(vectors))
        label=f'mode{mode}-profile{profile}';top=['palim8087_f2xm1_quotient','palim8087_f2xm1_quotient_pair','palim8087_f2xm1_word_result'][mode]
        args=[f'-GEXPERIMENTAL_QUADRATIC32={profile}'] if mode==2 else []
        r,steps[label+'-lint']=run(label+'-lint',[lint,'--lint-only','-Wall','--top-module',top,*args,*files(mode,rtl)]);assert r.returncode==0,r.stderr.decode(errors='replace')
        opts=['-g2012','-s','f2xm1_quotient_tb','-P',f'f2xm1_quotient_tb.MODE={mode}','-P',f'f2xm1_quotient_tb.QUADRATIC32={profile}']
        r,steps[label+'-compile']=run(label+'-compile',[compiler,*opts,'-o',out/(label+'.vvp'),*files(mode,rtl),bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,steps[label+'-simulate']=run(label+'-simulate',[runtime,out/(label+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors))])
        match=re.search(rb'PASS F2XM1 quotient: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace');checks+=int(match[1])
        print(json.dumps(dict(configuration=label,passed=True,vectors=len(vectors))),flush=True)
    faults={
        'wrong-exponent':(0,0,"exponent<=9'sd3","exponent<=9'sd2"),
        'lost-sticky':(0,0,'.significand_grs({quotient,|remainder})',".significand_grs({quotient,1'b0})"),
        'short-division':(0,0,'if(iteration==64)','if(iteration==63)'),
        'strict-compare':(0,0,"shifted>={1'b0,denominator}","shifted>{1'b0,denominator}"),
        'lost-inexact':(0,0,'response_inexact<=inexact;','response_inexact<=0;'),
        'live-rounding':(0,0,'.rounding_control(rounding)','.rounding_control(request_rounding)'),
        'paused-quotient':(0,0,'else if(working && step_enable)','else if(working)'),
        'uncanceled-quotient':(0,0,'state<=IDLE;pending<=0;','if(working)state<=state;else state<=IDLE;pending<=0;'),
        'pair-early-consume':(1,1,'state==WAIT_RESULTS && step_enable && hi_valid','state==WAIT_RESULTS && step_enable'),
        'pair-wrong-upper':(1,1,'nhi<=request_numerator_upper','nhi<=request_numerator_lower'),
        'full-cycle-overflow':(2,2,'response_unsupported<=quotient_bad;\n                        response_cycles<=elapsed+9\'d1;',"response_unsupported<=quotient_bad;\n                        response_cycles<={1'b0,elapsed[7:0]}+9'd1;"),
        'full-uncanceled-child':(2,2,'.clk(clk),.initialize(initialize),.step_enable(step_enable),\n        .request_valid(state==WORDS_START)', '.clk(clk),.initialize(initialize && !working),.step_enable(step_enable),\n        .request_valid(state==WORDS_START)'),
    };killed={}
    for name,(index,mode,old,new) in faults.items():
        text=rtl[index].read_text();assert text.count(old)==1,(name,text.count(old));path=out/(name+'.sv');path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        mutated=rtl.copy();mutated[index]=path
        opts=['-g2012','-s','f2xm1_quotient_tb','-P',f'f2xm1_quotient_tb.MODE={mode}']
        r,_=run(name+'-compile',[compiler,*opts,'-o',out/(name+'.vvp'),*files(mode,mutated),bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        fixture,count=fixtures[(mode,0)]
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(count)])
        assert r.returncode!=0 and b'FATAL' in r.stdout,name
        if name=='uncanceled-quotient':assert b'canceled work' in r.stdout,name
        if name=='full-uncanceled-child':assert b'recovery timeout' in r.stdout,name
        killed[name]=meta
    result=dict(schema='palim8087-f2xm1-quotient-RTL-v1',passed=True,RTL_checks=checks,
        single_vectors=len(single_order),pair_vectors=len(pair_order),full_vectors_per_profile=len(chain_order),
        full_profiles=2,recorded_input_couplings=len(observed),numerical_failures=numeric_failures,candidate_rejected=True,
        cancel_points=dict(single=154,pair=156,full_per_profile=338),detected_faults=killed,steps=steps,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in inputs},tools_sha256={f.name:sha(f) for f in [compiler,runtime,lint]},
        fixtures_sha256={f.name:sha(f) for f,_ in fixtures.values()},native_capture=False,instruction_F2XM1_enabled=False,
        original_controls_qualified=False,original_instruction_timing=False,
        qualification='Positive Q83/Q66 quotient exact to explicit RC, retained dual asynchronous responses, complete normalized-word result in RNE64. Numeric inexact is not an architectural exception. Both full profiles remain rejected; no ISA, physical controls or original clocks.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,checks=checks,single=len(single_order),pair=len(pair_order),full_per_profile=len(chain_order))))


if __name__=='__main__':main()
