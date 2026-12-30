# SPDX-License-Identifier: GPL-3.0-or-later
"""Check common PC64 vectoring, replacement d14/d15 and the preceding residue."""
import argparse,json,os,re,subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,C_OBS,evaluate,vector,residue,pack
from fpatan_pc64_fixed_vector_reference import C
from probe_fpatan_pc64_vectoring_qualified import rounded_each


def unit_record(a,b,gap,expected):
    q,path,first=vector(a,b,gap);assert pack(q,path)==expected,(hex(a),hex(b),gap,hex(expected),hex(pack(q,path)))
    start=gap+int(b<a);carry=(residue(q)[2]+sum(C_OBS[i]<<(15-i) for i in path)).bit_length()-67
    edges=66+16-start+sum(i+1 for i in path)+151+18+carry
    assert 0<edges<512
    row=((((a<<64|b)<<4|gap)<<80|expected)<<9)|edges
    return f'{row:056x}',edges,path,first


def make(index,row,source):
    x,y=(int(row[k],16) for k in ('x','y'));cw=int(row['control'],16);actual=int(row['result'],16)
    assert evaluate(x,y)==(actual,False) and row['tag']=='3FFF' and int(row['sw'],16)&0x3a3f==0x3820
    return make_record(index,dict(kind='fpatan',group=source,opcode=0xd9f3,a=x,b=y,pc=3,rc=cw>>10&3,cw=cw,prior_c1=index%2,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prior-comparison','prior-holdout','constants','new-holdout','prior-d14','prior-d15','prior-overflow','prior-cuts','prior-common-unit','prior-common-sequencer','iverilog-bin','output'):
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=1);a=p.parse_args();out=a.output.resolve();assert 1<=a.jobs<=8
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    data={k:json.loads(getattr(a,k).read_bytes()) for k in ('prior_comparison','prior_holdout','constants','new_holdout','prior_overflow','prior_cuts')}
    assert data['new_holdout']['passed'] and data['constants']['passed'] and len(data['prior_comparison']['results'])==4042
    assert len(data['prior_holdout']['failures'])==84 and all(r['result']==r['predicted'] for r in data['prior_holdout']['results'])
    assert data['prior_overflow']['counts']['witness-new']==192 and data['prior_cuts']['passed']
    rows=[];unit=[];counts=Counter();latencies=[];masks=set();neg={}
    def add_record(row,source):
        d=(row['a']>>64)-(row['b']>>64);aa,bb=row['a']&MASK,row['b']&MASK;v=row['result'];u,edges,path,first=unit_record(aa,bb,d,v)
        unit.append(u);latencies.append(edges);counts[str(d)]+=1;masks.add(path)
        return u,path
    for key in ('prior_comparison','prior_holdout','constants','new_holdout'):
        for r in data[key]['results']:
            row=make(len(rows),r,key+'/'+r.get('family','constant'));rows.append(row);u,path=add_record(row,key)
            if row['a']>>64==row['b']>>64 and 'mask' not in neg:neg['mask']=u
            if key=='prior_holdout' and r.get('family')=='old-grid-witness':neg.setdefault('overflow',u)
            if key=='new_holdout' and r.get('family')=='reconstruction-cut':assert r['result']!=r['rounded_each'];neg.setdefault('reconstruction',u)
            if key=='constants' and r['index']==15:neg.setdefault('inclusive',u)
            if key=='prior_comparison' and r['gap']>=2:
                aa,bb=row['a']&MASK,row['b']&MASK;gap=r['gap'];q,path,_=vector(aa,bb,gap);t=residue(q)[2]+sum(C[i]<<(15-i) for i in path);c=t.bit_length()-67;v=(t+(4<<c))>>(3+c)
                if v==2*J:v=J;c+=1
                if (16383-16+c)<<64|v!=row['result']:neg.setdefault('constant',u)
    for r in data['new_holdout']['seeded']:
        assert r['fields_match'] and r['c1_match'];row=make_record(len(rows),dict(r,qualified=True),True,True);assert evaluate(row['a'],row['b'])==(row['result'],False);rows.append(row);add_record(row,'seeded')
    assert len(rows)<16384
    # Separate historic d14/d15 fixtures. They must pass through the unified
    # controller, with its newly calculated latency, not only fast profiles.
    p14=json.loads(a.prior_d14.read_bytes());assert p14['passed'];p14rows=a.prior_d14.with_name('rows.json');p14vec=a.prior_d14.with_name('vectors.hex');assert sha(p14rows)==p14['rows_sha256'] and sha(p14vec)==p14['fixture_sha256'];d14rows=json.loads(p14rows.read_bytes());assert len(d14rows)==8852
    for row in d14rows:add_record(row,'d14-replacement')
    p15=json.loads(a.prior_d15.read_bytes());assert p15['passed'];p15rows=a.prior_d15.with_name('rows.json');assert sha(p15rows)==p15['rows_sha256'];d15rows=json.loads(p15rows.read_bytes())
    for r in data['prior_overflow']['results']:
        if r['gap']==15:d15rows.append(make(len(d15rows),r,'d15-overflow'))
    assert len(d15rows)==5381
    for row in d15rows:add_record(row,'d15-replacement')
    for r in data['prior_cuts']['results']:
        row=make(0,r,'d14-cut');u,_,_,_=unit_record(row['a']&MASK,row['b']&MASK,14,row['result']);neg.setdefault(r['family'],u)
    assert set(neg)>=set(('mask','inclusive','overflow','reconstruction','constant','square','product')) and len(unit)<32768
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n');uf=out/'unit.hex';uf.write_text('\n'.join(unit)+'\n',encoding='ascii',newline='\n')
    seq=out/'vectors.hex';write_fixture(seq,rows);one=out/'witness.hex';write_fixture(one,rows[:1])
    d15vec=out/'d15-vectors.hex';write_fixture(d15vec,d15rows)
    # Sample the fast paths with the common controller present; full fast
    # corpora were previously checked. Preserve their explicit priority.
    rng=Random(0x8087F3003);fast=rng.sample(d14rows,256)+rng.sample(d15rows,256);fastvec=out/'combined-fast.hex';write_fixture(fastvec,fast)
    for tag,u in neg.items():(out/(tag+'-negative.hex')).write_text(u+'\n',encoding='ascii')
    ou=json.loads(a.prior_common_unit.read_bytes());osq=json.loads(a.prior_common_sequencer.read_bytes());ouv=a.prior_common_unit.with_name('vectors.hex');osv=a.prior_common_sequencer.with_name('vectors.hex');assert ou['passed'] and osq['passed'] and sha(ouv)==ou['fixture_sha256'] and sha(osv)==osq['fixture_sha256']
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';topunit='fpatan_pc64_vectoring_tb';topseq='round_c1_tb';benches={k:ROOT/'sim'/f'{k}.sv' for k in (topunit,'fpatan_pc64_general_tb',topseq)}
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1'];active=params+['-Pround_c1_tb.FPATAN_PC64_VECTORING=1'];combined=active+['-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1','-Pround_c1_tb.FPATAN_PC64_D14=1']
    plans=[('unit-vectoring',topunit,uf,len(unit),[],False),('unit-common','fpatan_pc64_general_tb',ouv,ou['cases'],[],False),
           ('sequencer-primary',topseq,seq,len(rows),active,False),('sequencer-c1-off',topseq,seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),
           ('sequencer-d14-replaced',topseq,p14vec,len(d14rows),active,False),('sequencer-d15-replaced',topseq,d15vec,len(d15rows),active,False),
           ('sequencer-common',topseq,osv,osq['rows'],active,False),('combined-fast',topseq,fastvec,len(fast),combined,False),('disabled-negative',topseq,one,1,params,True),
           *[(tag+'-negative',topunit,out/(tag+'-negative.hex'),1,[],True) for tag in ('mask','inclusive','overflow','reconstruction','constant','square','product')]]
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    files=[*rtl,*benches.values(),Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_fixed_vector_corrected_reference.py',ROOT/'verification/fpatan_pc64_fixed_vector_reference.py',ROOT/'tools/probe_fpatan_pc64_vectoring_qualified.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files};tests=[]
    def run(plan):
        name,top,vec,count,opts,negative=plan
        folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top==topseq else [producer]
        if negative and name!='disabled-negative':
            src=producer.read_text();mut=folder/producer.name
            if name=='mask-negative':old='vector_mask[vector_index]<=1;';new='vector_mask[vector_index]<=0;'
            elif name=='inclusive-negative':old='if(divide_take)begin\n                        product<={36\'d0,divide_trial[65:0]};';new='if(divide_take && divide_next!=0)begin\n                        product<={36\'d0,divide_trial[65:0]};'
            elif name=='overflow-negative':old='''wire vector_round_delta=denominator[64] ? product[0] : vector_guard;
    wire [64:0] vector_x_sum=denominator[64:0]+product[64:0]+{64'd0,vector_round_delta};
    wire [64:0] vector_x_next={vector_x_sum[64:1],vector_x_sum[0] && !vector_x_sum[64]};''';new='''wire [64:0] unrounded=denominator[64:0]+product[64:0];
    wire vector_round_delta=unrounded[64] ? unrounded[0] : vector_guard;
    wire [64:0] vector_x_sum=unrounded+{64'd0,vector_round_delta};
    wire [64:0] vector_x_next=vector_x_sum;'''
            elif name=='constant-negative':
                for i in C:
                    if C[i]!=C_OBS[i]:
                        old=f"4'd{i}:vector_constant=82'h{C_OBS[i]<<(15-i):021x};";new=f"4'd{i}:vector_constant=82'h{C[i]<<(15-i):021x};";assert src.count(old)==1;src=src.replace(old,new)
                old=new='wire [81:0] vector_angle_sum=product[81:0]+vector_constant;'
            elif name=='reconstruction-negative':
                old='if(vector_mask[vector_index])product<={20\'d0,vector_angle_sum};'
                new="if(vector_mask[vector_index])product<={20'd0,round_partial(vector_angle_sum)};"
                func='''    function automatic [81:0] round_partial(input [81:0] value);
        integer k,shift;
        reg [81:0] step;
        begin
            shift=3;
            for(k=67;k<82;k=k+1)if(value[k])shift=k-66+3;
            step=82'd1<<shift;
            round_partial=(value+(step>>1))&~(step-82'd1);
        end
    endfunction
'''
                src=src.replace('    assign request_ready=',func+'    assign request_ready=')
            elif name=='square-negative':old="raw_shift ? {q67[66:1],1'b0} : q67;";new="(raw_shift || (rotation && state==MUL_COARSE)) ? {q67[66:1],1'b0} : q67;"
            else:old="k1<=quotient+{37'd0,(rotation && !reduced_pc53 && q67[0]) ?\n                        remainder>{32'd0,denominator[34:0]} : remainder!=0};";new="k1<=quotient+{37'd0,remainder!=0};"
            assert src.count(old)==1,(name,old);mut.write_text(src.replace(old,new),newline='\n');sources=[mut if f==producer else f for f in sources]
        cmd=[str(iv),'-g2012','-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,(name,r.stderr[-3000:])
        r=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=r.stdout+r.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(name,raw)
        else:assert not r.returncode and m and int(m[2])==count,(name,raw[-4000:])
        entry=dict(name=name,cases=count,expected_negative=negative,exit=r.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(entry,flush=True)
        if name=='sequencer-primary':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[entry]),indent=2)+'\n',encoding='ascii')
        return entry
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:tests=list(pool.map(run,plans))
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    report=dict(schema='palim8087-pc64-vectoring-rtl-v1',passed=True,rows=len(rows),unit_rows=len(unit),tests=tests,unit_gap_counts=counts,unique_rotation_masks=len(masks),latency_edges=[min(latencies),max(latencies)],cancellations=18,source_sha256=hashes,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),unit_fixture_sha256=sha(uf),inputs={k:sha(getattr(a,k)) for k in ('prior_comparison','prior_holdout','constants','new_holdout','prior_d14','prior_d15','prior_overflow','prior_cuts','prior_common_unit','prior_common_sequencer')},original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
