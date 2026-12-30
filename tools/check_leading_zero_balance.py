# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit the64 symbolic highest-bit partitions and compare actual RTL to bit_length."""
import argparse,hashlib,itertools,json,os,random,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='0a72e44a2fccc551c7aeaf303795f78476092b14';sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);parts=[]
 for choices in itertools.product([0,1],repeat=6):
  indices=list(range(64));zero=0;nz=[]
  for width,z in zip([32,16,8,4,2],choices[:5]):
   high=indices[width:];low=indices[:width];mask=sum(1<<i for i in high)
   if z:zero|=mask;indices=low
   else:nz.append(mask);indices=high
  bit=1<<indices[1]
  if choices[5]:zero|=bit
  else:nz.append(bit)
  count=sum(n*z for n,z in zip([32,16,8,4,2,1],choices));position=63-count
  reduced={m&~zero for m in nz};assert 0 not in reduced
  minimal={m for m in reduced if not any(n!=m and n&m==n for n in reduced)}
  assert zero==((1<<64)-1)^((1<<(position+1))-1)
  assert minimal==({1<<position} if count<63 else set())
  parts.append(dict(count=count,higher_zero_mask=f'{zero:016X}',minimal_nonzero_masks=[f'{m:016X}' for m in sorted(minimal)],zero_also_maps63=count==63))
 assert {p['count'] for p in parts}==set(range(64))
 sources=['rtl/palim8087_arithmetic.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','tools/check_leading_zero_balance.py']
 for s in sources:
  q=out/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 current=(out/'source/rtl/palim8087_arithmetic.sv').read_text();function=current[current.index('    function automatic [5:0] leading_zeros'):current.index('    wire [5:0] a_leading=')]
 for shape in ['z32=value[63:32]==0','z16=p32[31:16]==0','z8=p16[15:8]==0','z4=p8[7:4]==0','z2=p4[3:2]==0',"leading_zeros=p2==0 ? 6'd63 : {z32,z16,z8,z4,z2,~p2[1]}"]:assert function.count(shape)==1
 values=[word<<(quarter*16) for quarter in range(4) for word in range(65536)];rng=random.Random(0x8087c1a)
 for leading in range(64):
  values += [(1<<(63-leading))|rng.getrandbits(63-leading) for _ in range(128)]
 values += [1<<bit for bit in range(64)]+[0]
 fixture=out/'leading.hex';fixture.write_text(''.join(f'{(v<<6)|(64-v.bit_length() if v else 63):018x}\n' for v in values),encoding='ascii',newline='\n')
 bench="""module leading_tb;
 reg [69:0] v[0:299999];reg [4095:0] path;integer count,i;
 palim8087_arithmetic dut(.clk(1'b0),.initialize(1'b1),.step_enable(1'b0),.request_valid(1'b0),.request_ready(),.request_operation(2'd0),.request_a(80'd0),.request_b(80'd0),.request_precision(2'd3),.request_rounding(2'd0),.request_range_masks(2'd3),.response_valid(),.response_ready(1'b0),.response_data(),.response_tag(),.response_exceptions(),.response_unsupported(),.response_magnitude_increased(),.response_cycles(),.working());
 initial begin
 if(!$value$plusargs("vectors=%s",path)||!$value$plusargs("count=%d",count))$fatal(1,"missing fixtures");
 $readmemh(path,v,0,count-1);
 for(i=0;i<count;i=i+1)if(dut.leading_zeros(v[i][69:6])!==v[i][5:0])$fatal(1,"highest bit vector%0d",i);
 $display("PASS leading: %0d",count);$finish;
 end
 endmodule
""";driver=out/'leading_tb.sv';driver.write_text(bench,encoding='ascii',newline='\n')
 prior=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':rtl/palim8087_arithmetic.sv']);(out/'prior.sv').write_bytes(prior)
 suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix);env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 mutations=[('zero',"p2==0 ? 6'd63","p2==0 ? 6'd0"),('upper16','z16=p32[31:16]==0','z16=p32[31:16]!=0'),('last-bit','~p2[1]','~p2[0]')]
 for name,change in [('current',None),('prior',None)]+[(n,(x,y)) for n,x,y in mutations]:
  folder=out/name;folder.mkdir();rtl=out/'prior.sv' if name=='prior' else out/'source/rtl/palim8087_arithmetic.sv'
  if change:
   text=rtl.read_text();old,new=change;assert text.count(old)==1;rtl=folder/'arithmetic.sv';rtl.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','leading_tb','-o',str(binary),str(rtl),str(out/'source/rtl/palim8087_round.sv'),str(out/'source/rtl/palim8087_round_port.sv'),str(driver)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0
  r=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(len(values))],env=env,capture_output=True,timeout=300);raw=r.stdout+r.stderr;(folder/'run.log').write_bytes(raw);row=dict(name=name,exit_code=r.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr))
  if change:assert r.returncode!=0 and b'FATAL' in raw
  else:assert r.returncode==0 and ('PASS leading: '+str(len(values))).encode() in raw
  steps.append(row);binary.unlink()
 proof=(json.dumps(parts,indent=2)+'\n').encode();(out/'symbolic-partitions.json').write_bytes(proof)
 d=dict(passed=True,schema='palim8087-leading-zero-balance-v1',base_commit=BASE,prior_RTL_sha256=sha(prior),function_sha256=sha(function.encode()),symbolic_partitions=64,symbolic_scope='Each balanced decision leaf reduces to higher bits zero and selected bit one, except leaf63 admits both LSB and zero. Mathematical symbolic-model coverage of all64-bit inputs; source-shape-bound audit, not independent formal HDL equivalence.',RTL_vectors=len(values),steps=steps,mutants_rejected=3,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={fixture.name:sha(fixture.read_bytes()),'symbolic-partitions.json':sha(proof)},derived_bench_sha256=sha(driver.read_bytes()),hardware_executed=False,native_timing=False)
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,partitions=64,RTL_vectors=len(values),mutants=3)))
if __name__=='__main__':main()
