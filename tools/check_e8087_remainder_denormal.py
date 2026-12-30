# SPDX-License-Identifier: GPL-3.0-or-later
"""Retain Intel software D/unnormal differences from original documented FPREM policy."""
import argparse,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'verification')]
from run_e8087_reference import load_reference,Machine,fp
from remainder_denormal_observations import observations
from remainder_reference import evaluate
from load_reference import decode_extended
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);sources=['tools/check_e8087_remainder_denormal.py','tools/run_e8087_reference.py','tools/audit_e8087_objects.py','tools/link_omf16.py','tools/inspect_omf16.py','verification/remainder_denormal_observations.py','verification/remainder_reference.py','verification/remainder_denormal_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','verification/load_reference.py']
 for s in sources:
  q=out/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 reference=load_reference();rows=[];differences=[];value_differences=[]
 for i,(name,im) in enumerate(observations()):
  cw=int.from_bytes(im[:2],'little')
  if cw&63!=63 or i//2%13:continue
  m=Machine(reference,budget=2000000);m.put(0x100,im)
  body=fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x200)+fp(0xdd,0x26,0x100)+fp(0xd9,0xf8)+fp(0xdd,0x36,0x300)
  run=m.run(body);before=m.get(0x200,94);after=m.get(0x300,94)
  assert before[:6]==im[:6] and before[14:]==im[14:],'FRSTOR/FNSAVE changed input'
  aa=int.from_bytes(im[14:24],'little');bb=int.from_bytes(im[24:34],'little');top=int.from_bytes(im[2:4],'little')>>11&7
  previous=((int.from_bytes(im[2:4],'little')>>14&1)<<3)|(int.from_bytes(im[2:4],'little')>>8&7)
  want=evaluate(aa,bb,2 if aa>>64&32767==0 else 0,0,previous,15,1,1,1)
  actual=int.from_bytes(after[14:24],'little');sw=int.from_bytes(after[2:4],'little');tag=int.from_bytes(after[4:6],'little')>>(2*top)&3
  assert after[24:]==im[24:] and sw&0x3800==top<<11,'non-target payload or TOP changed'
  row=dict(name=name,input_context_sha256=sha(im),input=f'{aa:020X}',cw=f'{cw:04X}',result=f'{actual:020X}',sw=f'{sw:04X}',tag=tag,selected_result=f'{want[0]:020X}',selected_flags=want[2],selected_tag=want[1],**run)
  if (actual,sw&63,tag)!=(want[0],want[2],want[1]):differences.append(len(rows))
  if decode_extended(actual)!=decode_extended(aa):value_differences.append(len(rows))
  rows.append(row)
 assert rows and differences
 raw=(json.dumps(rows,indent=2)+'\n').encode();(out/'observations.json').write_bytes(raw)
 import unicorn
 native={q.relative_to(Path(unicorn.__file__).parent).as_posix():sha(q.read_bytes()) for q in Path(unicorn.__file__).parent.rglob('unicorn.dll')};assert native
 d=dict(schema='palim8087-E8087-FPREM-denormal-v1',passed=True,cases=len(rows),differences= differences,observations_sha256=sha(raw),value_differences=value_differences,all_source_contexts_preserved=True,linker=reference[1],source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},intake_receipt_sha256=sha((ROOT/'private/e8087/intake.json').read_bytes()),unicorn_native_sha256=native,hardware_executed=False,native_timing=False,qualification='Scanned/pinned Intel E8087 software1.3 in integer-only VM. Masked paired denormal/unnormal exact contexts; software may publish unnormal encoding/D only or tiny rounded results/U/P. Original Intel1981 S70 demands normalized FPREM result; selected D/U composition retained, differences INCONCLUSIVE for physical chip. No vendor object/image/code imported.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=len(rows),differences=len(differences))))
if __name__=='__main__':main()
