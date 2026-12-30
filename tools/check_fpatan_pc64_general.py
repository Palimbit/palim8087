# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the common residue in the sequencer, including the tableless profile."""
import argparse,json,os,re,subprocess
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT,MASK
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_general_qualified_reference import evaluate,components,J

def make(index,x,y,cw,seed,group):
    word,c1=evaluate(x,y);assert cw>>8&3==3 and not c1
    return make_record(index,dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=3,
        rc=cw>>10&3,cw=cw,prior_c1=seed,expected=word,flags=32,expected_c1=0,memory_width=0),True,True)

def cubic_only(x,y):
    a,b=x&MASK,y&MASK;d=(x>>64)-(y>>64);q,t,s,n,_,_=components(a,b,d)
    q8=8*q+t;q8=q8&~1 if s else q8;den=12*J;te=t&~1 if s else t;off=2*int(bool(t&2)) if s else t&1
    num=((8*q+te)*3-off)*den-3*n*q8;den*=3;e=16383-d-s
    if num<8*J*den:e-=1;num*=2
    v=(num+4*den)//(8*den)
    if e==16383-d-s and s:v=min(q,v)
    if v>=2*J:v>>=1;e+=1
    return e<<64|v

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','holdout','shift-square','shift-product','d15','gap31-sequencer','table-sequencer','sub33-sequencer','pc64-sequencer','pc24-sequencer','middle-sequencer','short-sequencer','output','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    prior=json.loads((ROOT/'evidence/fpatan-pc64-gap31-20261206.json').read_bytes())
    assert sha(a.scout)==prior['evidence']['general-residue/result.json']['sha256'] and sha(a.holdout)==prior['evidence']['general-holdout-final/result.json']['sha256']
    scout=json.loads(a.scout.read_bytes());hold=json.loads(a.holdout.read_bytes())
    assert not scout['failures'] and hold['passed']
    square=json.loads(a.shift_square.read_bytes());product=json.loads(a.shift_product.read_bytes());d15=json.loads(a.d15.read_bytes());assert d15['passed']
    discriminating=square['results']+product['results']
    assert len(discriminating)==587 and all(r['result']==r['raw_even']!=r['full'] for r in discriminating)
    data=[r for r in scout['results'] if r['source']=='fresh']+hold['results']+discriminating+d15['results']
    seeds=hold['seeded']+d15['seeded']
    assert len(data)==6216+587+len(d15['results'])
    # Sensitivity to the small denominator term, in the newly admitted range.
    witness=next(r for r in data if (int(r['x'],16)&MASK)!=(int(r['y'],16)&MASK) and cubic_only(int(r['x'],16),int(r['y'],16))!=int(r['result'],16))
    x,y,cw=(int(witness[k],16) for k in ('x','y','control'));rows=[make(0,x,y,cw,1,'denominator-witness')]
    for r in data:
        x,y,cw=(int(r[k],16) for k in ('x','y','control'));assert evaluate(x,y)==(int(r['result'],16),False) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
        rows.append(make(len(rows),x,y,cw,len(rows)%2,r['source'] if 'source' in r else 'holdout'))
    for r in seeds:
        assert r['fields_match'] and r['c1_match'] and evaluate(r['a'],r['b'])==(r['expected'],False)
        rows.append(make(len(rows),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']))
    assert len(rows)==1+len(data)+len(seeds) and len(rows)<=16384
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    vec=out/'vectors.hex';write_fixture(vec,rows);one=out/'witness.hex';write_fixture(one,rows[:1])
    witness_shift=next(r for r in discriminating if r['gap']>=16)
    x,y,cw=(int(witness_shift[k],16) for k in ('x','y','control'));shift_vec=out/'witness-shift.hex';write_fixture(shift_vec,[make(0,x,y,cw,1,'raw-even-witness')])
    controls=[]
    for label,record,evidence in [('gap31',a.gap31_sequencer,'fpatan-pc64-gap31-20261206.json'),('table',a.table_sequencer,'fpatan-pc64-table-20261206.json'),('sub33',a.sub33_sequencer,'fpatan-sub33-20261204.json'),('pc64-gap33',a.pc64_sequencer,'fpatan-pc64-gap33-20261204.json'),('pc24-gap33',a.pc24_sequencer,'fpatan-pc24-gap33-20261204.json'),('middle',a.middle_sequencer,'fpatan-pc24-middle-20261204.json'),('short',a.short_sequencer,'fpatan-reduced-short-20261204.json')]:
        r=json.loads(record.read_bytes());ev=json.loads((ROOT/'evidence'/evidence).read_bytes());assert r['passed'];fixture=record.with_name('vectors.hex');assert sha(fixture)==r['fixture_sha256']
        entry=next(v for k,v in ev['evidence'].items() if k.replace(chr(92),'/').endswith(('sequencer/result.json','sequencer-final/result.json')))
        assert sha(record)==(entry if isinstance(entry,str) else entry['sha256'])
        controls.append((label,fixture,r['rows']))
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv'
    files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_general_qualified_reference.py']
    hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    # Other domains also qualify with tableless selected; retain both fast
    # profile regressions to catch priority changes.
    plan=[('general-active',1,1,1,vec,len(rows),False),('general-c1-disabled',1,1,0,vec,len(rows),False),
          ('general-tableless',1,0,1,vec,len(rows),False),
          *[(label+'-regression',1,1,1,fixture,n,False) for label,fixture,n in controls],
          *[(label+'-tableless',1,0,1,fixture,n,False) for label,fixture,n in controls[:2]],
          ('general-disabled',0,1,1,one,1,True),('general-cubic-negative',1,1,1,one,1,True),('general-normalized-product-negative',1,1,1,shift_vec,1,True)]
    tests=[]
    for name,gen,tables,c1,v,count,negative in plan:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl
        if name=='general-cubic-negative':
            original=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';changed=folder/original.name;raw=original.read_text(encoding='utf-8')
            old="denominator<=67'h60000000000000000+{32'd0,square_n};"
            assert raw.count(old)==1;changed.write_text(raw.replace(old,"denominator<=67'h60000000000000000;"),encoding='utf-8',newline='\n')
            sources=[changed if f==original else f for f in rtl]
        if name=='general-normalized-product-negative':
            original=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';changed=folder/original.name;raw=original.read_text(encoding='utf-8')
            old="product_multiplicand=raw_shift ? {q67[66:1],1'b0} : q67;"
            assert raw.count(old)==1;changed.write_text(raw.replace(old,"product_multiplicand=q67;"),encoding='utf-8',newline='\n')
            sources=[changed if f==original else f for f in rtl]
        cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}','-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1',f'-Pround_c1_tb.FPATAN_PC64_TABLE={tables}',f'-Pround_c1_tb.FPATAN_PC64_GAP31={tables}',f'-Pround_c1_tb.FPATAN_PC64_GENERAL={gen}','-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,sources),str(bench)]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:])
        r=subprocess.run([str(vvp),str(sim),'+vectors='+str(v),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;log=folder/'run.log';log.write_bytes(raw);m=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and m and int(m[2])==count,(name,raw[-4000:])
        result=dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(m[1]) if m else 0,final_commits=int(m[3]) if m else 0,log_sha256=sha(log));tests.append(result);print(result,flush=True);sim.unlink()
        if name=='general-c1-disabled':
            partial=dict(schema='palim8087-general-pin-input-v1',passed=True,scope='new vectors only',rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),tests=tests[:2])
            (out/'pin-input.json').write_text(json.dumps(partial,indent=2)+'\n',encoding='ascii',newline='\n')
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    report=dict(schema='palim8087-fpatan-pc64-general-sequencer-v1',passed=True,rows=len(rows),tests=tests,source_sha256=hashes,scout_sha256=sha(a.scout),holdout_sha256=sha(a.holdout),shift_square_sha256=sha(a.shift_square),shift_product_sha256=sha(a.shift_product),d15_sha256=sha(a.d15),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(vec),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
