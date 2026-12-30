# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate PC64 raw-gap14 vectoring and regress shared d15/residue paths."""
import argparse,json,os,re,subprocess
from collections import Counter
from pathlib import Path
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_d14_vectoring_reference import x_round
from fpatan_pc64_d14_qualified_reference import J,MASK,evaluate,vector
from fpatan_pc64_fixed_vector_corrected_reference import evaluate as corrected_vector
from probe_fpatan_pc64_d14_holdout import angle_word

LATENCY={(15,):221,(14,):223,(14,15):224}


def even_x(a,b,shift):
    z=(a<<shift)+b;carry=int(z>=2*J<<shift);scale=1<<(shift+carry)
    q,t=divmod(z,scale);return (q+int(2*t>scale or (2*t==scale and q&1)))<<carry


def alternate_vector(a,b,first_even=False,second_even=False):
    prep=even_x if first_even else x_round
    if b<a:return ((2*b-a)<<66)//prep(a,b,29),(15,)
    x,y=prep(a,b,28),b-a
    if 2*y>=x:
        second=even_x if second_even else x_round
        x,y=second(x,y,29),2*y-x
        return (y<<66)//x,(14,15)
    return (y<<67)//x,(14,)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('scout','holdout','cuts','overflow','overflow-words','prior-d15','prior-common-unit','prior-common-sequencer','iverilog-bin','output'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    scout,hold,cuts=(json.loads(getattr(a,k).read_bytes()) for k in ('scout','holdout','cuts'));assert all(r['passed'] for r in (scout,hold,cuts))
    over=json.loads(a.overflow.read_bytes());words=json.loads(a.overflow_words.read_bytes())
    # Initial exact-address observer was inconclusive; the numerical results
    # are all good and the wider observer independently replays its 48 rows.
    assert words['passed'] and words['cases']==48 and words['inputs'][0]['sha256']==sha(a.overflow)
    assert len(over['failures'])==48 and all(r['family']=='overrun-trace' and r['trace_values']==[] for r in over['failures'])
    assert over['counts']['witness-new']==192 and over['counts']['witness-old']==0 and over['counts']['seeded-matches']==128
    assert all(r['result']==r['predicted'] for r in over['results'])
    data=[(r,source) for source,cap in [('scout',scout),('holdout',hold),('cuts',cuts),('overflow',over)] for r in cap['results'] if r['gap']==14]
    # First fixture must take both rotations, traversing state ROTATE_DECIDE.
    data.sort(key=lambda rr:len(rr[0]['rotations']),reverse=True)
    rows=[];unit=[];counts=Counter();tie=Counter();witnesses={}
    def add(x,y,cw,seed,actual,family):
        assert evaluate(x,y)==(actual,False),(hex(x),hex(y),hex(actual),evaluate(x,y))
        q,steps=vector(x&MASK,y&MASK);counts[','.join(map(str,steps))]+=1
        unit.append((x&MASK,y&MASK,actual,LATENCY[steps]))
        rows.append(make_record(len(rows),dict(kind='fpatan',group=family,opcode=0xd9f3,a=x,b=y,pc=3,rc=cw>>10&3,cw=cw,prior_c1=seed,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True))
    for r,source in data:
        x,y=(int(r[k],16) for k in ('x','y'));actual=int(r['result'],16);assert r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
        add(x,y,int(r['control'],16),len(rows)%2,actual,source+'/'+r['family'])
        if source=='holdout':
            for tag,first,second in (('first-X',True,False),('second-X',False,True)):
                q,steps=alternate_vector(x&MASK,y&MASK,first,second)
                if angle_word(q,steps)!=actual:tie[tag]+=1;witnesses.setdefault(tag,unit[-1])
        if source=='cuts':
            assert r['result']!=r['alternate'];witnesses.setdefault(r['family'],unit[-1])
        if source=='overflow' and r['family']=='old-grid-witness':
            assert r['result']!=r['prior_rounding'];witnesses.setdefault('overflow',unit[-1])
    for r in hold['seeded']+over['seeded']:
        assert r['fields_match'] and r['c1_match'];add(r['a'],r['b'],r['cw'],r['prior_c1'],r['expected'],r['group'])
    assert all(tie[k]>0 for k in ('first-X','second-X')) and len(unit)<32768 and len(rows)<16384
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    def write_unit(path,records):path.write_text(''.join(f'{x:016x}{y:016x}{v:020x}{edges:02x}\n' for x,y,v,edges in records),encoding='ascii',newline='\n')
    uf=out/'unit.hex';write_unit(uf,unit);seq=out/'vectors.hex';write_fixture(seq,rows);one=out/'witness.hex';write_fixture(one,rows[:1])
    neg={}
    for tag,w in witnesses.items():
        f=out/(tag+'-negative.hex');write_unit(f,[w]);neg[tag]=f
    prior=json.loads(a.prior_d15.read_bytes());assert prior['passed'];prior_d15_seq=a.prior_d15.with_name('vectors.hex');prior_d15_unit=a.prior_d15.with_name('unit.hex')
    assert sha(prior_d15_seq)==prior['fixture_sha256'] and sha(prior_d15_unit)==prior['unit_fixture_sha256']
    old_d15_rows=a.prior_d15.with_name('rows.json');assert sha(old_d15_rows)==prior['rows_sha256']
    d15rows=json.loads(old_d15_rows.read_bytes());d15unit=prior_d15_unit.read_text(encoding='ascii').splitlines()
    assert len(d15rows)==len(d15unit)==prior['rows']
    for r in over['results']:
        if r['gap']!=15:continue
        x,y,cw=(int(r[k],16) for k in ('x','y','control'));actual=int(r['result'],16);assert corrected_vector(x,y)==(actual,False)
        d15unit.append(f'{x&MASK:016x}{y&MASK:016x}{actual:020x}')
        d15rows.append(make_record(len(d15rows),dict(kind='fpatan',group='overflow/d15-trace',opcode=0xd9f3,a=x,b=y,pc=3,rc=cw>>10&3,cw=cw,prior_c1=len(d15rows)%2,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True))
    assert len(d15rows)==prior['rows']+16
    prior_d15_seq=out/'d15-vectors.hex';write_fixture(prior_d15_seq,d15rows)
    prior_d15_unit=out/'d15-unit.hex';prior_d15_unit.write_text('\n'.join(d15unit)+'\n',encoding='ascii')
    old_unit=json.loads(a.prior_common_unit.read_bytes());old_seq=json.loads(a.prior_common_sequencer.read_bytes());ou=a.prior_common_unit.with_name('vectors.hex');osq=a.prior_common_sequencer.with_name('vectors.hex')
    assert old_unit['passed'] and old_seq['passed'] and sha(ou)==old_unit['fixture_sha256'] and sha(osq)==old_seq['fixture_sha256']
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv'
    names=('fpatan_pc64_d14_tb','fpatan_pc64_first_rotation_tb','fpatan_pc64_general_tb','round_c1_tb');benches={name:ROOT/'sim'/f'{name}.sv' for name in names}
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1','-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1'];active=params+['-Pround_c1_tb.FPATAN_PC64_D14=1']
    plans=[('unit-d14',names[0],uf,len(unit),[],False),('unit-d15',names[1],prior_d15_unit,len(d15rows),[],False),('unit-common',names[2],ou,old_unit['cases'],[],False),
           ('sequencer-d14',names[3],seq,len(rows),active,False),('sequencer-c1-off',names[3],seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),
           ('sequencer-d15',names[3],prior_d15_seq,len(d15rows),active,False),('sequencer-common',names[3],osq,old_seq['rows'],active,False),
           ('disabled-negative',names[3],one,1,params,True),('skip-second-negative',names[3],one,1,active,True),
           *[(tag+'-negative',names[0],neg[tag],1,[],True) for tag in ('square','product','reconstruction','first-X','second-X','overflow')]]
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    files=[*rtl,*benches.values(),Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_d14_vectoring_reference.py',ROOT/'verification/fpatan_pc64_d14_qualified_reference.py',ROOT/'verification/fpatan_pc64_fixed_vector_corrected_reference.py',ROOT/'tools/probe_fpatan_pc64_d14_holdout.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};tests=[]
    for name,top,vec,count,opts,negative in plans:
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top==names[3] else [producer]
        if name in ('skip-second-negative','square-negative','product-negative','reconstruction-negative','first-X-negative','second-X-negative','overflow-negative'):
            src=producer.read_text();mutated=folder/producer.name
            if name=='skip-second-negative':old='if(divide_take)begin\n                        rotation_a<=denominator';new="if(1'b0)begin\n                        rotation_a<=denominator"
            elif name=='square-negative':old='product_multiplicand=raw_shift ?';new='product_multiplicand=(raw_shift || (rotation && state==MUL_COARSE)) ?'
            elif name=='product-negative':old="k1<=quotient+{37'd0,(rotation && q67[0]) ?\n                        remainder>{32'd0,denominator[34:0]} : remainder!=0};";new="k1<=quotient+{37'd0,remainder!=0};"
            elif name=='overflow-negative':
                old="wire [64:0] rotation_divisor=rotation_x[64] ?\n        {rotation_x_prerounded[64:1],1'b0} : rotation_x_prerounded;"
                new="wire [64:0] rotation_divisor=rotation_x+{64'd0,(rotation_x[64] ? rotation_x[0] : rotation_x_half)};"
            elif name in ('first-X-negative','second-X-negative'):
                old="wire rotation_x_increment=rotation_x_half;"
                cond="rotation_path!=2'b11" if name=='first-X-negative' else "rotation_path==2'b11"
                new=f"""wire below_half=rotation_shift==2'd2 ? |rotation_b[26:0] : rotation_shift==2'd1 ? |rotation_b[27:0] : |rotation_b[28:0];
    wire rotation_x_increment=({cond}) ? (rotation_x_half && (below_half || rotation_x[0])) : rotation_x_half;"""
            else:
                old="wire [68:0] rotation_angle_sum=rotation_constant+{1'b0,q67,1'b0};"
                new="""wire [68:0] partial_sum=ROTATION_ANGLE15+{1'b0,q67,1'b0};
    wire [68:0] partial_round=partial_sum[67] ? ((partial_sum+69'd8)&~69'd15) : ((partial_sum+69'd4)&~69'd7);
    wire [68:0] rotation_angle_sum=rotation_path==2'b11 ? partial_round+ROTATION_ANGLE14 : rotation_constant+{1'b0,q67,1'b0};"""
            assert src.count(old)==1;mutated.write_text(src.replace(old,new),newline='\n');sources=[mutated if f==producer else f for f in sources]
        cmd=[str(iv),'-g2012','-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:])
        r=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and m and int(m[2])==count,(name,raw[-4000:])
        tests.append(dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log')));sim.unlink();print(tests[-1],flush=True)
        if name=='sequencer-d14':
            (out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=tests),indent=2)+'\n',encoding='ascii')
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    report=dict(schema='palim8087-fpatan-pc64-d14-rtl-v2',passed=True,rows=len(rows),tests=tests,path_counts=counts,discriminating_X_ties=tie,
                latencies={','.join(map(str,k)):v for k,v in LATENCY.items()},cancellations=16,normalization_witnesses=192,overflow_words=48,d15_overflow_rows=16,source_sha256=hashes,
                inputs={k:sha(getattr(a,k)) for k in ('scout','holdout','cuts','overflow','overflow_words','prior_d15','prior_common_unit','prior_common_sequencer')},rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),unit_fixture_sha256=sha(uf),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
