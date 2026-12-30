# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify an interval reconstruction instrument, including deliberate RTL faults."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import cordic_inverse_interval_reference as model

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    exe='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+exe)).resolve();runtime=compiler.with_name('vvp'+exe)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_cordic_inverse_interval.sv','sim/cordic_inverse_interval_tb.sv',
        'tools/check_cordic_inverse_interval.py','verification/cordic_inverse_interval_reference.py',
        'verification/tangent_frontend_reference.py','verification/cordic_reduce_reference.py',
        'verification/tangent_seed_reference.py','verification/tangent_reference.py','verification/constant_reference.py',
        'verification/rounding_reference.py','verification/load_reference.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    rows=list(model.cases());fixture=out/'vectors.hex'
    fixture.write_bytes(''.join(f'{v:0390x}\n' for v in rows).encode('ascii'))
    cert=out/'certificate.json';cert.write_text(json.dumps(model.certificate(),indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    rtl=out/'source'/sources[0];tb=out/'source'/sources[1]
    result=dict(schema='palim8087-cordic-inverse-interval-v1',passed=False,vectors=len(rows),
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in (compiler,runtime)},vector_sha256=sha(fixture),
        certificate_sha256=sha(cert),original_chip_profile=False,architectural_FPTAN=False,
        production_datapath=False,original_instruction_timing=False,board_tested=False,steps=[])
    def run(name,src):
        binary=out/(name+'.vvp');compile_cmd=[str(compiler),'-g2012','-Wall','-s','cordic_inverse_interval_tb','-o',str(binary),str(src),str(tb)]
        comp=subprocess.run(compile_cmd,capture_output=True,env=env,timeout=60)
        (out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        cmd=[str(runtime),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))]
        sim=subprocess.run(cmd,capture_output=True,env=env,timeout=300)
        log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS cordic inverse interval: (\d+) checks',sim.stdout)
        return dict(name=name,exit_code=sim.returncode,checks=int(match[1]) if match else 0,
            passed=bool(match) and sim.returncode==0,log_sha256=sha(log),command=cmd,compile_command=compile_cmd)
    baseline=run('baseline',rtl);result['steps'].append(baseline)
    assert baseline['passed'],'baseline failed'
    text=rtl.read_text(encoding='utf-8')
    mutations={
        'reverse_decisions':("decisions[4'(4'd15-index)]","decisions[index]"),
        'wrong_x_sign':('})-ceil_shift(response_y_upper,index)','})+ceil_shift(response_y_upper,index)'),
        'lower_uses_lower_y':('ceil_shift(response_y_upper,index)','ceil_shift(response_y_lower,index)'),
        'upper_rounds_down':('ceil_shift(response_x_upper,index)','floor_shift(response_x_upper,index)'),
        'logical_negative_shift':('}) >>> distance','}) >> distance'),
        'floor_used_for_ceil':('ceil_shift=-((-wide) >>> distance)','ceil_shift=wide >>> distance'),
        'overflow_ignored':('if(overflowed)begin','if(1\'b0)begin'),
        'invalid_interval_admitted':('wire invalid_request=request_x_lower>request_x_upper || request_y_lower>request_y_upper','wire invalid_request=1\'b0'),
        'updates_while_paused':('else if(active && step_enable)','else if(active)'),
        'init_ignored':('if(initialize)begin active<=0;pending<=0;end','if(1\'b0)begin active<=0;pending<=0;end'),
    }
    for name,(old,new) in mutations.items():
        assert text.count(old)==1,(name,text.count(old))
        mutant=out/(name+'.sv');mutant.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        observation=run(name,mutant);observation['killed']=observation['exit_code']!=0 and not observation['passed']
        result['steps'].append(observation)
    result['checks']=baseline['checks'];result['mutants_killed']=sum(s.get('killed',False) for s in result['steps'])
    result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','vectors','checks','mutants_killed']}))
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
