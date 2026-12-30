# SPDX-License-Identifier: GPL-3.0-or-later
"""Check assembled EMPTY FSCALE observation inventory; never a silicon verdict."""
import argparse,copy,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sha=lambda b:hashlib.sha256(b).hexdigest()

def verify(m):
 cases=[c for mod in m['modules'] for c in mod.get('cases',[]) if c['group']=='SKE'];assert len(cases)==1344
 by_name={c['name']:c for c in cases};assert len(by_name)==1344
 anchors=b''.join((((16383+n.bit_length()-1)<<64)|(n<<(64-n.bit_length()))).to_bytes(10,'little') for n in range(11,19))
 rows=[]
 for pair,(ta,tb) in enumerate([(3,0),(0,3),(3,3),(3,2),(2,3),(3,1),(1,3)]):
  for top in range(8):
   for pc in [0,2,3]:
    for rc in range(4):
     for masks in [63,62]:
      name=f'FSCALE-empty-pair{pair}-top{top}-pc{pc}-rc{rc}-m{masks}';c=by_name[name]
      cw=0xc0+masks+pc*256+rc*1024
      assert c['cw']==f'{cw:04X}' and not c['timing'] and c['capture']==0 and c['stack80']==[]
      data=bytes.fromhex(c['memory_le']);assert len(data)==94
      tags=sum((ta if slot==top else tb if slot==(top+1)%8 else 0)<<(slot*2) for slot in range(8))
      assert data[:6]==cw.to_bytes(2,'little')+((top<<11)|0x4500).to_bytes(2,'little')+tags.to_bytes(2,'little')
      expected_payload=bytearray(anchors)
      if ta==2 or tb==2:
       special={0:1,2:0x7fffc000000000000123,3:0x7fff8000000000000000}[pc]
       offset=0 if ta==2 else 10;expected_payload[offset:offset+10]=special.to_bytes(10,'little')
      assert data[6:14]==bytes.fromhex('4523451378560040') and data[14:]==expected_payload
      assert c['code']==['dd26','@mem_in+0','9b','d9 fd']
      code=bytes.fromhex(c['compiled_code_le']);assert len(code)==7 and code[4]==0x9b and code[:2]==bytes.fromhex('dd26') and code[-2:]==bytes.fromhex('d9fd')
      rows.append(dict(id=c['id'],name=name,compiled_sha256=sha(code)))
 return rows

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 raw=a.manifest.read_bytes();m=json.loads(raw);rows=verify(m)
 controls=['missing','wrong-PC','wrong-mask','wrong-op','wrong-tag','wrong-TOP','payload','wrong-IEM']
 for control in controls:
  bad=copy.deepcopy(m);cs=next(mod['cases'] for mod in bad['modules'] if mod['tag'].startswith('SKE'));c=cs[0]
  if control=='missing':cs.pop()
  elif control=='wrong-PC':c['cw']='03FF'
  elif control=='wrong-mask':c['cw']='00FE'
  elif control=='wrong-op':c['compiled_code_le']=c['compiled_code_le'][:-4]+'D9FE'
  else:
   data=bytearray.fromhex(c['memory_le']);index={'wrong-tag':4,'wrong-TOP':3,'payload':14,'wrong-IEM':0}[control];data[index]^=128 if control=='wrong-IEM' else 8 if control=='wrong-TOP' else 1;c['memory_le']=data.hex()
  try:verify(bad)
  except (AssertionError,KeyError):pass
  else:raise AssertionError('undetected '+control)
 sources=['tools/plan_scale_empty_observations.py','verification/probe_suite_cases.py','tools/build_8087_suite.py','diagnostics/suite_runner.asm']
 result=dict(schema='palim8087-scale-empty-native-plan-v1',passed=True,suite_id=m['suite_id'],manifest_sha256=sha(raw),cases=rows,corruption_controls_rejected=controls,hardware_executed=False,native_verdict='INCONCLUSIVE',source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},qualification='Own compiled input/CW/TOP/tags/payload/opcode inventory. IEM1, bounded no-WAIT recovery; includes excluded priority rows as raw observations only. No native answers or timing.')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=1344,controls=8)))
if __name__=='__main__':main()
