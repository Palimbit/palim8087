# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal capture fixtures and corruptions for pre-cleanup flags/post-cleanup payload analysis."""
import argparse,copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'tools'),str(ROOT/'verification')]
from analyze_numeric_campaign import compare,expected
from build_storage import is_build_output
from analyze_8087_suite import analyze_module,FIELDS
from scale_nan_remainder_c2_reference import image
sha=lambda b:hashlib.sha256(b).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out,ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);checks=0;fixtures=[];faults=[]
 def require(value,message):
  nonlocal checks
  checks+=1
  if not value:raise AssertionError(message)
 def capture(group,a,b,cw,data,flags,outcc,ta=0,tb=0,outtag=0,prior=0,iterations=1):
  im=image(a,b,ta,tb,3,cw,prior,0);tags=int.from_bytes(im[4:6],'little');tags=(tags&~(3<<6))|(outtag<<6)
  sw=(3<<11)|((outcc&8)<<11)|((outcc&7)<<8)|flags
  env=bytearray(im[:14]);env[:2]=cw.to_bytes(2,'little');env[2:4]=sw.to_bytes(2,'little');env[4:6]=tags.to_bytes(2,'little')
  saved=bytearray(im);saved[:14]=env;saved[:2]=(0x3ff).to_bytes(2,'little');saved[2:4]=(sw&~0x80bf).to_bytes(2,'little');saved[14:24]=data.to_bytes(10,'little')
  op='d8 c1' if group=='UAD' else 'd8 c9' if group=='UMQ' else 'd9 f8';code=['dd26','@mem_in+0','9b',op]
  if group=='RMP':code=['dd26','@mem_in+0','b9'+iterations.to_bytes(2,'little').hex(),'9b','d9 f8','e2 fb']
  case=dict(id='0001',group=group,name='literal',memory_le=im.hex().upper(),cw=f'{cw:04X}',crc16='8087',capture=0,code=code,timing=False)
  row=dict(case='0001',crc16='8087',cw=f'{cw:04X}',poll_sw=f'{sw:04X}',status='00',pit_start='FFFF',pit_end='FFFF',env_le=env.hex().upper(),save_le=saved.hex().upper(),memory_le='')
  return case,row
 one=0x3fff8000000000000000
 minimum=0x00018000000000000000
 examples=[
  ('PC24-cleanup-CW','UAD',0x40004000000000000000,0x3ffc8000000000000000,0x00ff,0x40004800000000000000,0,0,0,0,0,0,1,'matches-selected-profile'),
  ('PC53-cleanup-CW','UAD',0x40004000000000000000,0x3ffc8000000000000000,0x02ff,0x40004800000000000000,0,0,0,0,0,0,1,'matches-selected-profile'),
  ('raw-half-bit-excluded','UAD',0x40004000000000000000,0x3fe88000000000000000,0x00ff,one,32,15,0,0,0,0,1,'invariants-only'),
  ('D-U-masked','RDN',1,minimum,0x03ff,1,18,0,2,0,2,13,1,'matches-selected-profile'),
  ('D-before','RDN',1,one,0x03fd,1,2,13,2,0,2,13,1,'matches-selected-profile'),
  ('U-after-wrap','RDN',1,minimum,0x03ef,0x5fc28000000000000000,18,0,2,0,0,13,1,'matches-selected-profile'),
  ('unnormal-tiny-U-only','RDN',0x00010000000000000001,minimum,0x03ff,1,16,0,0,0,2,13,1,'matches-selected-profile'),
  ('fixed-loop-after-completion','RMP',0x40028000000000000000,0x4000c000000000000000,0x03ff,0x40008000000000000000,0,1,0,0,0,0,2,'matches-selected-profile'),
  ('partial-unknown-raw-CC','RMP',0x00418000000000000000,0x00018000000000000000,0x03ff,0,0,15,0,0,1,0,1,'matches-selected-profile'),
  ('product-question','UMQ',0x3fff4000000000000000,one,0x03ff,one,32,15,0,0,0,0,1,'invariants-only'),
  ('D-copy-past-minimum','RDN',1,0x00028000000000000000,0x03ef,(1<<64)|1,2,0,2,0,0,13,1,'matches-selected-profile'),
  ('D-gradual-P-after','RDN',(1<<79)|(1<<39)|1,minimum,0x00df,(1<<79)|(1<<40),50,0,2,0,2,13,1,'matches-selected-profile')]
 for name,group,a,b,cw,data,flags,code,ta,tb,tag,prior,iterations,want in examples:
  case,row=capture(group,a,b,cw,data,flags,code,ta,tb,tag,prior,iterations);answer=compare(case,row);require(answer['comparison']==want,(name,answer));fixtures.append(dict(name=name,case=case,row=row,comparison=answer))
 # Literal fields are parsed through the real CSV/manifest reader before comparison.
 case,row=fixtures[0]['case'],fixtures[0]['row'];manifest=dict(suite_id='1234567890ABCDEF');module=dict(tag='UAD00',case_count=1,cases=[case])
 header='PALIM8087_SUITE_V1,1234567890ABCDEF,UAD00,0001,1000,0300,0022'
 text=header+'\n'+','.join(FIELDS)+'\n'+','.join(row[k] for k in FIELDS)+'\n';(out/'literal.TXT').write_text(text,encoding='ascii',newline='\n')
 parsed=analyze_module(text,manifest,module);require(compare(case,parsed['raw_results'][0])['comparison']=='matches-selected-profile','actual parser integration')
 for name,bad in [('CRC',text.replace(',8087,',',0000,')),('suite',text.replace('1234567890ABCDEF','0000000000000000')),('duplicate',text+','.join(row[k] for k in FIELDS)+'\n'),('truncated-save',text.replace(row['save_le'],row['save_le'][:-2])),('CW',text.replace(',00FF,',',03FF,'))]:
  try:analyze_module(bad,manifest,module)
  except ValueError:faults.append(name)
  else:raise AssertionError('accepted parser fault '+name)
 # Each non-target payload must be protected even when the numeric profile is excluded.
 for slot in range(1,8):
  case=fixtures[2]['case'];row=copy.deepcopy(fixtures[2]['row']);raw=bytearray.fromhex(row['save_le']);raw[14+10*slot]^=1;row['save_le']=raw.hex().upper();require(compare(case,row)['comparison']=='mismatch','non-target'+str(slot));faults.append('non-target'+str(slot))
 for name,field,offset,mask in [('ST0','save_le',14,1),('env-flags','env_le',2,2),('saved-flags','save_le',2,32),('env-CW','env_le',0,1),('cleanup-CW','save_le',1,1),('env-TOP','env_le',3,8),('saved-TOP','save_le',3,8),('env-tag','env_le',4,1),('saved-tag','save_le',4,1)]:
  case=fixtures[3]['case'];row=copy.deepcopy(fixtures[3]['row']);raw=bytearray.fromhex(row[field]);raw[offset]^=mask;row[field]=raw.hex().upper();require(compare(case,row)['comparison']=='mismatch',name);faults.append(name)
 # Unknown CC are reported raw but do not become a false mismatch; defined C2 does.
 answer=fixtures[8]['comparison'];require(answer['raw_CC_difference'] and answer['CC_defined_mask']==4,'partial raw/known separation')
 case=fixtures[8]['case'];row=copy.deepcopy(fixtures[8]['row']);raw=bytearray.fromhex(row['env_le']);raw[3]^=4;row['env_le']=raw.hex().upper();require(compare(case,row)['comparison']=='mismatch','defined C2');faults.append('defined-C2')
 # D before publication also leaves the original raw CC unqualified.
 case=fixtures[4]['case'];row=copy.deepcopy(fixtures[4]['row'])
 raw=bytearray.fromhex(row['env_le']);raw[3]&=~4;row['env_le']=raw.hex().upper()
 answer=compare(case,row)
 require(answer['comparison']=='matches-selected-profile' and answer['raw_CC_difference'] and answer['CC_defined_mask']==0,
         'D trap raw CC difference remains visible without qualifying it')
 # B/IR are unresolved here, and reserved CW6/SW6 are outside the masks.
 for field,offset,mask in [('env_le',3,128),('env_le',2,128),('env_le',2,64),('env_le',0,64),('save_le',2,64),('save_le',0,64)]:
  case=fixtures[3]['case'];row=copy.deepcopy(fixtures[3]['row']);raw=bytearray.fromhex(row[field]);raw[offset]^=mask;row[field]=raw.hex().upper();require(compare(case,row)['comparison']=='matches-selected-profile','undefined/reserved bits masked')
 for status in ['01','03']:
  row=copy.deepcopy(fixtures[3]['row']);row['status']=status;require(compare(fixtures[3]['case'],row)['comparison']=='not-evaluated','failed collection not numerical mismatch')
 row=copy.deepcopy(fixtures[3]['row']);row['env_le']='5AA5'*7;require(compare(fixtures[3]['case'],row)['comparison']=='not-evaluated','sentinel not a numerical answer')
 for index,edit in [(0,('code',['dd26','@mem_in+0','9b','d8 c9'])),(7,('code',['dd26','@mem_in+0','b90000','9b','d9 f8','e2 fb'])),(9,('code',['dd26','@mem_in+0','9b','d8 c1']))]:
  case=copy.deepcopy(fixtures[index]['case']);case[edit[0]]=edit[1]
  try:expected(case)
  except ValueError:faults.append('recipe'+str(index))
  else:raise AssertionError('accepted malformed recipe')
 raw=(json.dumps(fixtures,indent=2)+'\n').encode();(out/'literal-fixtures.json').write_bytes(raw)
 sources=['tools/check_numeric_campaign_analysis.py','tools/build_storage.py','tools/analyze_numeric_campaign.py','tools/analyze_8087_suite.py','tools/analyze_8087_probe.py','verification/remainder_reference.py','verification/rounding_reference.py','verification/unnormal_dominant_reference.py','verification/arithmetic_reference.py','verification/unnormal_dominant_observations.py','verification/unnormal_add_reference.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py']
 for s in sources:
  q=out/'source'/s;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 d=dict(passed=True,schema='palim8087-numeric-campaign-analysis-check-v1',literal_profiles=len(fixtures),checks=checks,corruptions_rejected=faults,fixtures_sha256={'literal-fixtures.json':sha(raw),'literal.TXT':sha((out/'literal.TXT').read_bytes())},source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},hardware_executed=False,numerical_oracle=False,qualification='Literal input/output fixtures check extraction/qualification, not core arithmetic. Pre-cleanup flags/CW separated from post-clear saved payloads; before-D and wrapped U, unnormal U, fixed loop after C2 clear, partial unknown/raw CC, unmodelled sums/products and non-target invariants. Parser and corruptions checked, origin and native clocks never certified.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,checks=checks,literal_profiles=len(fixtures),faults=len(faults))))
if __name__=='__main__':main()
