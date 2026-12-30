# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify raw-gap-33 PC64 retirement and previous FPATAN profiles."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT,MASK
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_gap33_reference import evaluate

def make(index,x,y,cw,seed,group):
    word,c1=evaluate(x,y); assert not c1 and cw>>8&3==3
    return make_record(index,dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=3,
        rc=cw>>10&3,cw=cw,prior_c1=seed,expected=word,flags=32,expected_c1=0,
        memory_width=0),True,True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('reference','vectoring','pc24-sequencer','middle-sequencer','short-sequencer','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    receipt=json.loads((ROOT/'evidence/fpatan-pc24-gap33-20261204.json').read_bytes())
    assert sha(a.reference)==receipt['evidence']['pc64-holdout/result.json']['sha256']
    ref=json.loads(a.reference.read_bytes());assert ref['passed']
    archive=ROOT/'evidence/fpatan-normalized-boundary-software.json'
    witnesses=json.loads(archive.read_bytes())['witnesses']
    x,y,cw=(int(witnesses[0][k],16) for k in ('x','y','control'))
    rows=[make(0,x,y,cw,1,'gap33-residual-witness')]
    counts={}
    for label,observed in [('holdout',ref['results']),('witnesses',witnesses),
                           ('vectoring',json.loads(a.vectoring.read_bytes())['results'])]:
        counts[label]=0
        for r in observed:
            x,y,cw=(int(r[k],16) for k in ('x','y','control'))
            v=evaluate(x,y)
            if cw>>8&3!=3 or v is None:continue
            assert v==(int(r['result'],16),False) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
            rows.append(make(len(rows),x,y,cw,len(rows)%2,label));counts[label]+=1
    assert counts==dict(holdout=3174,witnesses=8,vectoring=48),counts
    for r in ref['seeded']:
        assert r['fields_match'] and r['c1_match'] and evaluate(r['a'],r['b'])==(r['expected'],False)
        rows.append(make(len(rows),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']))
    assert len(rows)==3743
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    vec=out/'vectors.hex';write_fixture(vec,rows);one=out/'witness.hex';write_fixture(one,rows[:1])
    controls=[]
    for label,record,evidence in [('pc24-gap33',a.pc24_sequencer,'fpatan-pc24-gap33-20261204.json'),('middle',a.middle_sequencer,'fpatan-pc24-middle-20261204.json'),('short',a.short_sequencer,'fpatan-reduced-short-20261204.json')]:
        r=json.loads(record.read_bytes()); ev=json.loads((ROOT/'evidence'/evidence).read_bytes()); assert r['passed']; fixture=record.with_name('vectors.hex');assert sha(fixture)==r['fixture_sha256'];
        evidence_hashes=ev['evidence']; entry=next(v for k,v in evidence_hashes.items() if (k.replace(chr(92),'/').endswith('sequencer/result.json') or k.replace(chr(92),'/').endswith('sequencer-final/result.json'))); expected=entry if isinstance(entry,str) else entry['sha256']; assert sha(record)==expected
        controls.append((label,fixture,r['rows']))
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_gap33_reference.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog'); vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH',''); tests=[]
    plan=[('gap33-active',1,1,vec,len(rows),False),('gap33-c1-disabled',1,0,vec,len(rows),False),*[(label+'-regression',1,1,fixture,n,False) for label,fixture,n in controls],('pc64-disabled-witness',0,1,one,1,True)]
    for name,mid,c1,v,count,negative in plan:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}', '-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1',f'-Pround_c1_tb.FPATAN_PC64_GAP33={mid}','-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,rtl),str(bench)]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:]);r=subprocess.run([str(vvp),str(sim),'+vectors='+str(v),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;log=folder/'run.log';log.write_bytes(raw);found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and found and int(found[2])==count,(name,raw[-4000:])
        result=dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(found[1]) if found else 0,final_commits=int(found[3]) if found else 0,log_sha256=sha(log));tests.append(result);print(result,flush=True);sim.unlink()
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};report=dict(schema='palim8087-fpatan-pc64-gap33-sequencer-v1',passed=True,rows=len(rows),tests=tests,source_sha256=hashes,reference_sha256=sha(a.reference),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),vectoring_sha256=sha(a.vectoring),witnesses_sha256=sha(archive),pc24_sequencer_sha256=sha(a.pc24_sequencer),middle_sequencer_sha256=sha(a.middle_sequencer),short_sequencer_sha256=sha(a.short_sequencer),original_chip_tested=False);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
