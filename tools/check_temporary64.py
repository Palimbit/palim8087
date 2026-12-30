# SPDX-License-Identifier: GPL-3.0-or-later
"""Check explicit-RC data-only temporary writes using open rational intervals."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from temporary64_reference import cases_and_certificate

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build'):p.error('output must be below build')
    suffix='.exe' if os.name=='nt' else '';compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file();out.mkdir(parents=True,exist_ok=False)
    sources=['rtl/palim8087_temporary64.sv','rtl/palim8087_transcendental_pack.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/temporary64_tb.sv',
        'verification/temporary64_reference.py','verification/grs_shift_reference.py','verification/rounding_reference.py',
        'verification/transcendental_pack_reference.py','tools/check_temporary64.py']
    for s in sources:
        target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/s,target)
    rows,certificate=cases_and_certificate();assert 0<len(rows)<=20000
    fixture=out/'vectors.hex';fixture.write_bytes(''.join(f'{v:062x}\n' for v in rows).encode('ascii'))
    cert=out/'certificate.json';cert.write_text(json.dumps(certificate,indent=2)+'\n',encoding='utf-8',newline='\n')
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=dict(schema='palim8087-temporary64-v1',passed=False,vectors=len(rows),
        sources_sha256={s:sha(out/'source'/s) for s in sources},
        source_git_lf_sha256={s:hashlib.sha256((out/'source'/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        tools_sha256={t.name:sha(t) for t in [compiler,runtime]},vector_sha256=sha(fixture),certificate_sha256=sha(cert),
        original_chip_profile=False,architectural_FPTAN=False,original_instruction_timing=False,numeric_flags=False,board_tested=False,steps=[])
    def run(name,source):
        binary=out/(name+'.vvp');files=[source,*[out/'source'/s for s in sources[1:4]]]
        cmd=[str(compiler),'-g2012','-Wall','-s','temporary64_tb','-o',str(binary),*[str(s) for s in files]]
        comp=subprocess.run(cmd,capture_output=True,env=env,timeout=60);(out/(name+'-compile.log')).write_bytes(comp.stdout+comp.stderr)
        if comp.returncode:raise RuntimeError('compile failed: '+name)
        sim_cmd=[str(runtime),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))]
        sim=subprocess.run(sim_cmd,capture_output=True,env=env,timeout=300);log=out/(name+'.log');log.write_bytes(sim.stdout+sim.stderr)
        match=re.search(rb'PASS temporary64: (\d+) checks',sim.stdout)
        return dict(name=name,exit_code=sim.returncode,passed=bool(match) and sim.returncode==0,checks=int(match[1]) if match else 0,
            log_sha256=sha(log),command=sim_cmd,compile_command=cmd)
    rtl=out/'source'/sources[0];baseline=run('baseline',rtl);result['steps'].append(baseline);assert baseline['passed'],'baseline failed'
    original=rtl.read_text(encoding='utf-8')
    mutations=[
        ('closed_tails','open_interval<=tail_a || tail_b','open_interval<=0',1),
        ('ignore_open_ties','open_interval && tie','1\'b0',1),
        ('ignore_successor','if(!upper && magnitude_mode==2)','if(1\'b0)',1),
        ('ignore_predecessor','if(upper && magnitude_mode==1)','if(1\'b0)',1),
        ('wrong_negative_rounding','rounding==1 && bounds_negative','rounding==1 && !bounds_negative',1),
        ('wrong_predecessor_binade',"packed_data[78:64]-15'd1","packed_data[78:64]+15'd1",1),
        ('lost_upper_tail','pa+pb+(tail_a ? 71\'sd2 : 71\'sd0)+(tail_b ? 71\'sd2 : 71\'sd0)','pa+pb+(tail_a ? 71\'sd2 : 71\'sd0)',1),
        ('lost_subtract_borrow','pa-pb-(tail_b ? 71\'sd2 : 71\'sd0)','pa-pb',1),
        ('wrong_literal_anchor',"packing_exponent-19'sd1","packing_exponent+19'sd1",1),
        ('zero_range_guard','endpoint!=0 && (packing_exponent','(packing_exponent',1),
        ('paused_child_drain','state==PACK_WAIT && step_enable','state==PACK_WAIT',1),
        ('parent_while_paused','else if(working && step_enable)','else if(working)',1),
        ('lost_child_reset','.initialize(initialize)','.initialize(1\'b0)',1),
    ]
    for name,old,new,count in mutations:
        assert original.count(old)==count,(name,original.count(old))
        target=out/(name+'.sv');target.write_text(original.replace(old,new),encoding='utf-8',newline='\n')
        step=run(name,target);step['killed']=step['exit_code']!=0 and not step['passed'];result['steps'].append(step)
    result['checks']=baseline['checks'];result['mutants_killed']=sum(s.get('killed',False) for s in result['steps']);result['passed']=result['mutants_killed']==len(mutations)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ['passed','vectors','checks','mutants_killed']}));return 0 if result['passed'] else 1
if __name__=='__main__':raise SystemExit(main())
