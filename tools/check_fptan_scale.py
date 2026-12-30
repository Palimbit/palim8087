# SPDX-License-Identifier: GPL-3.0-or-later
"""Check a source-derived scale/copy contract, without selecting producer rounding."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from fptan_scale_reference import cases_and_certificate,copy_cases

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(a.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_tangent_finalize.sv','rtl/experimental/palim8087_tangent_copy_exit.sv',
        'rtl/experimental/palim8087_cordic_rotate64_step.sv','rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv',
        'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_grs_add.sv','rtl/palim8087_grs_shift.sv',
        'rtl/experimental/palim8087_tangent_frontend.sv','rtl/experimental/palim8087_cordic_reduce.sv',
        'rtl/experimental/palim8087_tangent_seed.sv','rtl/palim8087_transcendental_product.sv',
        'sim/tangent_finalize_tb.sv','sim/tangent_copy_exit_tb.sv','verification/fptan_scale_reference.py',
        'verification/tangent64_reference.py','verification/temporary64_reference.py','verification/grs_shift_reference.py',
        'verification/grs_add_reference.py','verification/transcendental_pack_reference.py','verification/tangent_frontend_reference.py',
        'verification/cordic_reduce_reference.py','verification/tangent_seed_reference.py','verification/tangent_reference.py',
        'verification/constant_reference.py','verification/load_reference.py','verification/rounding_reference.py','tools/check_fptan_scale.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    final,certificate=cases_and_certificate();copy,copy_certificate=copy_cases()
    assert len(final)<=20000 and len(copy)<=10000
    fixtures={};counts={}
    for kind,rows,width in [('finalize',final,78),('copy',copy,65)]:
        fixture=out/(kind+'.hex');fixture.write_bytes(''.join(f'{v:0{width}x}\n' for v in rows).encode('ascii'));fixtures[kind]=fixture;counts[kind]=len(rows)
    certificate.update(copy_top=copy_certificate)
    cert=out/'certificate.json';cert.write_text(json.dumps(certificate,indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=dict(schema='palim8087-fptan-scale-v1',passed=False,counts=counts,
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in [compiler,runtime]},vector_sha256={k:sha(v) for k,v in fixtures.items()},
        certificate_sha256=sha(cert),source_backed_scale_inference=True,physical_chip_scale_verified=False,
        original_rounding_profile=False,architectural_FPTAN=False,original_instruction_timing=False,board_tested=False,steps=[])
    def run(name,kind,override=None):
        files=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if override:
            original,target=override;files=[target if f==out/'source'/original else f for f in files]
        top='tangent_finalize_tb' if kind=='finalize' else 'tangent_copy_exit_tb';binary=out/(name+'.vvp')
        cmd=[str(compiler),'-g2012','-Wall','-s',top,'-o',str(binary),*[str(f) for f in files],str(out/'source/sim'/(top+'.sv'))]
        comp=subprocess.run(cmd,capture_output=True,env=env,timeout=60);(out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        cmd_sim=[str(runtime),str(binary),'+vectors='+str(fixtures[kind]),'+count='+str(counts[kind])]
        if kind=='copy':cmd_sim+=['+cancel_row='+str(copy_certificate['cancel_row']),'+cancel_cycles='+str(copy_certificate['maximum_service_edges'])]
        sim=subprocess.run(cmd_sim,capture_output=True,env=env,timeout=300);log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS (?:tangent finalize|tangent copy exit): (\d+) checks',sim.stdout)
        return dict(name=name,kind=kind,exit_code=sim.returncode,passed=bool(match) and sim.returncode==0,checks=int(match[1]) if match else 0,
            log_sha256=sha(log),command=cmd_sim,compile_command=cmd)
    for kind in ['finalize','copy']:
        step=run('baseline-'+kind,kind);result['steps'].append(step);assert step['passed'],kind+' failed'
    mutations=[
        ('first_event_ignored','finalize',"{15'd0,first_angle_used}","16'd0",1),
        ('y_overflow_exponent_ignored','finalize',"{15'd0,y_word[67]}","16'd0",1),
        ('wrong_x_scale','finalize',"15'h3fff","15'h4000",1),
        ('wrong_x_left_binade','finalize',"15'h3ffe","15'h3fff",1),
        ('lost_x_normalization','finalize','x_fraction<<1','x_fraction',1),
        ('lost_y_overflow_bit','finalize','y_exponent[14:0],y_word[67:4]','y_exponent[14:0],y_word[66:3]>>1',1),
        ('wrong_y_normal_copy','finalize','y_exponent[14:0],y_word[66:3]','y_exponent[14:0],y_word[67:4]',1),
        ('round_instead_of_copy','finalize',"y_exponent[14:0],y_word[66:3]}","y_exponent[14:0],(y_word[66:3]+{63'd0,y_word[2]})}",1),
        ('zero_input_exponent_admitted','finalize','input_exponent!=0 && ','',1),
        ('infinite_exponent_admitted','finalize',"y_exponent<=16'd32766","y_exponent<=16'd32767",1),
        ('live_input_exponent','finalize',"{1'b0,input_exponent}","{1'b0,request_input_exponent}",1),
        ('invalid_x_admitted','finalize','valid_x && valid_y','valid_y',1),
        ('finalize_while_paused','finalize','else if(active && step_enable)','else if(active)',1),
        ('first_event_wrong_index','copy',"decisions[4'(angle[78:64]-15'd16367)]","decisions[4'(15'd16382-angle[78:64])]",1),
        ('exit_paused_drain','copy','state==EXIT_WAIT && step_enable','state==EXIT_WAIT',1),
        ('exit_input_erased','copy','.request_x_fraction(x[66:3])','.request_x_fraction(64\'d0)',1),
    ]
    for name,kind,old,new,count in mutations:
        source=sources[0] if kind=='finalize' else sources[1];original=(out/'source'/source).read_text(encoding='utf-8');assert original.count(old)==count,(name,original.count(old))
        target=out/(name+'.sv');target.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
        step=run(name,kind,(source,target));step['killed']=step['exit_code']!=0 and not step['passed'];result['steps'].append(step)
    result['checks']=sum(s['checks'] for s in result['steps'] if s['name'].startswith('baseline-'))
    result['mutants_killed']=sum(s.get('killed',False) for s in result['steps']);result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','counts','checks','mutants_killed']}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
