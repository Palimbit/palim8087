# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate compiled reduced-PC unnormal/zero probes without a chip verdict."""
import argparse,copy,hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sha=lambda b:hashlib.sha256(b).hexdigest()
def verify(m):
 cases=[c for mod in m['modules'] for c in mod.get('cases',[]) if c['group']=='UZP'];assert len(cases)==1536
 by_name={c['name']:c for c in cases};assert len(by_name)==1536;rows=[]
 for leading in [1,23,24,52,53,63]:
  for exponent in [leading+1,16383]:
   for pc in [0,2]:
    unit=2**(64-{0:24,2:53}[pc]);maxsig=2**(64-leading)-1;coarse=(maxsig-maxsig%unit) or 2**(63-leading)
    for neighbor in range(2):
     for sign in range(2):
      for reverse in range(2):
       for label,op in [('FADD','D8C1'),('FSUB','D8E1')]:
        for rc in range(4):
         name=f'exact-PC-lz{leading}-exp{exponent}-pc{pc}-n{neighbor}-s{sign}-rev{reverse}-{label}-rc{rc}';c=by_name[name]
         x=sign*2**79+exponent*2**64+coarse+neighbor;z=(rc//2)*2**79
         assert c['cw']==f'{0xff+pc*256+rc*1024:04X}' and c['capture']==0 and not c['timing']
         assert c['stack80']==[f'{v:020X}' for v in ([z,x] if reverse else [x,z])]
         assert c['memory_le']=='' and c['compiled_code_le']==op
         rows.append(dict(id=c['id'],name=name,compiled_code_sha256=sha(bytes.fromhex(op))))
 return rows
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--manifest',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 raw=a.manifest.read_bytes();m=json.loads(raw);rows=verify(m);controls=['missing-case','wrong-PC','unmasked','wrong-op','normalize','wrong-order','missing-neighbour','wrong-RC']
 for name in controls:
  bad=copy.deepcopy(m);cases=next(mod['cases'] for mod in bad['modules'] if mod['tag'].startswith('UZP'));c=cases[0]
  if name=='missing-case':cases.pop()
  elif name=='wrong-PC':c['cw']='03FF'
  elif name=='unmasked':c['cw']='00FE'
  elif name=='wrong-op':c['compiled_code_le']='D8C9'
  elif name=='normalize':c['stack80'][0]='00018000000000000000'
  elif name=='wrong-order':c['stack80'].reverse()
  elif name=='missing-neighbour':c['name']=c['name'].replace('-n0-','-n1-')
  elif name=='wrong-RC':c['cw']='0CFF'
  try:verify(bad)
  except (AssertionError,KeyError):pass
  else:raise AssertionError('undetected '+name)
 sources=['tools/plan_unnormal_exact_pc_observations.py','verification/probe_suite_cases.py','tools/build_8087_suite.py','diagnostics/suite_runner.asm']
 d=dict(schema='palim8087-unnormal-exact-pc-native-plan-v1',passed=True,suite_id=m['suite_id'],manifest_sha256=sha(raw),cases=rows,corruption_controls_rejected=controls,hardware_executed=False,native_verdict='INCONCLUSIVE',source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},qualification='Compiled input/opcode/CW/order/neighbor inventory only; includes unimplemented inexact rows as observations. All masks and IEM set, no original result, flags, cycles or physical latency embedded.')
 out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,cases=1536,controls=8)))
if __name__=='__main__':main()
