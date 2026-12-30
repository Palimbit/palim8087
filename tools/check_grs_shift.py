# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the serial transfer using exact tail witnesses and deliberate faults."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from grs_shift_reference import cases_and_certificate
from grs_transfer_reference import cases_and_certificate as composed_cases

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/palim8087_grs_shift.sv','sim/grs_shift_tb.sv','verification/grs_shift_reference.py','tools/check_grs_shift.py',
        'rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/grs_transfer_tb.sv',
        'verification/grs_transfer_reference.py','verification/transcendental_pack_reference.py','verification/rounding_reference.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    rows,certificate=cases_and_certificate();assert 0<len(rows)<=100000
    fixture=out/'vectors.hex';fixture.write_bytes(''.join(f'{v:039x}\n' for v in rows).encode('ascii'))
    cert=out/'certificate.json';cert.write_text(json.dumps(certificate,indent=2)+'\n',encoding='utf-8',newline='\n')
    composed,composition_certificate=composed_cases();assert 0<len(composed)<=150000
    composition_fixture=out/'composition.hex';composition_fixture.write_bytes(''.join(f'{v:067x}\n' for v in composed).encode('ascii'))
    composition_cert=out/'composition-certificate.json'
    composition_cert.write_text(json.dumps(composition_certificate,indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    rtl=out/'source'/sources[0];tb=out/'source'/sources[1]
    result=dict(schema='palim8087-grs-shift-v1',passed=False,vectors=len(rows),
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in (compiler,runtime)},vector_sha256=sha(fixture),certificate_sha256=sha(cert),
        composed_vectors=len(composed),composition_sha256=sha(composition_fixture),composition_certificate_sha256=sha(composition_cert),
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,board_tested=False,steps=[])
    def run(name,source):
        binary=out/(name+'.vvp');cmd=[str(compiler),'-g2012','-Wall','-s','grs_shift_tb','-o',str(binary),str(source),str(tb)]
        comp=subprocess.run(cmd,capture_output=True,env=env,timeout=60);(out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        sim_cmd=[str(runtime),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))]
        sim=subprocess.run(sim_cmd,capture_output=True,env=env,timeout=300);log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS grs shift: (\d+) checks',sim.stdout)
        return dict(name=name,exit_code=sim.returncode,checks=int(match[1]) if match else 0,passed=bool(match) and sim.returncode==0,
            log_sha256=sha(log),command=sim_cmd,compile_command=cmd)
    baseline=run('baseline',rtl);result['steps'].append(baseline);assert baseline['passed'],'baseline failed'
    composition_binary=out/'composition.vvp'
    composition_compile=[str(compiler),'-g2012','-Wall','-s','grs_transfer_tb','-o',str(composition_binary),
        *[str(out/'source'/s) for s in sources if s.endswith('.sv')]]
    comp=subprocess.run(composition_compile,capture_output=True,env=env,timeout=60)
    (out/'composition-compile.log').write_bytes(comp.stdout+comp.stderr);assert comp.returncode==0,'composition compile'
    composition_command=[str(runtime),str(composition_binary),'+vectors='+str(composition_fixture),'+count='+str(len(composed))]
    comp=subprocess.run(composition_command,capture_output=True,env=env,timeout=300)
    composition_log=out/'composition.log';composition_log.write_bytes(comp.stdout+comp.stderr)
    match=re.search(rb'PASS grs transfer: (\d+) checks',comp.stdout)
    result['steps'].append(dict(name='composition',exit_code=comp.returncode,passed=bool(match) and comp.returncode==0,
        checks=int(match[1]) if match else 0,log_sha256=sha(composition_log),command=composition_command,compile_command=composition_compile))
    assert result['steps'][-1]['passed'],'composition failed'
    original=rtl.read_text(encoding='utf-8')
    mutations={
        'sticky_erased':('response_word[1]|response_word[0]','response_word[1]'),
        'round_bit_erased':('response_word[1]|response_word[0]','response_word[0]'),
        'sticky_treated_as_finite':('wire ambiguous=request_left && request_distance!=0 && request_word[0]','wire ambiguous=1\'b0'),
        'zero_distance_rejected':('request_distance!=0 && request_word[0]','request_word[0]'),
        'right_saturates_early':("request_distance>67 ? 7'd67","request_distance>66 ? 7'd66"),
        'distance_truncated':("(request_distance>67 ? 7'd67 : request_distance[6:0])","request_distance[6:0]"),
        'left_overflow_ignored':('if(response_word[67])','if(1\'b0)'),
        'updates_during_pause':('else if(active && step_enable)','else if(active)'),
        'latched_direction_ignored':('if(left)begin','if(request_left)begin'),
        'held_reply_erased':('if(pending && response_ready)pending<=0','if(pending)pending<=0'),
        'cancel_ignored':('if(initialize)begin active<=0;pending<=0;end','if(1\'b0)begin active<=0;pending<=0;end'),
    }
    for name,(old,new) in mutations.items():
        assert original.count(old)==1,(name,original.count(old))
        target=out/(name+'.sv');target.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
        observation=run(name,target);observation['killed']=observation['exit_code']!=0 and not observation['passed'];result['steps'].append(observation)
    result['checks']=sum(s['checks'] for s in result['steps'] if s['name'] in ['baseline','composition'])
    result['mutants_killed']=sum(s.get('killed',False) for s in result['steps'])
    result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','vectors','checks','mutants_killed']}))
    return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
