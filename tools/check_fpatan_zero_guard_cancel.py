# SPDX-License-Identifier: GPL-3.0-or-later
"""Zero-Y qualification: malformed tags, all pre-retirement FNINIT boundaries."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('output','iverilog-bin','rows'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--expect-guard-failure',action='store_true');a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    out.mkdir(parents=True);rows=json.loads(a.rows.read_bytes());selected=[next(r for r in rows if r['seed']==1 and r['code']==code) for code in (0,2)];fixture=out/'valid.hex';write_fixture(fixture,selected)
    r=make_record(0,dict(kind='fpatan',opcode=0xd9f3,a=0x3fff8000000000000000,b=0x3fbf8000000000000000,pc=3,rc=0,prior_c1=1,expected=0,flags=0,expected_c1=1,memory_width=0),False,False)
    # Deliberately contradictory tag/data images, plus other excluded formats.
    cases=[]
    def case(x,y,ta,tb):
        # TOP=0: tags occupy image bits 32..47; operands at 112 and 192.
        q=dict(r);img=q['image'];img=(img&~(15<<32))|((ta|tb<<2)<<32);img=(img&~(((1<<160)-1)<<112))|(x<<112)|(y<<192);q['image']=img;cases.append(q)
    J=1<<63;x=0x3fff<<64|J;y=0x3fbf<<64|J
    case(x,y,0,1);case(x,0,0,0);case(x|(1<<79),0,0,1);case(0,0,1,1);case(J,0,0,1);case(0x7fff<<64|J,0,0,1)
    guard=out/'guard.hex';write_fixture(guard,cases)
    bench=ROOT/'sim/round_c1_tb.sv';source=bench.read_text();start=source.index('    initial begin\n        if(!$value$plusargs');end=source.index('endmodule',start)
    block='''    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"fixture missing");
        $readmemh(path,vectors,0,count-1);
        initialize=1;pointer_power_initialize=1;tick();initialize=0;pointer_power_initialize=0;
        for(i=0;i<count;i=i+1)begin
            {image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[i];
            restore();old_top=image[29:27];start(op,0);wait_response();
            check(response_code==1 && response_exceptions==0,"guard rejects excluded or contradictory tagged word");
            check(stack_top==old_top && tag_word==image[47:32] && status_word[9]==image[25] && status_word[5:0]==0,"no commitment for rejected endpoint");
            drain();inspect(old_top);check(inspected==image[191:112],"rejected X unchanged");
            inspect(old_top+3'd1);check(inspected==image[271:192],"rejected Y unchanged");
        end
        $display("PASS guard: %0d checks, %0d vectors",checks,count);$finish;
    end
'''
    cancel='''    integer phase;
    function automatic reg at_phase(input integer ph);
        at_phase=(ph==0 && dut.state==dut.ARITH_START) ||
                 (ph==1 && dut.state==dut.WRITE_RESPONSE && dut.limb==2) ||
                 (ph==2 && dut.state==dut.METADATA);
    endfunction
    initial begin
        if(!$value$plusargs("vectors=%s",path) || !$value$plusargs("count=%d",count))$fatal(1,"fixture missing");
        $readmemh(path,vectors,0,count-1);
        initialize=1;pointer_power_initialize=1;tick();initialize=0;pointer_power_initialize=0;
        for(i=0;i<count;i=i+1)begin
            {image,op,result,result_tag,flags,code,dest,pop,store_size,qualified,want_c1}=vectors[i];
            for(phase=0;phase<3;phase=phase+1)begin
                restore();seed_c1=image[25];expected_c1=ENABLED ? want_c1 : seed_c1;monitor=1;seen=0;start(op,0);
                limit=0;while(!at_phase(phase) && limit<1000)begin tick();limit=limit+1;end
                check(limit<1000 && !seen && status_word[9]==seed_c1 && !response_valid,"cancel at pre-retirement state");
                step_enable=0;repeat(4)begin tick();check(at_phase(phase) && !seen && !response_valid && !interrupt_pending,"disabled state held");end
                step_enable=1;monitor=0;start(16'hdbe3,0);wait_response();check(response_code==0,"FNINIT cancels");drain();
                repeat(50)begin tick();check(status_word[9]==0 && !response_valid && !busy && tag_word==16'hffff && !interrupt_pending,"no stale retirement");end
                exercise();
            end
        end
        $display("PASS cancel: %0d checks, %0d vectors",checks,count);$finish;
    end
'''
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];params=['-Pround_c1_tb.FPATAN_'+k+'=1' for k in ('SHORT','MIDDLE','PC64_GAP33','SUB33','PC64_GENERAL','TINY','PC64_VECTORING','REDUCED_VECTORING','NO_ROTATION','REDUCED_UNDERFLOW','ZERO_Y')]; iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');hashes={f.relative_to(ROOT).as_posix():sha(f) for f in [*rtl,bench,Path(__file__).resolve()]};results=[]
    for name,body,vec,count in [('guard',block,guard,len(cases))]+([] if a.expect_guard_failure else [('cancel',cancel,fixture,len(selected))]):
        folder=out/name;folder.mkdir();driver=folder/'driver.sv';driver.write_text(source[:start]+body+source[end:],encoding='utf-8',newline='\n');sim=folder/'sim.vvp';p=subprocess.run([str(iv),'-g2012','-s','round_c1_tb',*params,'-o',str(sim),*map(str,rtl),str(driver)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,p.stderr[-2000:];p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=120);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if a.expect_guard_failure:assert p.returncode and b'guard rejects excluded' in raw,raw
        else:assert not p.returncode and m and int(m[2])==count,raw[-3000:]
        results.append(dict(name=name,cases=count,expected_negative=a.expect_guard_failure,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log')));sim.unlink()
    assert hashes=={ROOT.joinpath(k).relative_to(ROOT).as_posix():sha(ROOT/k) for k in hashes};report=dict(schema='palim8087-fpatan-zero-guard-cancel-v1',passed=True,tests=results,source_sha256=hashes,valid_fixture_sha256=sha(fixture),guard_fixture_sha256=sha(guard));(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii');print(results,flush=True)
if __name__=='__main__':main()
