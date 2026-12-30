# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen-source original FSCALE NaN / FPREM C2 regression and negatives."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1];BASE='9b09979bbec805f9cb97e0d8da57b32f1780c833';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not is_build_output(out, ROOT) or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
 sources=sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'rtl').glob('*.sv'))+['sim/special_pair_tb.sv','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','tools/check_nan_c2.py']
 sources += ['tools/build_storage.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from scale_nan_remainder_c2_reference import remainder_vectors,scale_vectors
 fixtures={}
 for domain,gen in [('C2',remainder_vectors),('NaN',scale_vectors)]:
  rows=list(gen());path=out/(domain+'.hex');path.write_text(''.join(f'{r:0218x}\n' for r in rows),encoding='ascii',newline='\n');fixtures[domain]=(path,len(rows))
 S='rtl/palim8087_numeric_slice.sv';R='rtl/palim8087_remainder.sv'
 mutations=[('lose-complete-C2','C2',R,'if(a_infinity || b_denormal || b_unnormal)response_condition_mask<=4;',"if(1'b0)response_condition_mask<=4;"),
 ('invent-zero-divisor-C2','C2',R,'if(a_infinity || b_denormal || b_unnormal)response_condition_mask<=4;',"if(1'b1)response_condition_mask<=4;"),
 ('clear-before-exception-C2','C2',S,'completion_code<=2;commit_payload<=0;completion_condition_mask<=0;state<=METADATA;','completion_code<=2;commit_payload<=0;state<=METADATA;'),
 ('overwrite-undefined-CC','C2',S,'completion_condition_mask!=0 && !completion_exceptions[0]','completion_condition_mask!=0'),
 ('lose-NaN-I','NaN',S,'if(scale_nan_selected)begin\n                                completion_tag<=2;completion_exceptions<=1;','if(scale_nan_selected)begin\n                                completion_tag<=2;completion_exceptions<=0;'),
 ('write-unmasked-NaN','NaN',S,'if(!saved_masks[0])begin completion_code<=2;commit_payload<=0;state<=METADATA;end',"if(1'b0)begin completion_code<=2;commit_payload<=0;state<=METADATA;end"),
 ('choose-smaller-NaN','NaN',S,'scale_a_nan && operand_a[78:0]>operand_b[78:0]','scale_a_nan && operand_a[78:0]<operand_b[78:0]'),
 ('admit-NaN-tie','NaN',S,'wire scale_nan_selected=!scale_nan_tie &&',"wire scale_nan_selected=1'b1 &&")]
 jobs=[('current-C2','C2',None),('current-NaN','NaN',None),('prior-C2','C2','prior'),('prior-NaN','NaN','prior')]+[(n,d,(f,o,v)) for n,d,f,o,v in mutations]
 env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,domain,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];changed=[]
  if change:
   if change=='prior':
    for target in [S,R]:
     blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+target],cwd=ROOT);dest=folder/Path(target).name;dest.write_bytes(blob);rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(blob))
   else:
    target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));dest=folder/Path(target).name;dest.write_bytes(text.replace(old,new).encode());rtl=[dest if x==out/'source'/target else x for x in rtl];changed.append(sha(dest.read_bytes()))
  binary=folder/'sim.vvp';c=subprocess.run([str(iv),'-g2012','-s','special_pair_tb','-o',str(binary),*map(str,rtl),str(out/'source/sim/special_pair_tb.sv')],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  fixture,count=fixtures[domain];run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(count)],env=env,capture_output=True,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,domain=domain,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr),derived_source_sha256=changed)
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(x for x in raw.decode(errors='replace').splitlines() if 'FATAL' in x)
  else:
   match=re.search(rb'PASS special pair: (\d+) checks, (\d+) cases',raw);assert run.returncode==0 and match,raw.decode(errors='replace');row.update(checks=int(match[1]),cases=int(match[2]));assert row['cases']==count
  binary.unlink();steps.append(row);print(json.dumps(row),flush=True)
 result=dict(schema='palim8087-nan-c2-v1',passed=True,base_commit=BASE,steps=steps,mutations_rejected=8,prior_RTL_rejected_for_both_domains=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={p.name:sha(p.read_bytes()) for p,n in fixtures.values()},tools_sha256={p.name:sha(p.read_bytes()) for p in [iv,vvp]},hardware_executed=False,qualification='Own literal S-79 oracle/context bench. Complete masked C2 only for infinite dividend or unnormal/denormal divisor after existing priority checks. Canonical NaNs with normal finite pair or two NaNs, valid finite scale factor when ST0 is NaN. ZERO/EMPTY and excluded D/tie controls retained. All8 payloads, RAW CC/masks, IEM, five replies before metadata, no early ack or native timing claim.')
 (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
