# SPDX-License-Identifier: GPL-3.0-or-later
"""Abort the shared first rotation before architectural retirement, in all states."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import sha

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('fixture','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--d14',action='store_true')
    p.add_argument('--vectoring',action='store_true')
    p.add_argument('--reduced-pc',type=int,choices=(0,2))
    p.add_argument('--no-rotation',choices=('pc24','pc53-long','pc53-short','equal'))
    p.add_argument('--reduced-u',choices=('masked','unmasked'))
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    out.mkdir(parents=True)
    bench=ROOT/'sim/round_c1_tb.sv';source=bench.read_text()
    start=source.index('        // First corpus row is an increment witness;')
    end=source.index('        $display("PASS rounding C1:',start)
    block='''        // Start FNINIT after a disabled-service pause in each producer state.
        {image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[0];
        for(i=1;i<=15;i=i+1)begin
            restore();seed_c1=image[25];expected_c1=ENABLED && qualified ? want_c1 : seed_c1;
            monitor=1;seen=0;start(op,0);
            limit=0;while(!(dut.state==dut.ARITH_WAIT && dut.pc64_general.producer.state==4'(i)) && limit<1000)begin tick();limit=limit+1;end
            check(limit<1000 && !seen && status_word[9]==seed_c1 && !response_valid,"FNINIT witness before retirement");
            check(!dut.arithmetic_valid && !dut.fpatan_common_valid,"no redundant divider or producer response");
            step_enable=0;
            repeat(5)begin tick();check(dut.state==dut.ARITH_WAIT && dut.pc64_general.producer.state==4'(i) &&
                !dut.arithmetic_valid && !dut.fpatan_common_valid && !seen && status_word[9]==seed_c1 && !response_valid,
                "producer held while disabled");end
            step_enable=1;monitor=0;start(16'hdbe3,0);wait_response();check(response_code==0,"FNINIT cancels");drain();
            repeat(100)begin tick();check(status_word[9]==0 && !response_valid && !busy && tag_word==16'hffff,
                "no stale C1 or retirement after cancellation");end
            exercise();
        end
'''
    if a.reduced_u:
        states=(13,24,26,27) if a.reduced_u=='masked' else (13,24,27)
        guard=' || '.join(f'i=={n}' for n in states)
        block=block.replace('i<=15;i=i+1)begin',f'i<=27;i=i+1)if({guard})begin').replace("4'(i)","5'(i)")
    elif a.no_rotation:
        states=(25,) if a.no_rotation=='equal' else (13,23,24) if a.no_rotation!='pc53-long' else (1,2,3,4,5,6,7,13,23,24)
        guard=' || '.join(f'i=={n}' for n in states)
        block=block.replace('i<=15;i=i+1)begin',f'i<=25;i=i+1)if({guard})begin').replace("4'(i)","5'(i)")
    elif a.reduced_pc is not None:
        states=(10,13,17,18,19,20,21,22,23) if a.reduced_pc==0 else (1,2,3,4,5,6,7,10,13,17,18,19,20,21,22,23)
        guard=' || '.join(f'i=={n}' for n in states)
        block=block.replace('i<=15;i=i+1)begin',f'i<=23;i=i+1)if({guard})begin').replace("4'(i)","5'(i)")
    elif a.vectoring:block=block.replace('i<=15;i=i+1)begin','i<=22;i=i+1)if(i!=11 && i!=12 && i!=15 && i!=16)begin').replace("4'(i)","5'(i)")
    elif a.d14:block=block.replace('i<=15','i<=16').replace("4'(i)","5'(i)")
    driver=out/'driver.sv';driver.write_text(source[:start]+block+source[end:],encoding='ascii',newline='\n')
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']
    files=[*rtl,bench,Path(__file__).resolve()];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');sim=out/'sim.vvp'
    cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION={int(not a.vectoring and a.reduced_pc is None and not a.no_rotation and not a.reduced_u)}','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1',f'-Pround_c1_tb.FPATAN_PC64_D14={int(a.d14)}',f'-Pround_c1_tb.FPATAN_PC64_VECTORING={int(a.vectoring)}',f'-Pround_c1_tb.FPATAN_REDUCED_VECTORING={int(a.reduced_pc is not None)}',f'-Pround_c1_tb.FPATAN_NO_ROTATION={int(a.no_rotation is not None)}',f'-Pround_c1_tb.FPATAN_REDUCED_UNDERFLOW={int(a.reduced_u is not None)}',f"-Pround_c1_tb.FPATAN_PC53_FIXED={int(a.no_rotation in ('pc53-long','pc53-short'))}",'-o',str(sim),*map(str,rtl),str(driver)]
    r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(out/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,r.stderr[-3000:]
    r=subprocess.run([str(vvp),str(sim),'+vectors='+str(a.fixture),'+count=1'],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;(out/'run.log').write_bytes(raw)
    m=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw);assert not r.returncode and m,raw[-3000:]
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};sim.unlink()
    report=dict(schema='palim8087-fpatan-pc64-first-rotation-cancel-v1',passed=True,phases=len(states) if a.reduced_pc is not None or a.no_rotation or a.reduced_u else 18 if a.vectoring else 16 if a.d14 else 15,selected_reduced_pc=a.reduced_pc,selected_no_rotation=a.no_rotation,selected_reduced_u=a.reduced_u,selected_d14=a.d14,selected_vectoring=a.vectoring,hold_edges_per_phase=5,checks=int(m[1]),source_sha256=hashes,fixture_sha256=sha(a.fixture),driver_sha256=sha(driver),original_timing=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii');print(report['checks'],flush=True)
if __name__=='__main__':main()
