# SPDX-License-Identifier: GPL-3.0-or-later
"""Check every NaN fraction comparison bit using literal neighboring payloads."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='2664aff412f4cda0ea75aab5f8bcbc2d6ff1030b';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','tools/check_scale_nan_bits.py']
 for s in sources:
  target=out/'source'/s;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from scale_nan_remainder_c2_reference import image,pack
 rows=[]
 for bit in range(63):
  low=2 if bit==0 else 1;high=low|(1<<bit)
  for signs in range(4):
   for reverse in range(2):
    for im in range(2):
     v=[0x7fff8000000000000000|low,0x7fff8000000000000000|high]
     if reverse:v.reverse()
     x=v[0]|((signs&1)<<79);y=v[1]|((signs>>1)<<79)
     expected=(0x7fff8000000000000000|high)|(((signs&1) if reverse else (signs>>1))<<79)
     cw=0x7e|im|([0,2,3][bit%3]<<8)|(((bit+signs)%4)<<10)|((bit%2)<<7)
     rows.append(pack(image(x,y,2,2,(bit+signs+reverse)%8,cw,(bit+signs)%16,32 if bit&1 else 0),0xd9fd,expected if im else x,0 if im else 2,1,im,10))
 assert len(rows)==1008
 fixture=out/'bits.hex';fixture.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n');iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 target='rtl/palim8087_numeric_slice.sv';text=(out/'source'/target).read_text();old='scale_a_nan && operand_a[78:0]>operand_b[78:0]'
 for name,new in [('current',None),('truncate-low32','scale_a_nan && operand_a[78:32]>operand_b[78:32]'),('include-sign','scale_a_nan && operand_a>operand_b')]:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
  if new:
   assert text.count(old)==1;dest=folder/'palim8087_numeric_slice.sv';dest.write_bytes(text.replace(old,new).encode());rtl=[dest if s==out/'source'/target else s for s in rtl]
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','special_pair_tb','-o',str(binary),*map(str,rtl),str(out/'source/sim/special_pair_tb.sv')],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0
  run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count=1008'],env=env,capture_output=True,timeout=180);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,expected_rejection=bool(new),exit_code=run.returncode,compile_log_sha256=sha(c.stdout+c.stderr),run_log_sha256=sha(raw))
  if new:assert run.returncode!=0 and b'all eight payloads exact' in raw and b'timeout' not in raw;row['failure']=next(x for x in raw.decode().splitlines() if 'FATAL' in x)
  else:
   match=re.search(rb'PASS special pair: (\d+) checks, (\d+) cases',raw);assert run.returncode==0 and match;row.update(checks=int(match[1]),cases=int(match[2]))
  binary.unlink();steps.append(row)
 result=dict(schema='palim8087-scale-nan-bits-v1',passed=True,base_commit=BASE,fraction_bits=63,cases=1008,steps=steps,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256=sha(fixture.read_bytes()),tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='Own literal neighbors differ at one of63 fraction positions, including low bit2/3; both orders/signs/I masks and wrapped TOP. Complete existing context bench, all8 payloads and cancellation. Truncated-low32 and signed-selection mutants compile then fail exact payload. No new RTL domain, native answer or timing claim; prepared DOS package unchanged.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=1008,mutants=2)))
if __name__=='__main__':main()
