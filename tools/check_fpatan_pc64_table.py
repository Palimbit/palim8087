# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the measured PC64 raw gap31/32 residue table and earlier profiles."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT,MASK
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_sub33_threshold_reference import evaluate

def make(index,x,y,cw,seed,group):
    pc=cw>>8&3;word,c1=evaluate(x,y);assert pc==3 and not c1
    return make_record(index,dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=pc,
        rc=cw>>10&3,cw=cw,prior_c1=seed,expected=word,flags=32,expected_c1=0,
        memory_width=0),True,True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('reference','seeded','sub33-sequencer','pc64-sequencer','pc24-sequencer','middle-sequencer','short-sequencer','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    evidence=json.loads((ROOT/'evidence/fpatan-sub33-20261204.json').read_bytes())
    assert sha(a.reference)==evidence['evidence']['pc64-table/result.json']['sha256']
    ref=json.loads(a.reference.read_bytes());seeded=json.loads(a.seeded.read_bytes())
    assert ref['passed'] and seeded['passed'] and seeded['table_sha256']==sha(a.reference)
    rows=[]
    witnesses={}
    # A jam-sensitive d32 witness is also the cancellation/retirement control.
    for gap in (32,31):
        obs=next(r for r in (seeded['sensitive'] if gap==32 else ref['results']) if r['gap']==gap)
        x,y,cw=(int(obs[k],16) for k in ('x','y','control'))
        witnesses[gap]=make(len(rows),x,y,cw,1,'table-witness')
        rows.append(witnesses[gap])
    for r in ref['results']:
        x,y,cw=(int(r[k],16) for k in ('x','y','control'));v=evaluate(x,y)
        assert v==(int(r['result'],16),False) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
        rows.append(make(len(rows),x,y,cw,len(rows)%2,r['source']))
    for r in seeded['seeded']:
        assert r['fields_match'] and r['c1_match'] and evaluate(r['a'],r['b'])==(r['expected'],False)
        rows.append(make(len(rows),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']))
    assert len(rows)==4389+seeded['cases']+2 and len(rows)<=16384
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    vec=out/'vectors.hex';write_fixture(vec,rows)
    one=out/'witness-d32.hex';write_fixture(one,[witnesses[32]])
    two=out/'witness-d31.hex';write_fixture(two,[witnesses[31]])
    controls=[]
    for label,record,evidence in [('sub33',a.sub33_sequencer,'fpatan-sub33-20261204.json'),('pc64-gap33',a.pc64_sequencer,'fpatan-pc64-gap33-20261204.json'),('pc24-gap33',a.pc24_sequencer,'fpatan-pc24-gap33-20261204.json'),('middle',a.middle_sequencer,'fpatan-pc24-middle-20261204.json'),('short',a.short_sequencer,'fpatan-reduced-short-20261204.json')]:
        r=json.loads(record.read_bytes()); ev=json.loads((ROOT/'evidence'/evidence).read_bytes()); assert r['passed']; fixture=record.with_name('vectors.hex');assert sha(fixture)==r['fixture_sha256'];
        evidence_hashes=ev['evidence']; entry=next(v for k,v in evidence_hashes.items() if (k.replace(chr(92),'/').endswith('sequencer/result.json') or k.replace(chr(92),'/').endswith('sequencer-final/result.json'))); expected=entry if isinstance(entry,str) else entry['sha256']; assert sha(record)==expected
        controls.append((label,fixture,r['rows']))
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_sub33_threshold_reference.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog'); vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH',''); tests=[]
    plan=[('table-active',1,1,vec,len(rows),False),('table-c1-disabled',1,0,vec,len(rows),False),*[(label+'-regression',1,1,fixture,n,False) for label,fixture,n in controls],('table-disabled-d32',0,1,one,1,True),('table-disabled-d31',0,1,two,1,True),('table-jammed-negative',1,1,one,1,True)]
    for name,mid,c1,v,count,negative in plan:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl
        if name=='table-jammed-negative':
            original=ROOT/'rtl/palim8087_arithmetic.sv'
            changed=folder/original.name;raw=original.read_text(encoding='utf-8')
            assert raw.count('assign response_divide_tail=quotient[2:0];')==1
            changed.write_text(raw.replace('assign response_divide_tail=quotient[2:0];','assign response_divide_tail=magnitude[2:0];'),encoding='utf-8',newline='\n')
            sources=[changed if f==original else f for f in rtl]
        cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}', '-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1',f'-Pround_c1_tb.FPATAN_PC64_TABLE={mid}','-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,sources),str(bench)]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:]);r=subprocess.run([str(vvp),str(sim),'+vectors='+str(v),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;log=folder/'run.log';log.write_bytes(raw);found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and found and int(found[2])==count,(name,raw[-4000:])
        result=dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(found[1]) if found else 0,final_commits=int(found[3]) if found else 0,log_sha256=sha(log));tests.append(result);print(result,flush=True);sim.unlink()
        if name=='table-c1-disabled':
            partial=dict(schema='palim8087-table-pin-input-v1',passed=True,scope='new vectors only',rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),tests=tests[:2])
            (out/'pin-input.json').write_text(json.dumps(partial,indent=2)+'\n',encoding='ascii',newline='\n')
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};report=dict(schema='palim8087-fpatan-pc64-table-sequencer-v1',passed=True,rows=len(rows),tests=tests,source_sha256=hashes,reference_sha256=sha(a.reference),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),seeded_sha256=sha(a.seeded),sub33_sequencer_sha256=sha(a.sub33_sequencer),pc64_sequencer_sha256=sha(a.pc64_sequencer),pc24_sequencer_sha256=sha(a.pc24_sequencer),middle_sequencer_sha256=sha(a.middle_sequencer),short_sequencer_sha256=sha(a.short_sequencer),original_chip_tested=False);(out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
