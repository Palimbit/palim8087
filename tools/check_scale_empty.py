# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify bounded FSCALE EMPTY handling against a literal specification table."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];BASE='3b9e710f6f3327596b20e078c8177c64549751ee';sha=lambda b:hashlib.sha256(b).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();out=a.output.resolve()
 if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new own build output required')
 out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else '';iv=a.iverilog_bin.resolve()/('iverilog'+suffix);vvp=iv.with_name('vvp'+suffix)
 sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))+['sim/scale_empty_tb.sv','verification/scale_empty_reference.py','tools/check_scale_empty.py']
 for s in sources:
  dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
 sys.path.insert(0,str(out/'source/verification'));from scale_empty_reference import vectors
 rows=list(vectors());assert len(rows)==28672;fixture=out/'vectors.hex';fixture.write_text(''.join(f'{x:08x}\n' for x in rows),encoding='ascii',newline='\n')
 path='rtl/palim8087_numeric_slice.sv';text=(out/'source'/path).read_text();start=text.index('                                else if(top_tag!=2 &&');end=text.index('                                end else begin completion_code<=1;',start);block=text[start:end]
 assert block.count('if(control_word[0])state<=WRITE_REQUEST;')==1
 mutations=[('omit-empty-A',block,block.replace('top_tag!=2 &&','top_tag!=3 && top_tag!=2 &&')),
 ('admit-special-partner',block,block.replace('top_tag!=2 && tag_word[2*scale_slot +: 2]!=2',"1'b1")),
 ('ignore-I-mask',block,block.replace('if(control_word[0])',"if(1'b1)")),
 ('lose-I-flag',block,block.replace('completion_exceptions<=1;','completion_exceptions<=0;')),
 ('wrong-indefinite-tag',block,block.replace('completion_tag<=2;','completion_tag<=1;')),
 ('lose-indefinite-payload',block,block.replace('indefinite_result<=1;','indefinite_result<=0;')),
 ('skip-indefinite-writes',block,block.replace('if(control_word[0])state<=WRITE_REQUEST;','if(control_word[0])state<=METADATA;')),
 ('read-retained-empty',block,block.replace('if(control_word[0])state<=WRITE_REQUEST;','if(control_word[0])state<=READ_REQUEST;')),
 ('lose-zero-priority','scale_begin && (top_tag==1 || tag_word[2*scale_slot +: 2]==1)',"1'b0 && scale_begin && (top_tag==1 || tag_word[2*scale_slot +: 2]==1)"),
 ('overwrite-ST1','original_top<=stack_top;destination<=stack_top;source_slot<=scale_slot;','original_top<=stack_top;destination<=scale_slot;source_slot<=scale_slot;')]
 jobs=[('current',None),('prior-slice','prior')]+[(n,(o,v)) for n,o,v in mutations];env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');steps=[]
 for name,change in jobs:
  folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')];mutant=None
  if change:
   if change=='prior':blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+path],cwd=ROOT)
   else:
    old,new=change;assert old!=new and text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
   mutant=folder/Path(path).name;mutant.write_bytes(blob);rtl=[mutant if f==out/'source'/path else f for f in rtl]
  binary=folder/'sim.vvp';command=[str(iv),'-g2012','-s','scale_empty_tb','-o',str(binary),*map(str,rtl),str(out/'source/sim/scale_empty_tb.sv')]
  c=subprocess.run(command,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(c.stdout+c.stderr);assert c.returncode==0,str(folder/'compile.log')
  run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))],capture_output=True,env=env,timeout=600);raw=run.stdout+run.stderr;(folder/'run.log').write_bytes(raw)
  row=dict(name=name,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(raw),compile_log_sha256=sha(c.stdout+c.stderr))
  if change:
   assert run.returncode!=0 and b'FATAL' in raw and b'timeout' not in raw and b'partial write target' not in raw and b'watchdog' not in raw,'undetected '+name
   row['failure']=next(l for l in raw.decode(errors='replace').splitlines() if 'FATAL' in l);row['derived_source_sha256']=sha(mutant.read_bytes())
  else:
   m=re.search(rb'PASS scale empty: (\d+) checks, (\d+) cases',raw);assert run.returncode==0 and m,raw.decode(errors='replace');row['checks']=int(m[1]);row['cases']=int(m[2]);assert row['cases']==28672
  steps.append(row);assert binary.resolve().is_relative_to(out);binary.unlink();print(json.dumps(row),flush=True)
 d=dict(schema='palim8087-scale-empty-v1',passed=True,base_commit=BASE,steps=steps,mutants_rejected=len(mutations),exact_prior_slice_rejected=True,source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixtures_sha256={'vectors.hex':sha(fixture.read_bytes())},tools_sha256={f.name:sha(f.read_bytes()) for f in [iv,vvp]},hardware_executed=False,qualification='Own literal Intel S-79 stack table and preserved zero-tag priority. Only EMPTY+VALID/EMPTY admitted; SPECIAL partner remains excluded pending D/I. All4096 controls,7 tag pairs,retained payload classes/TOP,sticky flags/IEM,exact five-word indefinite writes,no payload reads,pauses/held reply/pointers and INIT with fresh payload. No native clock/CPU/chip evidence or external microcode copied.')
 (out/'result.json').write_text(json.dumps(d,indent=2)+'\n',encoding='utf-8',newline='\n')
if __name__=='__main__':main()
