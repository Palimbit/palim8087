# SPDX-License-Identifier: GPL-3.0-or-later
"""Exhaust raw exponent-gap / fraction-order admission categories, not numeric results."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_fpatan_reduced_short import sha


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    out.mkdir(parents=True);source=ROOT/'sim/round_c1_tb.sv';prefix=source.read_text();start=prefix.index('    initial begin\n        if(!$value$plusargs');end=prefix.index('endmodule',start)
    body='''    reg [79:0] aa,bb;
    reg [1:0] pc_test;
    integer d,ord,pc,sx,sy,n=0;
    task admission(input integer gap, input integer order, input integer prec, input integer sign_x, input integer sign_y);
        begin
            aa={1'(sign_x),15'(gap+1),64'hc000000000000000};
            bb={1'(sign_y),15'd1,order==0 ? 64'h8000000000000000 : order==1 ? 64'hc000000000000000 : 64'hffffffffffffffff};
            pc_test=2'(prec);
            force dut.operand_a=aa;force dut.operand_b=bb;force dut.saved_precision=pc_test;
            #1;
            if(dut.fpatan_tiny_admitted!==(gap!=0 || order!=2))
                $fatal(1,"admission gap=%0d order=%0d PC=%0d sign=%0d/%0d",gap,order,prec,sign_x,sign_y);
            n=n+1;
        end
    endtask
    initial begin
        force dut.fpatan_tiny_kind=1;force dut.saved_tag_a=0;force dut.saved_tag_b=0;
        for(pc=0;pc<4;pc=pc+1)if(pc!=1)
            for(d=0;d<=32765;d=d+1)
                for(ord=0;ord<3;ord=ord+1)admission(d,ord,pc,0,0);
        for(pc=0;pc<4;pc=pc+1)if(pc!=1)
            for(d=0;d<=32765;d=d+1)if(d==0 || d==1 || d==15 || d==16 || d==23 || d==24 || d==32 || d==33 || d==34 || d==63 || d==64 || d==16382 || d==16383 || d==32765)
                for(ord=0;ord<3;ord=ord+1)for(sx=0;sx<2;sx=sx+1)for(sy=0;sy<2;sy=sy+1)admission(d,ord,pc,sx,sy);
        $display("PASS FPATAN admission: %0d categories, no numeric-execution claim",n);$finish;
    end
'''
    driver=out/'driver.sv';driver.write_text(prefix[:start]+body+prefix[end:],encoding='utf8',newline='\n');rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];active=['-Pround_c1_tb.FPATAN_'+k+'=1' for k in ('SHORT','MIDDLE','PC64_GAP33','SUB33','PC64_GENERAL','TINY','PC64_VECTORING','REDUCED_VECTORING','NO_ROTATION','REDUCED_UNDERFLOW','ZERO_Y','SIGNED','RAW_SPECIAL')];iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');files=[*rtl,source,Path(__file__).resolve()];hashes={p.relative_to(ROOT).as_posix():sha(p) for p in files};tests=[]
    for name,params,bad in [('full',active,False),('vectoring-disabled',active+['-Pround_c1_tb.FPATAN_PC64_VECTORING=0'],True)]:
        f=out/name;f.mkdir();sim=f/'sim.vvp';p=subprocess.run([str(iv),'-g2012','-s','round_c1_tb',*params,'-o',str(sim),*map(str,rtl),str(driver)],env=env,capture_output=True,timeout=120);(f/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,p.stderr[-2000:];p=subprocess.run([str(vvp),str(sim)],env=env,capture_output=True,timeout=600);raw=p.stdout+p.stderr;(f/'run.log').write_bytes(raw);m=re.search(rb'PASS FPATAN admission: (\d+) categories',raw)
        if bad:assert p.returncode and b'FATAL' in raw,raw[-1000:]
        else:assert not p.returncode and m and int(m[1])==295398,(p.returncode,raw[-1000:])
        tests.append(dict(name=name,expected_negative=bad,checks=int(m[1]) if m else 0,log_sha256=sha(f/'run.log')));sim.unlink();print(tests[-1],flush=True)
    assert hashes=={p.relative_to(ROOT).as_posix():sha(p) for p in files};report=dict(schema='palim8087-fpatan-admission-domain-v1',passed=True,numeric_execution=False,native_capture=False,source_sha256=hashes,tests=tests,driver_sha256=sha(driver));(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii')
if __name__=='__main__':main()
