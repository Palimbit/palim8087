# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify explicit N/D producer and linked inverse-word pipeline, NOT ISA F2XM1."""
import argparse,hashlib,json,os,random,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import f2xm1_seed_pair_reference as model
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
          'f2xm1-seed-alias-capture','f2xm1-reconstruction-words-followup']]+[a.observations]
    captures=[r for f in paths for r in json.loads(f.read_text())['results']]
    rows={r['angle']:r for r in captures if r['pc']==3 and r['rc']==0 and 16367<=int(r['angle'],16)>>64<=16382}
    rng=random.Random(0xf2ad083);values={(1<<17,0x5432)}
    values.update((v,rng.randrange(65536)) for v in [0,1,(1<<67)-1,1<<67,(1<<68)-1])
    for bit in range(67):
        values.update((v,rng.randrange(65536)) for v in [(1<<bit)-1,1<<bit,(1<<bit)+1])
    values.update((rng.getrandbits(68),rng.getrandbits(16)) for _ in range(384))
    recovery=(constants()[0]['word']+5,0) # ceil beta1 +4 -> residue 2^-65; maximum196 steps
    chains={recovery};chains.update(reduction_inputs()[::13])
    coupled=0
    for s,r in rows.items():
        raw=int(s,16);residual,q=reduction(raw);v=residual*(1<<82);assert v.denominator==1
        mask=sum(1<<(16-i) for i in q);values.add((int(v),mask));chains.add(((raw&((1<<64)-1))<<3,16382-(raw>>64)));coupled+=1
    aliases=json.loads((ROOT/'evidence/f2xm1-seed-alias-capture.json').read_text())
    for s in {r['angle'] for r in aliases['results']}:
        raw=int(s,16);e=(raw>>64)-16383;v=(raw&((1<<64)-1))<<(e+19)
        values.add((v,65535));assert v%2==0
        chains.add((constants()[14]['word']+1+v//2,14))
    pair_order=[(1<<17,0x5432)]+sorted(values-{(1<<17,0x5432)})
    chain_order=[recovery]+sorted(chains-{recovery})
    sources=['rtl/experimental/palim8087_f2xm1_seed_pair.sv','rtl/experimental/palim8087_f2xm1_reciprocal_words.sv',
             'rtl/experimental/palim8087_f2xm1_residual_transfer.sv','rtl/experimental/palim8087_f2xm1_reconstruct_words.sv',
             'rtl/experimental/palim8087_exponential_reduce.sv','rtl/palim8087_transcendental_product.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv',
             'sim/f2xm1_seed_pair_tb.sv','verification/f2xm1_seed_pair_reference.py','verification/f2xm1_quadratic32_reference.py',
             'verification/f2xm1_reconstruction_words_reference.py','verification/exponential_reduce_reference.py',
             'verification/f2xm1_reconstruction_reference.py','verification/f2xm1_reciprocal_seed_reference.py',
             'verification/f2xm1_seed_constraints.py','verification/f2xm1_reference.py','verification/f2xm1_tiny_interval_reference.py',
             'verification/tangent_seed_reference.py','verification/load_reference.py','verification/rounding_reference.py','tools/check_f2xm1_seed_pair.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    rtl=[out/'source'/f for f in sources[:7]];bench=out/'source'/sources[7]
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator');steps={};fixtures={};checks=0
    def run(name,cmd):
        r=subprocess.run([str(v) for v in cmd],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in cmd],exit_code=r.returncode,log_sha256=sha(log))
    for mode in [0,1]:
        for chain in [0,1]:
            vectors=[]
            for v,arg in chain_order if chain else pair_order:
                pred=model.chain(v,arg,bool(mode)) if chain else model.evaluate(v,arg,bool(mode))
                if chain:
                    value=0
                    for key,width in [('numerator_lower',87),('numerator_upper',87),('denominator_lower',67),('denominator_upper',67)]:value=(value<<width)|pred[key]
                    request=(v<<16)|(arg<<12)
                else:
                    value=0
                    for key,width in [('data',80),('numerator',69),('denominator_lower',67),('denominator_upper',67),('decisions',16)]:value=(value<<width)|pred[key]
                    request=(v<<16)|arg
                vectors.append((request<<317)|(value<<9)|(pred['unsupported']<<8)|pred['cycles'])
            fixture=out/f'fixture-{mode}-{chain}.hex';fixture.write_text(''.join(f'{v:0101x}\n' for v in vectors),encoding='ascii',newline='\n')
            fixtures[(mode,chain)]=(fixture,len(vectors));label=f'mode{mode}-chain{chain}'
            top='palim8087_f2xm1_reciprocal_words' if chain else 'palim8087_f2xm1_seed_pair'
            files=rtl if chain else [rtl[0],rtl[2],rtl[5],rtl[6]]
            r,steps[label+'-lint']=run(label+'-lint',[lint,'--lint-only','-Wall','--top-module',top,f'-GEXPERIMENTAL_QUADRATIC32={mode}',*files]);assert r.returncode==0,r.stderr.decode(errors='replace')
            opts=['-g2012','-s','f2xm1_seed_pair_tb','-P',f'f2xm1_seed_pair_tb.TEST_CHAIN={chain}','-P',f'f2xm1_seed_pair_tb.QUADRATIC32={mode}']
            r,steps[label+'-compile']=run(label+'-compile',[compiler,*opts,'-o',out/(label+'.vvp'),*files,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
            r,steps[label+'-simulate']=run(label+'-simulate',[runtime,out/(label+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors))])
            match=re.search(rb'PASS seed pair/chain: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace');checks+=int(match[1])
    faults={
        'wrong-A':(0,0,0,"67'h5c551d94ae0bf85de","67'h5c551d94ae0bf85df"),
        'lost-borrow':(0,0,0,"+{66'd0,borrow}","+67'd0"),
        'lost-endpoint':(0,0,0,"combined+{67'd0,square}","combined"),
        'wrong-small-limit':(0,0,0,'transferred[78:64]<=16317','transferred[78:64]<=16318'),
        'lost-quadratic32':(0,1,0,'EXPERIMENTAL_QUADRATIC32 && !EXPERIMENTAL_SHORT_MULTIPLY34 ?','1\'b0 ?'),
        'live-square-input':(0,0,0,'multiply_a=state==SQUARE_START ? square_operand :','multiply_a=state==SQUARE_START ? request_value[63:0] :'),
        'pair-paused-progress':(0,0,0,'else if(working && step_enable)','else if(working)'),
        'pair-uncanceled-child':(0,0,0,'.clk(clk),.initialize(initialize),.step_enable(step_enable),\n        .request_valid(multiply_start)', '.clk(clk),.initialize(initialize && !working),.step_enable(step_enable),\n        .request_valid(multiply_start)'),
        'lost-reduction-mask':(1,0,1,'decisions<=red_decisions','decisions<=0'),
        'wrong-upper-denominator':(1,0,1,'.request_denominator(response_denominator_upper)', '.request_denominator(response_denominator_lower)'),
        'chain-paused-progress':(1,0,1,'else if(working && step_enable)','else if(working)'),
        'chain-live-first':(1,0,1,'.request_first_index(first)', '.request_first_index(request_first_index)'),
        'chain-uncanceled-pair':(1,0,1,'.clk(clk),.initialize(initialize),.step_enable(step_enable),\n        .request_valid(state==PAIR_START)', '.clk(clk),.initialize(initialize && !working),.step_enable(step_enable),\n        .request_valid(state==PAIR_START)'),
    };killed={}
    for name,(index,mode,chain,old,new) in faults.items():
        text=rtl[index].read_text();assert text.count(old)==1,(name,text.count(old))
        f=out/(name+'.sv');f.write_text(text.replace(old,new),encoding='utf-8',newline='\n');files=rtl.copy();files[index]=f
        if not chain:files=[files[0],files[2],files[5],files[6]]
        opts=['-g2012','-s','f2xm1_seed_pair_tb','-P',f'f2xm1_seed_pair_tb.TEST_CHAIN={chain}','-P',f'f2xm1_seed_pair_tb.QUADRATIC32={mode}']
        r,_=run(name+'-compile',[compiler,*opts,'-o',out/(name+'.vvp'),*files,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        fixture,count=fixtures[(mode,chain)]
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(count)])
        assert r.returncode!=0 and b'FATAL' in r.stdout,name;killed[name]=meta
        if 'uncanceled' in name:assert b'recovery timeout' in r.stdout,name
    result=dict(schema='palim8087-f2xm1-seed-pair-and-words-v1',passed=True,RTL_checks=checks,
        pair_vectors_per_profile=len(pair_order),chain_vectors_per_profile=len(chain_order),profiles=2,
        recorded_input_couplings=coupled,pair_cancel_points=159,chain_cancel_points=197,detected_faults=killed,steps=steps,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        input_receipts_sha256={str(f):sha(f) for f in paths},tools_sha256={f.name:sha(f) for f in [compiler,runtime,lint]},
        fixtures_sha256={f.name:sha(f) for f,_ in fixtures.values()},native_capture=False,original_controls_qualified=False,
        instruction_F2XM1_enabled=False,original_instruction_timing=False,quadratic32_numerical_profile_rejected=True,
        qualification='Complete explicit reducer/transfer/N-D/inverse-word pipeline with two coefficient endpoints. Both control modes are laboratory contracts; floor32 is independently rejected. No final quotient, ISA, native flags/PC, original timing or physically identified constants.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','RTL_checks','pair_vectors_per_profile','chain_vectors_per_profile','recorded_input_couplings']}))


if __name__=='__main__':main()
