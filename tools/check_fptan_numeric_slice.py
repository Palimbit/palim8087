# SPDX-License-Identifier: GPL-3.0-or-later
"""Opt-in FPTAN instruction integration, recorded software pairs and native policy.

Precision after-commit ordering uses Intel S-19; the returning software handler
observations do not qualify native IRQ/IR or instruction timing.
"""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from load_reference import convert
from build_storage import is_build_output
from check_lint import write_optional_parameter_config
from check_fptan_software_profile_rtl import load_boundary_capture


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','observations','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--tiny-observations',type=Path)
    p.add_argument('--zero-observations',type=Path)
    p.add_argument('--boundary-observations',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    ref=json.loads(a.observations.read_text(encoding='utf-8'));assert ref['checks_passed'] and ref['cases']==384
    observations=list(ref['results']);tiny_sha=None;tiny_cases=0
    if a.tiny_observations:
        extra=json.loads(a.tiny_observations.read_text(encoding='utf-8'));assert extra['checks_passed'] and extra['cases']==1648
        selected=[r for r in extra['results'] if r['exponent'] in [1,16300] and int(r['angle'],16)&((1<<64)-1) in [1<<63,(1<<64)-1]]
        assert len(selected)==192;observations+=selected;tiny_cases=len(selected);tiny_sha=sha(a.tiny_observations)
    zero_sha=None;zero_cases=0
    if a.zero_observations:
        zeros=json.loads(a.zero_observations.read_text(encoding='utf-8'));assert zeros['checks_passed'] and zeros['cases']==192
        observations+=zeros['results'];zero_cases=zeros['cases'];zero_sha=sha(a.zero_observations)
    boundaries=load_boundary_capture(a.boundary_observations) if a.boundary_observations else []
    observations+=boundaries
    rows=[]
    for row in observations:
        flags=int(row['sw'],16)&63;cw=int(row['cw'],16);code=2 if flags&~cw&63 else 0
        for top in range(8):
            value=int(row['angle'],16)
            for part,width in [(cw,16),(int(row['x'],16),80),(int(row['y'],16),80),(top,3),(flags,6),(code,2)]:value=(value<<width)|part
            rows.append(value)
    fixture=out/'frames.hex';fixture.write_text(''.join(f'{v:068x}\n' for v in rows),encoding='ascii',newline='\n')
    # Own existing load-sequencer fixtures from tools/check_numeric.py.
    sequences=[]
    for fmt,opcode,raw in [(0,0xdf00,0),(1,0xdb00,0x80000000),(2,0xdf28,0x7fffffffffffffff),
            (3,0xd900,0x3f800000),(4,0xdd00,0x8000000000000000),(3,0xd900,1),
            (4,0xdd00,0x000fffffffffffff),(2,0xdf28,0x8000000000000000)]:
        payload,tag,flags,unsupported,_=convert(fmt,raw);assert not unsupported
        sequences.append(((((opcode<<64)|raw)<<80|payload)<<8)|(tag<<6)|flags)
    sequence_file=out/'load-sequences.hex';sequence_file.write_text(''.join(f'{v:048x}\n' for v in sequences),encoding='ascii',newline='\n')
    sources=[v.relative_to(ROOT).as_posix() for v in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['rtl/experimental/palim8087_fptan_software_profile.sv','rtl/experimental/palim8087_numeric_fptan_slice.sv',
        'sim/fptan_numeric_slice_tb.sv','sim/tangent_stack_tb.sv','sim/numeric_slice_tb.sv','tools/check_fptan_numeric_slice.py',
        'verification/load_reference.py','tools/check_numeric.py','tools/check_lint.py','tools/check_fptan_software_profile_rtl.py','tools/probe_fptan_boundaries.py','tools/build_storage.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    rtl=[out/'source'/f for f in sources if f.startswith('rtl/')];core=out/'source/rtl/palim8087_numeric_slice.sv';bench=out/'source/sim/fptan_numeric_slice_tb.sv'
    def run(name,command):
        result=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(result.stdout+result.stderr)
        return result,dict(command=[str(v) for v in command],exit_code=result.returncode,log_sha256=sha(log))
    steps={}
    lint_config=write_optional_parameter_config(out)
    r,steps['lint-enabled']=run('lint-enabled',[lint,'--lint-only','-Wall','--top-module','palim8087_numeric_fptan_slice',lint_config,*rtl]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','fptan_numeric_slice_tb','-o',out/'slice.vvp',*rtl,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['simulate']=run('simulate',[runtime,out/'slice.vvp','+vectors='+str(fixture),'+count='+str(len(rows))])
    match=re.search(rb'PASS FPTAN numeric slice: (\d+) checks',r.stdout);assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    rtl_checks=int(match[1]);print(json.dumps(dict(experimental_vectors=len(rows),experimental_checks=rtl_checks)),flush=True)
    for top in ['tangent_stack_tb','numeric_slice_tb']:
        r,steps[top+'-compile']=run(top+'-compile',[compiler,'-g2012','-Wall','-s',top,'-o',out/(top+'.vvp'),*rtl,out/'source/sim'/(top+'.sv')]);assert r.returncode==0,r.stderr.decode(errors='replace')
        arguments=['+sequences='+str(sequence_file)] if top=='numeric_slice_tb' else []
        r,steps[top]=run(top,[runtime,out/(top+'.vvp'),*arguments]);assert r.returncode==0 and b'PASS' in r.stdout,r.stdout.decode(errors='replace')
        print(json.dumps(dict(default_regression=top,passed=True)),flush=True)
    text=core.read_text(encoding='utf-8')
    faults={
        'early-precision':('state==METADATA && !(tangent_kind && exchange_more) ? completion_exceptions','state==METADATA ? completion_exceptions'),
        'wrong-Y-payload':('transfer_data<=tangent_y;','transfer_data<=operand_a;'),
        'wrong-pushed-slot':("destination<=tangent_kind ? original_top-3'd1 : original_top;","destination<=tangent_kind ? original_top+3'd1 : original_top;"),
        'ignore-unmasked-P':("operand_a[78:0]!=0 && !saved_masks[5] ? 2'd2 : 2'd0","1'b0 ? 2'd2 : 2'd0"),
        'precision-on-zero':("completion_exceptions<=operand_a[78:0]==0 ? 6'd0 : 6'd32;","completion_exceptions<=6'd32;"),
        'uncanceled-child':('.clk(clk),.initialize(initialize || cancel_load),.step_enable(step_enable),\n            .request_valid(state==TANGENT_START', '.clk(clk),.initialize(initialize),.step_enable(step_enable),\n            .request_valid(state==TANGENT_START'),
    }
    if zero_cases:faults['negative-zero-P']=("completion_exceptions<=operand_a[78:0]==0 ? 6'd0 : 6'd32;","completion_exceptions<=operand_a==0 ? 6'd0 : 6'd32;")
    killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==1,(name,text.count(old));mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','fptan_numeric_slice_tb','-o',out/(name+'.vvp'),mutated,*[v for v in rtl if v!=core],bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and any(v in r.stdout for v in [b'P only after both',b'all physical payloads',b'pair tags',b'stable held completion',b'completion',b'response timeout']),name
        killed[name]=meta
    receipt=dict(schema='palim8087-fptan-numeric-slice-v1',passed=True,observations_sha256=sha(a.observations),experimental_vectors=len(rows),RTL_checks=rtl_checks,steps=steps,detected_faults=killed,
        selected_tiny_observations=tiny_cases,tiny_observations_sha256=tiny_sha,
        zero_observations=zero_cases,zero_observations_sha256=zero_sha,
        boundary_observations=len(boundaries),
        boundary_observations_sha256=sha(a.boundary_observations) if a.boundary_observations else None,
        optional_parameters_sha256=sha(lint_config),
        fixture_sha256=sha(fixture),source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},experimental_numeric_FPTAN=True,default_numeric_FPTAN_enabled=False,
        native_capture=False,original_instruction_timing=False,physical_control_profile_qualified=False,
        limitation='Opt-in normalized instruction laboratory only. Defined positive-normal/+0 numeric profile, P after full pair commit, canonical source tags, existing qualified I stack paths; other domains remain unsupported.')
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,vectors=len(rows),checks=rtl_checks,faults=len(killed),production_default_enabled=False)))


if __name__=='__main__':main()
