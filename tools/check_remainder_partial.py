# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen-source FPREM partial reduction regression and negatives."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='267f2a5021f8fcccc5bfdf4f4ad4b7b810b4ae19';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
 sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','sim/remainder_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/remainder_partial_reference.py','verification/context_reference.py','verification/remainder_reference.py','verification/load_reference.py','verification/rounding_reference.py','tools/check_remainder_partial.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from remainder_partial_reference import contexts as vectors,vectors as kernel_vectors,result as independent_result,inputs as kernel_inputs
 from remainder_reference import evaluate
 for i,(x,y,um) in enumerate(kernel_inputs()):
  v=independent_result(x,y,um);r=evaluate(x,y,0,0,i%16,(i//16)%16,um)
  assert r==(v[0],v[1],v[2],0,v[3],v[4],v[5]),(i,r,v)
 fixtures={}
 for domain,gen in [('partial',vectors)]:
  rows=list(gen());path=out/(domain+'.hex');path.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n');fixtures[domain]=(path,len(rows))
 bench=(out/'source/sim/special_pair_tb.sv').read_text()
 old="expected_tags[2*old_top+:2]=2;";new="expected_tags[2*old_top+:2]=pair_result[78:0]==0 ? 2'd1 : pair_result[78:64]==0 || pair_result[78:64]==15'h7fff ? 2'd2 : 2'd0;"
 assert bench.count(old)==1;bench=bench.replace(old,new)
 old="expected_sw=(expected_sw&~expected_mask)|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&expected_mask);"
 new="expected_sw=(expected_sw&~(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask))|({1'b0,pair_cc[3],3'b0,pair_cc[2:0],8'd0}&(pair_cm!=0 && !expected_flags[0] ? 16'h4700 : expected_mask));"
 assert bench.count(old)==1;bench=bench.replace(old,new)
 old='if(timeout>100)$fatal(1,"stack result timeout")';new='if(timeout>240)$fatal(1,"partial result timeout")'
 assert bench.count(old)==1;bench=bench.replace(old,new)
 # Directed cancellation of the partial instruction itself: capture,
 # reduction and partial publication, with ordinary and unmasked-U data.
 start=bench.index('        // Both new result paths:');end=bench.index('        $display(',start)
 bench=bench[:start]+"""        for(pair_number=0;pair_number<6;pair_number=pair_number+1)begin
            cw=pair_number<3 ? 16'h03ff : 16'h03ef;
            image=0;image[15:0]=cw;image[31:16]=16'h3c00;image[47:32]=0;
            for(j=0;j<8;j=j+1)image[112+80*j+:80]=80'h3fff8000000000000000;
            image[112+:80]=pair_number<3 ? 80'h43ffbadc0ffee0ddf00d : 80'h00418000000000000000;
            image[192+:80]=pair_number<3 ? 80'h3fffa123456789abcdef : 80'h00018000000000000001;
            restore_image();start_command(16'hd9f8,0);timeout=0;
            if(pair_number%3==0)begin
                while(dut.state!=dut.READ_RESPONSE)begin tick();timeout=timeout+1;if(timeout>240)$fatal(1,"partial read cancellation target");end
            end else if(pair_number%3==1)begin
                while(dut.state!=dut.REMAINDER_WAIT)begin tick();timeout=timeout+1;if(timeout>240)$fatal(1,"partial reduce cancellation target");end
                repeat(7)tick();
            end else begin
                while(!(dut.state==3 && dut.limb==2))begin tick();timeout=timeout+1;if(timeout>240)$fatal(1,"partial write cancellation target");end
            end
            step_enable=0;repeat(2)tick();step_enable=1;ordinary(16'hdbe3,0,0);
            ordinary(16'hdb28,80'h4001a123456789abcdef,0);repeat(160)tick();
            require(!response_valid && !interrupt_pending && status_word[5:0]==0 && stack_top==7 && tag_word==16'h3fff,"INIT/new payload survives cancelled partial remainder");
            inspect(7);require(inspected==80'h4001a123456789abcdef,"no late partial result corrupts fresh payload");
        end
"""+bench[end:]
 driver=out/'partial_context_tb.sv';driver.write_text(bench,encoding='utf-8',newline='\n')
 rows=list(kernel_vectors());path=out/'kernel.hex';path.write_text(''.join(f'{r:072x}\n' for r in rows),encoding='ascii',newline='\n');fixtures['kernel']=(path,len(rows))
 S='rtl/palim8087_numeric_slice.sv';R='rtl/palim8087_remainder.sv'
 mutations=[
 ('omit-partial','partial',R,'partial_reduction<=exponent_gap>=64;','partial_reduction<=0;'),
 ('wrong-scale','partial',R,"a_normal_exponent-18'sd63","a_normal_exponent-18'sd62"),
 ('wrong-step','partial',R,"exponent_gap>=64 ? 6'd63 : exponent_gap[5:0]","exponent_gap>=64 ? 6'd62 : exponent_gap[5:0]"),
 ('lose-C2','partial',R,"response_condition<={quotient_low[1],1'b1,quotient_low[0],quotient_low[2]};","response_condition<={quotient_low[1],1'b0,quotient_low[0],quotient_low[2]};"),
 ('invent-valid-partial-quotient','partial',R,'response_condition_mask<=4;\n                    end else','response_condition_mask<=15;\n                    end else'),
 ('lose-sign','partial',R,"{sign_a,exponent[14:0],significand}","{1'b0,exponent[14:0],significand}"),
 ('lose-raw-coefficient','partial',R,"response_condition<={quotient_low[1],1'b1,quotient_low[0],quotient_low[2]};","response_condition<=4;"),
 ('skip-unknown-raw-write','partial',S,"remainder_kind && completion_condition_mask!=0 && !completion_exceptions[0] ? 4'hf : completion_condition_mask","remainder_kind && completion_condition_mask==15 && !completion_exceptions[0] ? 4'hf : completion_condition_mask")]

 jobs=[('current-kernel','kernel',None),('current-partial','partial',None),('prior-partial','partial','prior')]+[(n,d,(f,o,v)) for n,d,f,o,v in mutations]
 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,domain,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];changed=[]
  if change:
   if change=='prior':
    for target in [S,R]:
     blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT);dest=folder/Path(target).name;dest.write_bytes(blob);rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(blob))
   else:
    target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));dest=folder/Path(target).name;dest.write_bytes(text.replace(old,new).encode());rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(dest.read_bytes()))
  top='remainder_tb' if domain=='kernel' else 'special_pair_tb';bench_path=out/'source/sim/remainder_tb.sv' if domain=='kernel' else driver
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s',top,*(['-Premainder_tb.PREPARATION_EDGES=2'] if domain=='kernel' and change!='prior' else []),'-o',str(binary),*map(str,rtl),str(bench_path)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  fixture,count=fixtures[domain];run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(count)],env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,domain=domain,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr),derived_source_sha256=changed)
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(x for x in raw.decode(errors='replace').splitlines() if 'FATAL' in x)
  else:
   match=re.search(rb'PASS (?:special pair|remainder): (\d+) checks, (\d+) (?:cases|vectors)',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row.update(checks=int(match[1]),cases=int(match[2]));assert row['cases']==count
  binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-remainder-partial-v1',passed=True,base_commit=BASE,steps=steps,mutations_rejected=len(mutations),partial_cancellation_cases=6,derived_bench_sha256=sha(driver.read_bytes()),exact_prior_RTL_rejected=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p,n in fixtures.values()},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='Own exact scaled-modulus profile plus source-coupled full context/metadata/ack/pause/cancel bench. Partial step63/raw coefficient bits corroborated by Intel E8087 software, independently unqualified on hardware. C2 only defined; raw remaining CC updated. Complete path and bus unchanged. No native timing/FPGA claim.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
