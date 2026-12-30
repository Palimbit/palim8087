# SPDX-License-Identifier: GPL-3.0-or-later
"""Check explicit temporary64 profiles from angle input to both coordinates."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from tangent64_reference import cases_and_certificate

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_tangent64.sv','rtl/experimental/palim8087_cordic_rotate64_step.sv',
        'rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv',
        'rtl/experimental/palim8087_tangent_frontend.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv','sim/tangent64_tb.sv',
        'verification/tangent64_reference.py','verification/temporary64_reference.py','verification/grs_shift_reference.py','verification/grs_add_reference.py',
        'verification/transcendental_pack_reference.py','verification/tangent_frontend_reference.py','verification/cordic_reduce_reference.py',
        'verification/tangent_seed_reference.py','verification/tangent_reference.py','verification/constant_reference.py','verification/load_reference.py',
        'verification/rounding_reference.py','tools/check_tangent64.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    rows,certificate=cases_and_certificate();assert 0<len(rows)<=10000
    fixture=out/'vectors.hex';fixture.write_bytes(''.join(f'{v:065x}\n' for v in rows).encode('ascii'))
    cert=out/'certificate.json';cert.write_text(json.dumps(certificate,indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=dict(schema='palim8087-tangent64-v1',passed=False,vectors=len(rows),
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in [compiler,runtime]},vector_sha256=sha(fixture),certificate_sha256=sha(cert),
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,numeric_flags=False,board_tested=False,steps=[])
    def run(name,override=None):
        files=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if override:
            original,target=override;files=[target if f==out/'source'/original else f for f in files]
        binary=out/(name+'.vvp');cmd=[str(compiler),'-g2012','-Wall','-s','tangent64_tb','-o',str(binary),*[str(s) for s in files],str(out/'source/sim/tangent64_tb.sv')]
        comp=subprocess.run(cmd,capture_output=True,env=env,timeout=60);(out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        sim_cmd=[str(runtime),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows)),
            '+cancel_row='+str(certificate['cancel_row']),'+cancel_cycles='+str(certificate['maximum_service_edges'])]
        sim=subprocess.run(sim_cmd,capture_output=True,env=env,timeout=300);log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS tangent64: (\d+) checks',sim.stdout)
        return dict(name=name,exit_code=sim.returncode,passed=bool(match) and sim.returncode==0,checks=int(match[1]) if match else 0,
            log_sha256=sha(log),command=sim_cmd,compile_command=cmd)
    baseline=run('baseline');result['steps'].append(baseline);assert baseline['passed'],'baseline failed'
    mutations=[
        ('force_nearest',0,'rounding<=request_rounding','rounding<=0',1),
        ('skip_rotations',0,'if(decisions==0)','if(1\'b1)',1),
        ('reverse_decisions',0,"decisions[4'(4'd15-index)]",'decisions[index]',1),
        ('initial_x_not_stored',0,"x<={1'b0,temp_data[63:0],3'd0}",'x<=front_x',1),
        ('top_front_paused_drain',0,'state==FRONT_WAIT && step_enable','state==FRONT_WAIT',1),
        ('top_temp_paused_drain',0,'state==TEMP_WAIT && step_enable','state==TEMP_WAIT',1),
        ('top_rotate_paused_drain',0,'state==ROTATE_WAIT && step_enable','state==ROTATE_WAIT',1),
        ('top_loses_child_reset',0,'.initialize(initialize)','.initialize(1\'b0)',3),
        ('new_x_used_for_y',1,'? original_x : original_y','? (phase==3 ? response_x : original_x) : original_y',1),
        ('rotated_x_not_stored',1,"response_x<={1'b0,temp_data[63:0],3'd0}",'response_x<=first_operand',1),
        ('wrong_y_operation',1,".request_subtract(1'b0)",".request_subtract(1'b1)",1),
        ('rotate_temp_paused_drain',1,'state==ADD_WAIT && phase==1 && step_enable','state==ADD_WAIT && phase==1',1),
    ]
    for name,source_index,old,new,count in mutations:
        source=sources[source_index];original=(out/'source'/source).read_text(encoding='utf-8');assert original.count(old)==count,(name,original.count(old))
        target=out/(name+'.sv');target.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
        step=run(name,(source,target));step['killed']=step['exit_code']!=0 and not step['passed'];result['steps'].append(step)
    result['checks']=baseline['checks'];result['mutants_killed']=sum(s.get('killed',False) for s in result['steps']);result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','vectors','checks','mutants_killed']}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
