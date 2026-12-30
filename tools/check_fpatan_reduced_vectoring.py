# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify reduced-precision FPATAN using frozen E8087 observations and PC64 regressions."""
import argparse,json,os,re,subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,C_OBS,vector
from fpatan_reduced_vectoring_reference import pack_residue,ceil
from fpatan_reduced_vectoring_pc53_width_reference import evaluate,aligned_residue
from fpatan_reduced_vectoring_coarse_reference import square

def unit_record(row):
    a,b=(row[k]&MASK for k in ('a','b'));gap=(row['a']>>64)-(row['b']>>64);pc=row['cw']>>8&3
    q,path,_=vector(a,b,gap);res=aligned_residue(q,pc)
    assert pack_residue(res,path)==row['result']
    carry=(res+sum(C_OBS[i]<<(15-i) for i in path)).bit_length()-67
    post=1 if pc==0 else 113
    edges=66+16-gap-int(b<a)+sum(i+1 for i in path)+post+18+carry
    assert 0<edges<512
    n=((((((a<<64)|b)<<4|gap)<<2|pc)<<80|row['result'])<<9)|edges
    return f'{n:056x}',edges,path,q

def make(index,r,source):
    x,y=(int(r[k],16) for k in ('x','y'));pc=r['pc'];cw=int(r['control'],16);actual=int(r['result'],16)
    assert evaluate(x,y,pc)==(actual,False) and r['tag']=='3FFF' and int(r['sw'],16)&0x3a3f==0x3820
    return make_record(index,dict(kind='fpatan',group=source+'/'+r.get('family','archive'),opcode=0xd9f3,a=x,b=y,pc=pc,rc=cw>>10&3,cw=cw,prior_c1=index%2,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--jobs',type=int,default=6)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    prior=json.loads((ROOT/'evidence/fpatan-vectoring-20261207.json').read_bytes());assert prior['passed']
    refs=prior['evidence']
    def old(name):
        f=Path(refs[name]['path']);assert sha(f)==refs[name]['sha256'],name;return f
    rows=[]
    for name in ('reduced-scout','reduced-cuts','reduced-activation','reduced-qualified','reduced-coarse','reduced-width'):
        cap=json.loads(old(name+'/result.json').read_bytes())
        for r in cap['results']:rows.append(make(len(rows),r,name))
        if name=='reduced-qualified':
            for r in cap['seeded']:
                assert r['fields_match'] and r['c1_match'];row=make_record(len(rows),dict(r,qualified=True),True,True)
                assert evaluate(row['a'],row['b'],r['pc'])==(row['result'],False);rows.append(row)
    assert len(rows)==6800
    # Put long-path PC24/53 witnesses first for state cancellation.
    for i,pc in enumerate((0,2)):
        j=next(j for j,r in enumerate(rows) if j>=i and r['cw']>>8&3==pc and (r['a']>>64)==(r['b']>>64) and len(unit_record(r)[2])>=4)
        rows[i],rows[j]=rows[j],rows[i]
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    seq=out/'vectors.hex';write_fixture(seq,rows)
    for i,pc in enumerate((0,2)):write_fixture(out/f'cancel-pc{pc}.hex',rows[i:i+1])
    unit=[];latency={0:[],2:[]};masks=set();negative={};counts=Counter()
    for row in rows:
        u,edges,path,q=unit_record(row);unit.append(u);pc=row['cw']>>8&3;latency[pc].append(edges);masks.add(path);counts[pc]+=1
        if pc==0:
            if q>>40==363:negative.setdefault('cut',u)
        else:
            q55=q>>11;n=square(q,11,36);res=aligned_residue(q,pc)
            for name,nv in [('low-width',square(q,12,36)),('high-width',square(q,11,35)),('denominator',n<<6)]:
                k=ceil((n if name=='denominator' else nv)*q55,12*J+nv)
                if pack_residue(max(0,(q55-k)>>3)<<9,path)!=row['result']:negative.setdefault(name,u)
            k=n*q55//(12*J+n)
            if pack_residue(max(0,(q55-k)>>3)<<9,path)!=row['result']:negative.setdefault('floor',u)
    assert set(negative)=={'cut','low-width','high-width','denominator','floor'},list(negative)
    for k,u in negative.items():(out/(k+'.hex')).write_text(u+'\n',encoding='ascii')
    old_unit=old('rtl-final/unit.hex').read_text().splitlines();assert len(old_unit)==23307
    for line in old_unit:
        n=int(line,16);unit.append(f'{((n>>89)<<91)|(3<<89)|(n&((1<<89)-1)):056x}')
    uf=out/'unit.hex';uf.write_text('\n'.join(unit)+'\n',encoding='ascii',newline='\n')
    oldseq=old('rtl-final/vectors.hex');oldr=json.loads(old('rtl-final/result.json').read_bytes())
    pu=ROOT/'evidence/fpatan-pc64-general-20261206.json';report=json.loads(pu.read_bytes())
    # Existing unit/sequence receipts were pinned in PC64 vectoring's input hashes.
    common=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-pc64-general-20261206/build/sequencer-qualified/result.json')
    old_common=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-pc64-general-20261206/build/unit-qualified/result.json')
    assert sha(common)==oldr['inputs']['prior_common_sequencer'] and sha(old_common)==oldr['inputs']['prior_common_unit']
    oldc=json.loads(common.read_bytes());assert sha(common.with_name('vectors.hex'))==oldc['fixture_sha256']
    oldcu=json.loads(old_common.read_bytes());assert sha(old_common.with_name('vectors.hex'))==oldcu['fixture_sha256']
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv'
    topunit='fpatan_reduced_vectoring_tb';topseq='round_c1_tb';benches={k:ROOT/'sim'/f'{k}.sv' for k in (topunit,topseq,'fpatan_pc64_general_tb')}
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1','-Pround_c1_tb.FPATAN_PC64_VECTORING=1'];active=params+['-Pround_c1_tb.FPATAN_REDUCED_VECTORING=1']
    plans=[('unit-mixed',topunit,uf,len(unit),[],False),('unit-common','fpatan_pc64_general_tb',old_common.with_name('vectors.hex'),oldcu['cases'],[],False),
        ('sequencer-primary',topseq,seq,len(rows),active,False),('sequencer-c1-off',topseq,seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),
        ('sequencer-pc64',topseq,oldseq,oldr['rows'],active,False),('sequencer-common',topseq,common.with_name('vectors.hex'),oldc['rows'],active,False),
        ('disabled-pc24',topseq,out/'cancel-pc0.hex',1,params,True),('disabled-pc53',topseq,out/'cancel-pc2.hex',1,params,True)]
    plans.extend((k+'-negative',topunit,out/(k+'.hex'),1,['-Pfpatan_reduced_vectoring_tb.CANCELLATIONS=0'],True) for k in sorted(negative))
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    files=[*rtl,*benches.values(),Path(__file__).resolve(),*sorted((ROOT/'verification').glob('fpatan*reference.py'))];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(plan):
        name,top,vec,count,opts,neg=plan;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top==topseq else [producer]
        if neg and top==topunit:
            s=producer.read_text()
            def replace(old,new):
                nonlocal s
                assert s.count(old)==1,(name,old);s=s.replace(old,new)
            if name=='cut-negative':replace(">=27'd363",">=27'd364")
            elif name=='high-width-negative':
                replace("{71'd0,rotation_q_next[66:36]}","{70'd0,rotation_q_next[66:35]}")
                replace("product[101:56]","{1'b0,product[101:57]}")
            elif name=='low-width-negative':
                replace("reduced_pc53 ? {11'd0,q67[66:11]}","reduced_pc53 ? (state==MUL_COARSE ? {12'd0,q67[66:12]} : {11'd0,q67[66:11]})")
                replace("product[101:56]","product[100:55]")
            elif name=='denominator-negative':
                replace("67'h60000000000000000+{32'd0,square_n}","67'h60000000000000000+(reduced_pc53 ? {26'd0,square_n,6'd0} : {32'd0,square_n})")
            elif name=='floor-negative':
                replace("remainder>{32'd0,denominator[34:0]} : remainder!=0","remainder>{32'd0,denominator[34:0]} : (!reduced_pc53 && remainder!=0)")
            mut=folder/producer.name;mut.write_text(s,newline='\n');sources=[mut]
        cmd=[str(iv),'-g2012','-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        p=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-4000:])
        p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw)
        m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if neg:assert p.returncode and b'FATAL' in raw and (top!=topunit or b'exact result' in raw),(name,raw)
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-4000:])
        entry=dict(name=name,cases=count,expected_negative=neg,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(entry,flush=True)
        if name=='sequencer-primary':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[entry]),indent=2)+'\n',encoding='ascii')
        return entry
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:tests=list(pool.map(run,plans))
    assert hashes=={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    result=dict(schema='palim8087-fpatan-reduced-vectoring-rtl-v1',passed=True,rows=len(rows),counts=counts,unit_rows=len(unit),old_pc64_unit_rows=len(old_unit),latency_edges={k:[min(v),max(v)] for k,v in latency.items()},distinct_masks=len(masks),cancellations=25,tests=tests,source_sha256=hashes,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),unit_fixture_sha256=sha(uf),base_receipt_sha256=sha(ROOT/'evidence/fpatan-vectoring-20261207.json'),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
