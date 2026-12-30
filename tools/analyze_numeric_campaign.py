# SPDX-License-Identifier: GPL-3.0-or-later
"""Contrast selected raw DOS observations with explicitly qualified project profiles."""
import argparse,hashlib,json,sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'verification'),str(ROOT/'tools')]
from analyze_8087_suite import analyze_directory
from fyl2xp1_zero_reference import evaluate as exact_log_zero
from remainder_reference import evaluate as remainder
from unnormal_dominant_reference import selected as dominant
sha=lambda b:hashlib.sha256(b).hexdigest()
GROUPS={'RDN','RMP','UAD','UMQ','LGX'}
CW_MASK=0x1fbf

def cc(sw):return ((sw>>14&1)<<3)|(sw>>8&7)
def cc_mask(mask):return ((mask&8)<<11)|((mask&7)<<8)
def unpack(im):return int.from_bytes(im[:2],'little'),int.from_bytes(im[2:4],'little'),int.from_bytes(im[4:6],'little'),[int.from_bytes(im[14+10*i:24+10*i],'little') for i in range(8)]

def expected(case):
 group=case['group'];im=bytes.fromhex(case['memory_le'])
 if group not in GROUPS or len(im)!=94:raise ValueError('unsupported group/context')
 cw,sw,tags,payloads=unpack(im);top=sw>>11&7;rawcc=cc(sw);known=15
 if cw!=int(case['cw'],16) or sw&0x8080 or sw&63:raise ValueError('numeric profile requires exact quiet input')
 result=dict(group=group,modelled=False,reason='product normalization unresolved',top=top,cw=cw,initial_tags=tags,initial_payloads=payloads.copy(),tags=tags,payloads=payloads.copy(),flags=0,cc=rawcc,cc_known=0)
 if group=='UMQ':
  if case['code']!=['dd26','@mem_in+0','9b','d8 c9']:raise ValueError('wrong product question recipe')
  return result
 if group=='UAD':
  if case['code'] not in [['dd26','@mem_in+0','9b','d8 c1'],['dd26','@mem_in+0','9b','d8 e1']]:raise ValueError('wrong sum recipe')
  value,tag,flags,unsupported,_=dominant(int(case['code'][-1]=='d8 e1'),payloads[0],payloads[1],cw>>8&3)
  if unsupported:result['reason']='sum outside exact dominant raw-PC-grid profile';return result
  result.update(modelled=True,reason='inferred exact dominant normalization; physical confirmation pending',cc_known=0)
  result['payloads'][0]=value;result['tags']=(tags&~(3<<(2*top)))|(tag<<(2*top));return result
 steps=1
 if group=='RMP':
  if len(case['code'])!=6 or case['code'][:2]!=['dd26','@mem_in+0'] or case['code'][3:]!=['9b','d9 f8','e2 fb'] or not case['code'][2].startswith('b9'):raise ValueError('wrong fixed-iteration FPREM recipe')
  steps=int.from_bytes(bytes.fromhex(case['code'][2][2:]),'little')
  if not 1<=steps<=522 or cw&63!=63:raise ValueError('unbounded or trapping FPREM loop')
 elif case['code']!=['dd26','@mem_in+0','9b','d9 f8']:raise ValueError('wrong one-step FPREM recipe')
 ta=tags>>(2*top)&3;tb=tags>>(2*((top+1)%8))&3;a,b=payloads[:2];flags=0
 for step in range(steps):
  value,tag,exc,unsupported,newcc,newknown,_=remainder(a,b,ta,tb,rawcc,known,cw>>4&1,cw>>1&1,cw&1,precision=cw>>8&3,rounding=cw>>10&3)
  if unsupported or exc&1:
   result.update(reason='FPREM outside qualified profile',excluded_at_iteration=step+1);return result
  flags|=exc
  if newknown:rawcc=newcc;known=newknown
  # The collector records raw CC after a D trap, but their native meaning
  # remains unresolved. Compare the unchanged operands and exception only.
  if exc&~cw&3:known=0
  else:a=value;ta=tag
 result.update(modelled=True,reason='selected documented/inferred FPREM profile; physical confirmation pending',flags=flags,cc=rawcc,cc_known=known,iterations=steps)
 result['payloads'][0]=a;result['tags']=(tags&~(3<<(2*top)))|(ta<<(2*top));return result

def compare_log_zero(case, row):
    cw = int(case['cw'], 16)
    if (case['code'] != ['d9 f9'] or len(case['stack80']) != 2 or case['memory_le']
            or case['capture'] or case['timing']):
        raise ValueError('wrong FYL2XP1 signed-zero recipe')
    x, y = (int(value, 16) for value in case['stack80'])
    word = exact_log_zero(x, y, (cw >> 8) & 3)
    if word is None:
        raise ValueError('signed-zero recipe outside the qualified domain')
    result = dict(id=case['id'], group='LGX', modelled=True, differences=[])
    if row['status'] != '00':
        return dict(result, comparison='not-evaluated', reason='timeout' if row['status']=='01' else 'recovery-failed')
    env, saved = (bytes.fromhex(row[key]) for key in ('env_le', 'save_le'))
    if env == bytes.fromhex('5aa5')*7 or saved == bytes.fromhex('5aa5')*47:
        return dict(result, comparison='not-evaluated', reason='snapshot sentinel retained')
    ecw, esw, etag, _ = unpack(env + bytes(80))
    scw, ssw, stag, registers = unpack(saved)
    checks = (
        ('pre-cleanup CW', ecw & CW_MASK, cw & CW_MASK),
        ('saved CW', scw & CW_MASK, 0x3ff & CW_MASK),
        ('pre-cleanup TOP and flags', esw & 0x383f, 0x3800),
        ('saved TOP and flags', ssw & 0x383f, 0x3800),
        ('environment tags', etag, 0x7fff),
        ('saved tags', stag, 0x7fff),
        ('signed zero ST0', registers[0], word),
    )
    result['differences'] = [dict(field=field, observed=f'{actual:X}', selected=f'{selected:X}')
                             for field, actual, selected in checks if actual != selected]
    return dict(result, comparison='mismatch' if result['differences'] else 'matches-selected-profile',
                observed_ST0=f'{registers[0]:020X}', observed_pre_cleanup_SW=f'{esw:04X}',
                observed_poll_SW=row['poll_sw'], BUSY_IR_compared=False)


def compare(case,row):
 if case['group']=='LGX':return compare_log_zero(case,row)
 want=expected(case);base=dict(id=case['id'],group=case['group'],modelled=want['modelled'],profile_reason=want['reason'],comparison='not-evaluated',differences=[])
 if row['status']!='00':base['reason']='timeout' if row['status']=='01' else 'recovery-failed';return base
 env=bytes.fromhex(row['env_le']);saved=bytes.fromhex(row['save_le'])
 if env==bytes.fromhex('5aa5')*7 or saved==bytes.fromhex('5aa5')*47:base['reason']='snapshot sentinel retained';return base
 ecw,esw,etags,_=unpack(env+bytes(80));scw,ssw,stags,payloads=unpack(saved);top=esw>>11&7;diff=[]
 def check(name,actual,expected,mask=None):
  if mask is not None:actual&=mask;expected&=mask
  if actual!=expected:diff.append(dict(field=name,observed=f'{actual:X}',selected=f'{expected:X}',mask=None if mask is None else f'{mask:X}'))
 check('pre-cleanup CW',ecw,want['cw'],CW_MASK);check('cleanup CW',scw,0x3ff,CW_MASK)
 check('environment TOP',top,want['top']);check('saved TOP',ssw>>11&7,want['top']);check('saved cleared exception flags',ssw,0,63)
 # FNCLEX/FLDCW before FNSAVE: flags/CW come from env_le, payloads from save_le.
 for i in range(1,8):check('logical payload '+str(i),payloads[i],want['initial_payloads'][i])
 keep=(~(3<<(2*want['top'])))&65535
 check('other environment tags',etags,want['initial_tags'],keep);check('other saved tags',stags,want['initial_tags'],keep)
 if want['modelled']:
  check('ST0',payloads[0],want['payloads'][0]);check('environment tags',etags,want['tags']);check('saved tags',stags,want['tags']);check('pre-cleanup exception flags',esw,want['flags'],63)
  check('defined CC',esw,cc_mask(want['cc']),cc_mask(want['cc_known']))
 base.update(comparison='mismatch' if diff else 'matches-selected-profile' if want['modelled'] else 'invariants-only',differences=diff,observed_ST0=f'{payloads[0]:020X}',observed_pre_cleanup_SW=f'{esw:04X}',observed_poll_SW=row['poll_sw'],observed_raw_CC=cc(esw),selected_raw_CC=want['cc'] if want['modelled'] else None,CC_defined_mask=want['cc_known'],raw_CC_difference=bool(want['modelled'] and cc(esw)!=want['cc']),BUSY_IR_compared=False)
 return base

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--origin',required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if out.exists() or out.is_relative_to(a.directory.resolve()) or out==a.manifest.resolve():p.error('new output outside immutable collection/manifest required')
 raw=a.manifest.read_bytes();m=json.loads(raw);collection=analyze_directory(a.directory,m,a.origin);inputs={c['id']:c for mod in m['modules'] for c in mod.get('cases',[]) if c['group'] in GROUPS}
 results=[]
 for mod in collection['modules']:
  for row in mod.get('raw_results',[]):
   if row['case'] in inputs:results.append(compare(inputs[row['case']],row))
 if len(results)!=len(inputs) or not results:raise ValueError('incomplete numeric observation inventory')
 sources=['tools/analyze_numeric_campaign.py','tools/analyze_8087_suite.py','tools/analyze_8087_probe.py','verification/remainder_reference.py','verification/unnormal_dominant_reference.py','verification/arithmetic_reference.py','verification/unnormal_dominant_observations.py','verification/unnormal_add_reference.py','verification/memory_reference.py','verification/compare_reference.py','verification/special_reference.py','verification/load_reference.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','verification/fyl2xp1_zero_reference.py']
 summary=dict(Counter(x['comparison'] for x in results));d=dict(schema='palim8087-selected-numeric-analysis-v1',suite_id=m['suite_id'],declared_origin=a.origin,hardware_origin_verified=False,numerical_pass=None,original_timing_qualified=False,manifest_sha256=sha(raw),raw_collection_complete=collection['complete'],raw_log_sha256=collection['log_sha256'],groups=sorted(GROUPS),cases=len(results),summary=summary,results=results,source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},qualification='Comparison to selected documented/inferred project profiles, never a physical8087 verdict. Unsupported sums/products/FPREM boundaries retain only non-target invariants. Arithmetic flags and original CW read before FNSTENV/CLEX recovery from env_le; post-clear payloads/tags/TOP from save_le. Unknown CC raw bits reported separately; B/IR and native clocks not compared. Original files remain immutable.')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(cases=len(results),summary=summary,hardware_origin_verified=False,numerical_pass=None)))
if __name__=='__main__':main()
