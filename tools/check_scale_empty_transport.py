# SPDX-License-Identifier: GPL-3.0-or-later
"""Observe actual DOS integer transport of known contexts, all FPU intercepted."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--build',type=Path,required=True);p.add_argument('--unicorn-path',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--groups',default='SKE');a=p.parse_args();out=a.output.resolve();build=a.build.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 sys.path[:0]=[str(a.unicorn_path.resolve()),str(ROOT/'verification')]
 import unicorn
 from suite_dos_harness import DOSHarness,BASE
 manifest_raw=(build/'manifest.json').read_bytes();m=json.loads(manifest_raw);results=[];inputs={};groups=set(a.groups.split(','));expected_counts={'SKE':1344,'SNN':3072,'RC2':4608,'IFX':2304,'RDN':3072,'UAD':1536,'UMQ':384};assert groups and groups<=expected_counts.keys()
 class Transport(DOSHarness):
  def __init__(self,binary,listing,cases):
   super().__init__(binary,listing);self.cases={int(c['id'],16):c for c in cases};self.restored=[];self.waited=[];self.scaled=[]
  def code(self,u,address,size,data):
   op=BASE+self.symbols['op_buffer'];identifier=self.word(BASE+self.symbols['case_id'])
   if address==op:
    assert identifier in self.cases,'unknown input record'
    c=self.cases[identifier];assert self.read(address,2)==bytes.fromhex('dd26'),'body must begin full FRSTOR'
    target,length=self.operand(address);assert length==4
    assert self.read(target,94)==bytes.fromhex(c['memory_le']),'actual FRSTOR address or94-byte data mismatch'
    self.restored.append(identifier)
   if address==op+4:
    c=self.cases[identifier];image=bytes.fromhex(c['memory_le']);cw=int.from_bytes(image[:2],'little');sw=int.from_bytes(image[2:4],'little')
    assert not sw&0x8080 and not (sw&63)&~(cw&63),'setup WAIT requires quiet restored environment'
    assert self.read(address,1)==b'\x9b','quiet restore requires WAIT before numeric issue'
    self.waited.append(identifier)
   if address==op+5:
    c=self.cases[identifier];image=bytes.fromhex(c['memory_le']);assert self.waited[-1]==identifier
    assert self.read(address,2)==bytes.fromhex(c['compiled_code_le'])[-2:],'body must execute recorded register instruction'
    assert self.restored[-1]==identifier and self.cw==int.from_bytes(image[:2],'little') and self.sw==int.from_bytes(image[2:4],'little'),'captured CW/SW at the recorded register operation'
    assert self.stack==[int.from_bytes(image[14+i*10:24+i*10],'little') for i in range(8)],'all80-byte payload transport at the recorded register operation'
    self.scaled.append(identifier)
   return super().code(u,address,size,data)
 for mod in m['modules']:
  if mod['tag'][:-2] not in groups:continue
  binary=(build/'DOS'/(mod['tag']+'.COM')).read_bytes();listing=build/mod['tag']/(mod['tag']+'.lst');cases=mod['cases']
  harness=Transport(binary,listing,cases);harness.run();ids=[int(c['id'],16) for c in cases]
  assert harness.exit==0 and harness.restored==harness.waited==harness.scaled==ids
  results.append(dict(module=mod['tag'],cases=len(ids),binary_sha256=sha(binary),listing_sha256=sha(listing.read_bytes()),FPU_intercepted=harness.fpu_instructions))
  inputs[mod['tag']]=binary
 assert sum(r['cases'] for r in results)==sum(expected_counts[g] for g in groups)
 for group in groups:assert sum(r['cases'] for r in results if r['module'].startswith(group))==expected_counts[group]
 controls=[];mod=next(x for x in m['modules'] if x['tag'] in inputs);binary=inputs[mod['tag']];needle=bytes.fromhex(mod['cases'][0]['compiled_code_le']);assert binary.count(needle)==len(mod['cases']);offset=binary.index(needle)
 for name,index,mask,reason in [('wrong-FRSTOR-address',2,1,'actual FRSTOR address or94-byte data mismatch'),('replace-FRSTOR',0,4,'body must begin full FRSTOR'),('drop-setup-WAIT',4,0x0b,'quiet restore requires WAIT before numeric issue'),('replace-register-op',6,1,'body must execute recorded register instruction')]:
  mutant=bytearray(binary);mutant[offset+index]^=mask;harness=Transport(bytes(mutant),build/mod['tag']/(mod['tag']+'.lst'),mod['cases'])
  try:harness.run()
  except AssertionError as error:assert str(error)==reason,(name,str(error));controls.append(dict(name=name,assertion=str(error),mutant_binary_sha256=sha(mutant)))
  else:raise AssertionError('undetected '+name)
 sources=['tools/check_scale_empty_transport.py','verification/suite_dos_harness.py']
 dependency=Path(unicorn.__file__).parent
 native_names=['unicorn.dll','libunicorn.so','libunicorn.so.2','libunicorn.dylib']
 native={p.relative_to(dependency).as_posix():sha(p.read_bytes()) for p in dependency.rglob('*') if p.is_file() and p.name in native_names}
 assert native,'native Unicorn library required'
 result=dict(schema='palim8087-scale-empty-DOS-transport-v1',passed=True,suite_id=m['suite_id'],groups=sorted(groups),manifest_sha256=sha(manifest_raw),modules=results,corruptions_rejected=controls,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},unicorn_version=unicorn.__version__,unicorn_native_sha256=native,accepted_native_library_names=native_names,hardware_executed=False,all_FPU_intercepted=True,numerical_oracle=False,qualification='Own integer DOS transport executed in Unicorn, all FPU intercepted. Actual opcode/operand address94 bytes, CW/SW and all8 payloads checked before the recorded register operation. Quiet FRSTOR setup WAIT observed before numerical issue, no WAIT after trapping op; tag image checked as input bytes; FPU stub is not a tag, numerical or timing oracle. No original chip executed.')
 out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=sum(r['cases'] for r in results),corruptions=4)))
if __name__=='__main__':main()
