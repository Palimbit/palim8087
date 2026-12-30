# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen-source FPREM canonical denormal dividend regression and negatives."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='fddeb93cf1d6744938516c44df485efe4b2c733a';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
 sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','sim/remainder_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/remainder_denormal_reference.py','verification/context_reference.py','verification/remainder_reference.py','verification/load_reference.py','verification/rounding_reference.py','tools/check_remainder_denormal.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from remainder_denormal_reference import contexts as vectors,vectors as kernel_vectors,selected as independent_result,inputs as kernel_inputs
 from remainder_reference import evaluate
 for args in kernel_inputs():
  x,y,ta,tb,previous,valid,um,dm,im=args
  if ta==2 and (x>>63&1)==0:
   assert evaluate(*args)==independent_result(x,y,um,dm)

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
 old='status_defined_mask==((old_status_mask&~16\'h4700)|expected_mask)'
 new="status_defined_mask==(expected_code==1 || (expected_flags[1] && !cw[1]) ? old_status_mask : ((old_status_mask&~16'h4700)|expected_mask))"
 assert bench.count(old)==1;bench=bench.replace(old,new)
 start=bench.index('        // Both new result paths:');end=bench.index('        $display(',start)
 bench=bench[:start]+"""        for(pair_number=0;pair_number<6;pair_number=pair_number+1)begin
            cw=pair_number>=4 ? 16'h03ef : pair_number%2==0 ? 16'h03ff : 16'h03fd;
            image=0;image[15:0]=cw;image[31:16]=16'h3c00;image[47:32]=16'h8000;
            for(j=0;j<8;j=j+1)image[112+80*j+:80]=80'h3fff8000000000000000;
            image[112+:80]=pair_number<2 ? 80'h00000000000000000001 : 80'h80007fffffffffffffff;
            restore_image();start_command(16'hd9f8,0);timeout=0;
            if(pair_number%2==0)begin
                while(!(dut.state==3 && dut.limb==2))begin tick();timeout=timeout+1;if(timeout>240)$fatal(1,"D partial write cancel target");end
            end else begin
                while(dut.state!=dut.METADATA)begin tick();timeout=timeout+1;if(timeout>240)$fatal(1,"D pre-exception cancel target");end
            end
            step_enable=0;repeat(2)tick();step_enable=1;ordinary(16'hdbe3,0,0);
            ordinary(16'hdb28,80'h4001a123456789abcdef,0);repeat(160)tick();
            require(!response_valid && !interrupt_pending && status_word[5:0]==0 && stack_top==7 && tag_word==16'h3fff,"INIT/new payload survives cancelled D remainder");
            inspect(7);require(inspected==80'h4001a123456789abcdef,"no late D result corrupts fresh payload");
        end
"""+bench[end:]
 driver=out/'denormal_context_tb.sv';driver.write_text(bench,encoding='utf-8',newline='\n')
 rows=list(kernel_vectors());path=out/'kernel.hex';path.write_text(''.join(f'{r:072x}\n' for r in rows),encoding='ascii',newline='\n');fixtures['kernel']=(path,len(rows))
 S='rtl/palim8087_numeric_slice.sv';R='rtl/palim8087_remainder.sv'
 mutations=[
 ('lose-D','partial',R,'response_exceptions<=2;response_condition_mask<=4;','response_exceptions<=0;response_condition_mask<=4;'),
 ('lose-U','partial',R,"response_exceptions<=a_canonical_denormal ? 6'd18 : 6'd16;","response_exceptions<=a_canonical_denormal ? 6'd2 : 6'd16;"),
 ('invent-U-before-D','partial',R,'response_exceptions<=2;\n                end else if(a_nan','response_exceptions<=18;\n                end else if(a_nan'),
 ('wrong-working-exponent','partial',R,'saved_a[64] || a_canonical_denormal','saved_a[64]'),
 ('admit-J1-exp0','partial',R,'a_canonical_denormal=a_denormal && !saved_a[63];','a_canonical_denormal=a_denormal;'),
 ('publish-work-conversion','partial',R,"{saved_a[79],15'd0,rounded_tiny}","{saved_a[79],15'd1,saved_a[63:0]}"),
 ('lose-U-wrap-data','partial',R,'{saved_a[79],tiny_wrapped_exponent,normalized_a[63:0]}',"{saved_a[79],15'd0,saved_a[63:0]}"),
 ('write-unmasked-D','partial',S,'else if(|(remainder_exceptions[1:0] & ~saved_masks[1:0]))begin',"else if(1'b0)begin")]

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
 result=dict(schema='palim8087-remainder-denormal-v1',passed=True,base_commit=BASE,steps=steps,mutations_rejected=len(mutations),denormal_cancellation_cases=6,derived_bench_sha256=sha(driver.read_bytes()),exact_prior_RTL_rejected=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p,n in fixtures.values()},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='Canonical D dividend and normal modulus. Pre-D preserves the stack, larger encoded modulus returns the work operand with D, and encoded modulus 1 selects wrapped or rounded tiny data with D plus any U/P. Independent integer/Fraction oracle, five write replies before metadata, and original timing unqualified.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
