# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify raw-gap-33 PC24 retirement and both previously qualified FPATAN ranges."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT,MASK
from check_fpatan_pc24_middle import make
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc24_middle_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('reference','middle-sequencer','short-sequencer','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    ref=json.loads(a.reference.read_bytes());assert ref['passed'] and ref['counts']['archive']['square_cell']==160
    rows=[]; witness=next(r for r in ref['results'] if r['predicted']['previous']!=r['predicted']['square_cell']); x,y,cw=(int(witness[k],16) for k in ('x','y','control')); rows.append(make(0,x,y,cw,1,'gap33-borrow-witness'))
    for r in ref['results']:
        x,y,cw=(int(r[k],16) for k in ('x','y','control')); assert evaluate(x,y)==(int(r['predicted']['square_cell'],16),False); rows.append(make(len(rows),x,y,cw,len(rows)%2,r['source']))
    for r in ref['seeded']:
        assert r['fields_match'] and r['c1_match']; rows.append(make(len(rows),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']))
    assert len(rows)==3724;out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n');vec=out/'vectors.hex';write_fixture(vec,rows);one=out/'witness.hex';write_fixture(one,rows[:1]);
    controls=[]
    for label,record,evidence in [('middle',a.middle_sequencer,'fpatan-pc24-middle-20261204.json'),('short',a.short_sequencer,'fpatan-reduced-short-20261204.json')]:
        r=json.loads(record.read_bytes()); ev=json.loads((ROOT/'evidence'/evidence).read_bytes()); assert r['passed']; fixture=record.with_name('vectors.hex');assert sha(fixture)==r['fixture_sha256'];
        evidence_hashes=ev['evidence']; entry=next(v for k,v in evidence_hashes.items() if (k.replace(chr(92),'/').endswith('sequencer/result.json') or k.replace(chr(92),'/').endswith('sequencer-final/result.json'))); expected=entry if isinstance(entry,str) else entry['sha256']; assert sha(record)==expected
        controls.append((label,fixture,r['rows']))
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc24_middle_reference.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog'); vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH',''); tests=[]
    plan=[('gap33-active',1,1,vec,len(rows),False),('gap33-c1-disabled',1,0,vec,len(rows),False),*[(label+'-regression',1,1,fixture,n,False) for label,fixture,n in controls],('middle-disabled-witness',0,1,one,1,True)]
    for name,mid,c1,v,count,negative in plan:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}', '-Pround_c1_tb.FPATAN_SHORT=1',f'-Pround_c1_tb.FPATAN_MIDDLE={mid}','-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,rtl),str(bench)]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:]);r=subprocess.run([str(vvp),str(sim),'+vectors='+str(v),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;log=folder/'run.log';log.write_bytes(raw);found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and found and int(found[2])==count,(name,raw[-4000:])
        result=dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(found[1]) if found else 0,final_commits=int(found[3]) if found else 0,log_sha256=sha(log));tests.append(result);print(result,flush=True);sim.unlink()
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};report=dict(schema='palim8087-fpatan-pc24-gap33-sequencer-v1',passed=True,rows=len(rows),tests=tests,source_sha256=hashes,reference_sha256=sha(a.reference),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),middle_sequencer_sha256=sha(a.middle_sequencer),short_sequencer_sha256=sha(a.short_sequencer),original_chip_tested=False);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
