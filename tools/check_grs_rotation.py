# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify common-scale GRS arithmetic and one composed inverse rotation."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import grs_add_reference as addition
import cordic_rotate_step_reference as rotation
import cordic_inverse_grs_reference as inverse

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be a new folder below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv','rtl/experimental/palim8087_cordic_rotate_step.sv',
        'rtl/experimental/palim8087_cordic_inverse_grs.sv','sim/cordic_inverse_grs_tb.sv','verification/cordic_inverse_grs_reference.py',
        'sim/grs_add_tb.sv','sim/cordic_rotate_step_tb.sv','verification/grs_add_reference.py',
        'verification/cordic_rotate_step_reference.py','verification/grs_shift_reference.py',
        'verification/tangent_frontend_reference.py','verification/cordic_reduce_reference.py','verification/tangent_seed_reference.py',
        'verification/tangent_reference.py','verification/constant_reference.py','verification/load_reference.py',
        'verification/rounding_reference.py','tools/check_grs_rotation.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    add=list(addition.cases());rotate,cert=rotation.cases_and_certificate();assert 0<len(add)<=20000 and 0<len(rotate)<=20000
    chain,chain_cert=inverse.cases_and_certificate();assert 0<len(chain)<=100000
    fixtures={};counts={}
    for kind,rows,width in [('add',add,53),('rotate',rotate,90),('inverse',chain,94)]:
        fixture=out/(kind+'.hex');fixture.write_bytes(''.join(f'{v:0{width}x}\n' for v in rows).encode('ascii'));fixtures[kind]=fixture;counts[kind]=len(rows)
    certificate=out/'certificate.json';certificate.write_text(json.dumps(cert,indent=2)+'\n',encoding='utf-8',newline='\n')
    chain_certificate=out/'inverse-certificate.json';chain_certificate.write_text(json.dumps(chain_cert,indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=dict(schema='palim8087-grs-rotation-v1',passed=False,counts=counts,
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in [compiler,runtime]},vector_sha256={k:sha(v) for k,v in fixtures.items()},
        certificate_sha256=sha(certificate),inverse_certificate_sha256=sha(chain_certificate),
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,board_tested=False,steps=[])
    def run(name,kind,override=None):
        files=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if override:
            old,new=override;files=[new if s==out/'source'/old else s for s in files]
        top={'add':'grs_add_tb','rotate':'cordic_rotate_step_tb','inverse':'cordic_inverse_grs_tb'}[kind];binary=out/(name+'.vvp')
        cmd=[str(compiler),'-g2012','-Wall','-s',top,'-o',str(binary),*[str(s) for s in files],str(out/'source/sim'/(top+'.sv'))]
        comp=subprocess.run(cmd,capture_output=True,env=env,timeout=60);(out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        cmd_sim=[str(runtime),str(binary),'+vectors='+str(fixtures[kind]),'+count='+str(counts[kind])]
        sim=subprocess.run(cmd_sim,capture_output=True,env=env,timeout=300);log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS (?:grs add|cordic rotate step|cordic inverse grs): (\d+) checks',sim.stdout)
        return dict(name=name,kind=kind,exit_code=sim.returncode,passed=bool(match) and sim.returncode==0,
            checks=int(match[1]) if match else 0,log_sha256=sha(log),command=cmd_sim,compile_command=cmd)
    for kind in ['add','rotate','inverse']:
        step=run('baseline-'+kind,kind);result['steps'].append(step);assert step['passed'],kind+' baseline failed'
    mutations=[
        ('both_tails_admitted','add','wire rejected=request_a[0] && request_b[0]','wire rejected=1\'b0',1),
        ('zero_prefix_sign','add','sum[69] || (sum==0 && subtract && tail_b)','sum[69]',1),
        ('tail_borrow_ignored','add',"70'd2","70'd0",2),
        ('absolute_ignored','add','if(sum[69])begin','if(1\'b0)begin',1),
        ('overflow_ignored','add','if(|sum[69:68])','if(1\'b0)',1),
        ('live_subtract','add','wire needs_borrow=subtract &&','wire needs_borrow=request_subtract &&',1),
        ('arithmetic_while_paused','add','else if(working && step_enable)','else if(working)',1),
        ('new_x_used_for_y','rotate','? original_x : original_y','? (phase==3 ? response_x : original_x) : original_y',1),
        ('wrong_operation','rotate','.request_subtract(phase==1)','.request_subtract(phase==3)',1),
        ('missing_rotation_distance','rotate','distance1<=capped(x_anchor-ey+index_value)','distance1<=capped(x_anchor-ey)',1),
        ('distance_wrap','rotate',"distance>=20'sd67 ? 8'd67","distance>=20'sd67 ? 8'd0",1),
        ('wrong_x_anchor','rotate','ex>ey-index_value ? ex : ey-index_value','ex>ey+index_value ? ex : ey+index_value',1),
        ('drain_shift_while_paused','rotate','state==SHIFT_WAIT && step_enable','state==SHIFT_WAIT',1),
        ('drain_add_while_paused','rotate','state==ADD_WAIT && step_enable','state==ADD_WAIT',1),
        ('lose_child_reset','rotate','.initialize(initialize)','.initialize(1\'b0)',2),
        ('controller_while_paused','rotate','else if(working && step_enable)','else if(working)',1),
        ('inverse_decision_order','inverse',"decisions[4'(4'd15-index)]",'decisions[index]',1),
        ('inverse_live_input','inverse','.request_x(response_x),.request_y(response_y)','.request_x(request_x),.request_y(request_y)',1),
        ('inverse_negative_admitted','inverse','rotate_bad || rotate_negative','rotate_bad',1),
        ('inverse_paused_drain','inverse','state==WAIT_STEP && step_enable','state==WAIT_STEP',1),
        ('inverse_loses_reset','inverse','.initialize(initialize)','.initialize(1\'b0)',1),
        ('inverse_while_paused','inverse','else if(working && step_enable)','else if(working)',1),
    ]
    for name,kind,old,new,count in mutations:
        source={'add':sources[0],'rotate':sources[2],'inverse':sources[3]}[kind]
        original=(out/'source'/source).read_text(encoding='utf-8');assert original.count(old)==count,(name,original.count(old))
        target=out/(name+'.sv');target.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
        step=run(name,kind,(source,target));step['killed']=step['exit_code']!=0 and not step['passed'];result['steps'].append(step)
    result['checks']=sum(s['checks'] for s in result['steps'] if s['name'].startswith('baseline-'))
    result['mutants_killed']=sum(s.get('killed',False) for s in result['steps']);result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','counts','checks','mutants_killed']}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
