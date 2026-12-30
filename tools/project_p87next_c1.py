# SPDX-License-Identifier: GPL-3.0-or-later
import argparse,json,sys,collections,hashlib
from pathlib import Path
root=Path(__file__).resolve().parents[1];sys.path[:0]=[str(root/'verification'),str(root/'tools')]
from build_storage import is_build_output
from probe_log_round_c1 import predict as log_predict
from log_range_reference import admitted as log_admitted
parser=argparse.ArgumentParser(description="Project C1 coverage, never label it a new physical capture")
for name in ("manifest","physical-comparison","physical-report","output"):
    parser.add_argument("--"+name,required=True,type=Path)
args=parser.parse_args()
if args.output.exists() or not is_build_output(args.output,root):
    parser.error("new own build output required")
receipt=json.loads(args.physical_report.read_bytes())
from arithmetic_reference import evaluate as arithmetic
from round_integer_reference import evaluate as frndint
from store_reference import convert_store
J=1<<63
m=args.manifest;p=args.physical_comparison
assert hashlib.sha256(m.read_bytes()).hexdigest()==receipt['manifest_sha256']
assert hashlib.sha256(p.read_bytes()).hexdigest()==receipt['capture_files_sha256']['comparison.json']
j=json.loads(p.read_bytes());cases={c['id']:c for c in json.loads(m.read_bytes())['modules'][0]['cases']}
def normal(v):return bool(v&J and 0<(v>>64&32767)<32767)
def classify(c,r):
 raw=bytes.fromhex(c['compiled_code_le'])
 if len(raw)<2:return None
 op,modrm=raw[:2];g=(modrm>>3)&7
 cw=int(c['cw'],16);pc=cw>>8&3;rc=cw>>10&3;masks=cw&63
 stack=[int(x,16) for x in c['stack80']]
 if op in (0xd8,0xdc,0xde) and modrm>=0xc0 and g in (0,1,4,5,6,7) and len(stack)>modrm%8 and normal(stack[0]) and normal(stack[modrm%8]):
  a,b=stack[0],stack[modrm%8]
  if g in (5,7):a,b=b,a
  data,tag,flags,rejected,inc=arithmetic({0:0,1:2,4:1,5:1,6:3,7:3}[g],a,b,pc,rc,masks)
  if rejected or flags&15:return None
  if flags&16:
   if not tag==2 or data>>64&32767 or not data&(J-1) or data&J or pc!=3 or not masks&16 or rc not in (0,3):return None
  elif not (tag==1 or tag==0 and data>>64&32767!=32766):return None
  dest='1' if op==0xdc else '0'
  if r['actual']['live'].get(dest)!=f'{data:020X}' or r['actual']['flags']!=flags:return None
  return inc
 if op==0xd9 and modrm==0xfc and stack and normal(stack[0]):
  data,tag,flags,rejected,inc,_=frndint(stack[0],rc,bool(masks&2))
  if rejected or flags&31 or r['actual']['live'].get('0')!=f'{data:020X}' or r['actual']['flags']!=flags:return None
  return inc
 if op==0xd9 and modrm in (0xf1,0xf9) and len(stack)==2 and log_admitted(stack[0],stack[1],modrm==0xf9,cw|32):
  data,inc=log_predict(stack[0],stack[1],modrm==0xf9,cw)
  if r['actual']['live'].get('0')==f'{data:020X}' and r['actual']['flags']==32:return inc
  return None
 fmt={(0xdf,2):0,(0xdf,3):0,(0xdb,2):1,(0xdb,3):1,(0xdf,7):2}.get((op,g)) if modrm<0xc0 else None
 if fmt is not None and stack and normal(stack[0]):
  data,flags,rejected,inc=convert_store(fmt,stack[0],0,rc)
  if rejected or flags&31 or flags!=r['actual']['flags']:return None
  return inc
 return None
rows=[]
for r in j['results']:
 c=cases[r['id']]
 old=(r['actual']['cc']>>9)&1;ref=(r['reference']['cc']>>9)&1
 projected=classify(c,r)
 rows.append(dict(id=r['id'],group=r['group'],name=r['name'],qualified=projected is not None,
     r2=old,reference=ref,projected=old if projected is None else int(projected)))
remaining=[r for r in rows if r['projected']!=r['reference']]
added=[r for r in rows if r['r2']==r['reference'] and r['projected']!=r['reference']]
corrected=[r for r in rows if r['r2']!=r['reference'] and r['projected']==r['reference']]
print('qualified',sum(r['qualified'] for r in rows),'corrected',len(corrected),'remaining',len(remaining),'new differences',len(added))
print('remaining',remaining,'added',added)
report=dict(schema='palim8087-round-c1-p87next-projection-v1',simulation_only=True,physical_r3_tested=False,
   manifest_sha256=hashlib.sha256(m.read_bytes()).hexdigest(),
   physical_comparison_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
   qualified=sum(r['qualified'] for r in rows),corrected=corrected,remaining=remaining,new_differences=added,rows=rows)
args.output.write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
