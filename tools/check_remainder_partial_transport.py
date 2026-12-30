# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe executed DOS CPU LOOP and context bytes; intercept all floating point."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--unicorn-path',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve();build=a.build.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build result required')
 sys.path[:0]=[str(a.unicorn_path.resolve()),str(ROOT/'verification')]
 from suite_dos_harness import DOSHarness,BASE
 from unicorn.x86_const import UC_X86_REG_CX
 import unicorn
 mraw=(build/'manifest.json').read_bytes();m=json.loads(mraw)
 class Transport(DOSHarness):
  def __init__(self,binary,listing,cases):
   super().__init__(binary,listing);self.cases={int(c['id'],16):c for c in cases};self.restored=[];self.counts={};self.wait_counts={};self.waited=None
  def code(self,u,address,size,data):
   op=BASE+self.symbols['op_buffer'];identifier=self.word(BASE+self.symbols['case_id'])
   if address==op:
    assert identifier in self.cases,'unknown case'
    c=self.cases[identifier];im=bytes.fromhex(c['memory_le']);target,length=self.operand(address)
    assert self.read(address,2)==bytes.fromhex('dd26'),'recorded FRSTOR required'
    assert length==4 and self.read(target,94)==im,'actual94-byte context mismatch'
    assert int.from_bytes(im[:2],'little')&255==255 and not int.from_bytes(im[2:4],'little')&0x80ff,'quiet fully masked context required'
    self.restored.append(identifier);self.counts[identifier]=0;self.wait_counts[identifier]=0
   if address==op+4:
    c=self.cases[identifier];steps=int.from_bytes(bytes.fromhex(c['compiled_code_le'])[5:7],'little')
    assert self.read(address,3)==b'\xb9'+steps.to_bytes(2,'little'),'actual iteration constant mismatch'
   if address==op+7:
    assert self.read(address,1)==b'\x9b','WAIT required in every iteration'
    assert not self.sw&0x8080 and self.cw&255==255,'WAIT needs quiet masked synthetic state'
    self.waited=(identifier,self.counts[identifier]);self.wait_counts[identifier]+=1
   if address==op+8:
    c=self.cases[identifier];im=bytes.fromhex(c['memory_le']);steps=int.from_bytes(bytes.fromhex(c['compiled_code_le'])[5:7],'little')
    assert self.read(address,2)==bytes.fromhex('d9f8'),'recorded FPREM opcode required'
    assert self.waited==(identifier,self.counts[identifier]),'each FPREM must follow its WAIT'
    assert u.reg_read(UC_X86_REG_CX)==steps-self.counts[identifier],'CPU CX and observed count mismatch'
    assert self.cw==int.from_bytes(im[:2],'little') and self.sw==int.from_bytes(im[2:4],'little'),'CW/SW context before FPREM'
    assert self.stack==[int.from_bytes(im[14+i*10:24+i*10],'little') for i in range(8)],'all8 payload transport before FPREM'
    self.counts[identifier]+=1
   if address==op+10:assert self.read(address,2)==bytes.fromhex('e2fb'),'LOOP must branch to WAIT'
   return super().code(u,address,size,data)
 results=[];inputs={}
 for mod in m['modules']:
  if not mod['tag'].startswith('RMP'):continue
  binary=(build/'DOS'/(mod['tag']+'.COM')).read_bytes();listing=build/mod['tag']/(mod['tag']+'.lst');cases=mod['cases']
  h=Transport(binary,listing,cases);h.run();expected={int(c['id'],16):int.from_bytes(bytes.fromhex(c['compiled_code_le'])[5:7],'little') for c in cases}
  assert h.exit==0 and h.restored==list(expected) and h.counts==h.wait_counts==expected
  results.append(dict(module=mod['tag'],cases=len(cases),FPREM_instructions=sum(expected.values()),WAITs_before_FPREM=sum(h.wait_counts.values()),binary_sha256=sha(binary),listing_sha256=sha(listing.read_bytes()),all_FPU_intercepted=h.fpu_instructions));inputs[mod['tag']]=binary
 assert sum(r['cases'] for r in results)==1008
 mod=next(x for x in m['modules'] if x['tag'] in inputs);binary=inputs[mod['tag']];needle=bytes.fromhex(mod['cases'][0]['compiled_code_le']);offset=binary.index(needle)
 assert binary.count(needle)==sum(bytes.fromhex(c['compiled_code_le'])==needle for c in mod['cases'])
 controls=[]
 for name,index,mask,reason in [('wrong-context-address',2,1,'actual94-byte context mismatch'),('wrong-CX',5,1,'actual iteration constant mismatch'),('drop-WAIT',7,0x0b,'WAIT required in every iteration'),('wrong-FPREM',9,1,'recorded FPREM opcode required'),('wrong-LOOP-target',11,1,'LOOP must branch to WAIT')]:
  bad=bytearray(binary);bad[offset+index]^=mask;h=Transport(bytes(bad),build/mod['tag']/(mod['tag']+'.lst'),mod['cases'])
  try:h.run()
  except AssertionError as e:assert str(e)==reason,(name,str(e));controls.append(dict(name=name,assertion=str(e),mutant_binary_sha256=sha(bad)))
  else:raise AssertionError('undetected '+name)
 dependency=Path(unicorn.__file__).parent;native={p.relative_to(dependency).as_posix():sha(p.read_bytes()) for p in dependency.rglob('*') if p.is_file() and p.name in ['unicorn.dll','libunicorn.so','libunicorn.so.2','libunicorn.dylib']};assert native
 sources=['tools/check_remainder_partial_transport.py','verification/suite_dos_harness.py']
 d=dict(schema='palim8087-FPREM-partial-DOS-transport-v1',passed=True,suite_id=m['suite_id'],manifest_sha256=sha(mraw),modules=results,corruptions_rejected=controls,
  source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},unicorn_version=unicorn.__version__,unicorn_native_sha256=native,
  hardware_executed=False,numerical_oracle=False,all_FPU_intercepted=True,qualification='Executed8086 integer context copy/MOV-CX/LOOP flow; exact1008 inputs and each WAIT/FPREM/CX/loop target, CW/SW/all8 raw payloads checked. FPU stub never computes a remainder or changes flags. Five compiled COM faults rejected; no native numeric/timing conclusion.')
 out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=1008,observed_FPREM=sum(r['FPREM_instructions'] for r in results),mutants=5)))
if __name__=='__main__':main()
