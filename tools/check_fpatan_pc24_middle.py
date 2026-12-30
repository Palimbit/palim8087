# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the PC24 middle path, its predecessor, and the entire short path."""
import argparse,json,os,re,subprocess
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from check_round_c1 import make_record
from check_mister_p87next import ROOT,J,MASK
from check_fpatan_reduced_short import write_fixture,sha
from fpatan_pc24_middle_reference import CUT,evaluate


def make(index,x,y,cw,seed,group):
    result,c1=evaluate(x,y); assert not c1 and cw>>8&3==0
    return make_record(index,dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=0,rc=cw>>10&3,cw=cw,
       prior_c1=seed,expected=result,flags=32,expected_c1=0,memory_width=0),True,True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('scout','threshold','holdout','archive','vectoring','short-sequencer','output','iverilog-bin'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    receipt=json.loads((ROOT/'evidence/fpatan-reduced-short-20261204.json').read_bytes()); assert sha(a.scout)==receipt['evidence']['pc24-middle-scout-final/result.json']['sha256']; assert sha(a.threshold)==receipt['evidence']['pc24-middle-threshold/result.json']['sha256']; assert sha(a.short_sequencer)==receipt['evidence']['sequencer-final/result.json']['sha256'];
    sources=[('scout',a.scout),('threshold',a.threshold),('holdout',a.holdout),('legacy',a.archive),('vectoring',a.vectoring)]; hold=json.loads(a.holdout.read_bytes()); assert hold['passed']; rows=[]; counts={}; first=None
    for name,file in sources:
        observed=json.loads(file.read_bytes())['results']; counts[name]=0
        for r in observed:
            x,y,cw=(int(r[k],16) for k in ('x','y','control')); value=evaluate(x,y)
            if cw>>8&3!=0 or value is None:continue
            assert int(r['result'],16)==value[0] and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            q=((y&MASK)<<26)//(x&MASK)
            if first is None and q>CUT and q&1:first=(x,y,cw)
            rows.append((x,y,cw,len(rows)%2,name)); counts[name]+=1
    assert first; fixtures=[make(0,*first,1,'threshold-witness')]
    for x,y,cw,seed,group in rows:fixtures.append(make(len(fixtures),x,y,cw,seed,group))
    for r in hold['seeded']:
        assert r['fields_match'] and r['c1_match']; fixtures.append(make(len(fixtures),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']))
    assert len(fixtures)<16384; out.mkdir(parents=True); (out/'rows.json').write_text(json.dumps(fixtures,indent=2)+'\n',encoding='ascii',newline='\n'); vec=out/'vectors.hex'; write_fixture(vec,fixtures); one=out/'witness.hex'; write_fixture(one,fixtures[:1])
    old=json.loads(a.short_sequencer.read_bytes()); short_vec=a.short_sequencer.with_name('vectors.hex'); assert old['passed'] and sha(short_vec)==old['fixture_sha256'];
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']; bench=ROOT/'sim/round_c1_tb.sv'; files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc24_middle_reference.py']; hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}; iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog'); vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp'); env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH',''); tests=[]
    for name,mid,short,c1,v,count,neg in [('middle-active',1,1,1,vec,len(fixtures),False),('middle-c1-disabled',1,1,0,vec,len(fixtures),False),('short-regression-both-active',1,1,1,short_vec,old['rows'],False),('middle-disabled-witness',0,1,1,one,1,True)]:
        folder=out/name; folder.mkdir(); sim=folder/'sim.vvp'; cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}',f'-Pround_c1_tb.FPATAN_SHORT={short}',f'-Pround_c1_tb.FPATAN_MIDDLE={mid}','-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,rtl),str(bench)]; r=subprocess.run(cmd,env=env,capture_output=True,timeout=120); (folder/'compile.log').write_bytes(r.stdout+r.stderr); assert not r.returncode,(name,r.stderr[-3000:]); r=subprocess.run([str(vvp),str(sim),'+vectors='+str(v),'+count='+str(count)],env=env,capture_output=True,timeout=3600); raw=r.stdout+r.stderr; log=folder/'run.log';log.write_bytes(raw); found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if neg:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and found and int(found[2])==count,(name,raw[-3000:])
        result=dict(name=name,cases=count,expected_negative=neg,exit=r.returncode,checks=int(found[1]) if found else 0,final_commits=int(found[3]) if found else 0,log_sha256=sha(log)); tests.append(result);print(result,flush=True);sim.unlink()
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}; report=dict(schema='palim8087-fpatan-pc24-middle-sequencer-v1',passed=True,reference_counts=counts,seeded_count=len(hold['seeded']),rows=len(fixtures),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),inputs_sha256={n:sha(f) for n,f in sources},source_sha256=hashes,short_sequencer_sha256=sha(a.short_sequencer),tests=tests,original_chip_tested=False,default_enabled=False); (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')

if __name__=='__main__':main()
