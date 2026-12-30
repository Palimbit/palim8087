# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify no-rotation FPATAN, equality, and replacement of the PC53 tables."""
import argparse,json,os,re,subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_reduced_no_rotation_extended_reference import J,MASK,ceil,components,evaluate
from fpatan_reduced_no_rotation_reference import evaluate as evaluate_early

EQUAL=0x3ffec90fdaa22168c235

def eval_selected(x,y,pc):
    if pc in (0,2,3) and x==y and 0<x>>64<0x7fff and x&J:return EQUAL,False
    if pc==0 and (x>>64)-(y>>64)>23:return None
    return evaluate(x,y,pc)

def unit_record(row):
    a,b=(row[k]&MASK for k in ('a','b'));d=(row['a']>>64)-(row['b']>>64);pc=row['cw']>>8&3
    assert eval_selected(row['a'],row['b'],pc)==(row['result'],False)
    edges=1 if d==0 else 68 if pc==0 or d>=31 else 180
    return f'{((((((a<<64)|b)<<6|d)<<2|pc)<<80|row["result"])<<9)|edges:057x}',edges

def make(index,r,source,pc=None):
    x,y=(int(r[k],16) for k in ('x','y'));pc=r['pc'] if pc is None else pc;cw=int(r['control'],16);v=eval_selected(x,y,pc)
    if v is None:return None
    obs=r.get('observations',{}).get('1.3',r);actual=int(obs['result'],16)
    assert v==(actual,False) and obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820,(source,r)
    return make_record(index,dict(kind='fpatan',group=source+'/'+r.get('family','archive'),opcode=0xd9f3,a=x,b=y,pc=pc,rc=cw>>10&3,cw=cw,prior_c1=index%2,expected=actual,flags=32,expected_c1=0,memory_width=0),True,True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--jobs',type=int,default=8)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    prior=json.loads((ROOT/'evidence/fpatan-reduced-vectoring-20261208.json').read_bytes());assert prior['passed'];refs=prior['evidence']
    pc64=json.loads((ROOT/'evidence/fpatan-vectoring-20261207.json').read_bytes());inputs={}
    def old(name,refs=refs):
        f=Path(refs[name]['path']);assert sha(f)==refs[name]['sha256'],name;inputs[('pc64/' if refs is pc64['evidence'] else 'reduced/')+name]=sha(f);return f
    rows=[];counts=Counter()
    def add(rs,name,pc=None):
        for r in rs:
            v=make(len(rows),r,name,pc)
            if v is not None:rows.append(v);counts[name]+=1
    scout=json.loads(old('no-rotation-scout/result.json').read_bytes());hold=json.loads(old('no-rotation-holdout/result.json').read_bytes());eq=json.loads(old('equal-scout/result.json').read_bytes());assert scout['passed'] and hold['passed']
    archive=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-general-20261119/build/vectoring/result.json');assert sha(archive)==scout['archive_sha256'];inputs['archive']=sha(archive)
    add(json.loads(archive.read_bytes())['results'],'archive')
    add(scout['results'],'scout');add(hold['results'],'holdout');add(eq['results'],'equal')
    for capture,name in ((hold,'seed-no-rotation'),(eq,'seed-equal')):
        for r in capture['seeded']:
            v=eval_selected(r['a'],r['b'],r['pc'])
            if v is None:continue
            assert r['fields_match'] and r['c1_match'] and v==(r['actual'],False)
            rows.append(make_record(len(rows),dict(r,qualified=True,group=name+'/'+r['group']),True,True));counts[name]+=1
    for name,keys in [('fpatan-bands-log-sign-20261119.json',('fpatan_transitions','fpatan_holdout','archived_holdout','archived_cells','archived_theoretical')),
                      ('fpatan-residual-log-rounding-20261119.json',('quotient_cells','residue_holdout'))]:
        ev=json.loads((ROOT/'evidence'/name).read_bytes())['evidence']
        for k in keys:
            f=Path(ev[k]['path']);assert sha(f)==ev[k]['sha256']==hold['inputs_sha256'][k];inputs[k]=sha(f);add(json.loads(f.read_bytes())['results'],k,2)
    gap=lambda r:(r['a']>>64)-(r['b']>>64)
    pc=lambda r:r['cw']>>8&3
    for i,test in enumerate((lambda r:pc(r)==0 and gap(r)>0,lambda r:pc(r)==2 and 24<=gap(r)<=30,lambda r:pc(r)==2 and gap(r)>=31,lambda r:gap(r)==0)):
        j=next(j for j,r in enumerate(rows) if j>=i and test(r));rows[i],rows[j]=rows[j],rows[i]
    unit=[unit_record(r)[0] for r in rows]
    primary=[r for r in rows if gap(r)<=23];compat=[r for r in rows if gap(r)>=24];assert len(primary)<16384 and len(compat)<16384 and len(unit)<32768
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    uf=out/'unit.hex';uf.write_text('\n'.join(unit)+'\n',encoding='ascii',newline='\n')
    seq=out/'primary.hex';write_fixture(seq,primary);cv=out/'compat.hex';write_fixture(cv,compat)
    cats=('pc24','pc53-long','pc53-short','equal')
    for i,cat in enumerate(cats):write_fixture(out/f'cancel-{cat}.hex',rows[i:i+1])
    # Negative controls are frozen by independent numerical distinctions.
    neg={}
    for r,u in zip(rows,unit):
        d=gap(r);p=pc(r);a0,b0=r['a']&MASK,r['b']&MASK;actual=r['result']
        if d==0:neg.setdefault('equal',u);continue
        q,n=components(a0,b0,d)
        if b0>=a0:neg.setdefault('integer',u)
        if p==0:
            cell=q>>40;w=cell-1
            if cell>0x5555555:w&=~1
            if w<1<<26:neg.setdefault('renorm',u)
            if evaluate_early(r['a'],r['b'],p,clear=False)!=(actual,False):neg.setdefault('clear',u)
            w=cell
            if cell>0x5555555:w&=~1
            sh=int(w<1<<26)+int(w<1<<25)
            if ((16383-d-sh)<<64|w<<(37+sh))!=actual:neg.setdefault('borrow',u)
        elif d<=30:
            q55=q>>11
            def word(n0):return ((16381-d)<<64)|(((q55-ceil(n0*q55,12*J+n0))>>3)<<7)
            if word(n>>1)!=actual:neg.setdefault('shift',u)
            if d==30 and word(0)!=actual:neg.setdefault('skip',u)
    assert set(neg)=={'equal','integer','renorm','clear','borrow','shift','skip'},list(neg)
    for k,u in neg.items():(out/(k+'.hex')).write_text(u+'\n',encoding='ascii')
    old_unit=old('rtl-final/unit.hex');old_r=json.loads(old('rtl-final/result.json').read_bytes());old_seq=old('rtl-final/vectors.hex')
    old64r=json.loads(old('rtl-final/result.json',pc64['evidence']).read_bytes());old64seq=old('rtl-final/vectors.hex',pc64['evidence'])
    cr=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-pc64-general-20261206/build/sequencer-qualified/result.json');cu=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-pc64-general-20261206/build/unit-qualified/result.json')
    assert sha(cr)==old64r['inputs']['prior_common_sequencer'] and sha(cu)==old64r['inputs']['prior_common_unit']
    rc=json.loads(cr.read_bytes());ru=json.loads(cu.read_bytes());assert sha(cr.with_name('vectors.hex'))==rc['fixture_sha256'] and sha(cu.with_name('vectors.hex'))==ru['fixture_sha256']
    rng=Random(0x8087F340);mixed=rng.sample(primary,512)+rng.sample(compat,512)+rng.sample(json.loads(old('rtl-final/rows.json').read_bytes()),512)+rng.sample(json.loads(old('rtl-final/rows.json',pc64['evidence']).read_bytes()),512)
    rng.shuffle(mixed);mv=out/'mixed.hex';write_fixture(mv,mixed)
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv'
    topunit='fpatan_no_rotation_tb';topseq='round_c1_tb';benches={k:ROOT/'sim'/f'{k}.sv' for k in (topunit,topseq,'fpatan_reduced_vectoring_tb','fpatan_pc64_general_tb')}
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1','-Pround_c1_tb.FPATAN_PC64_VECTORING=1','-Pround_c1_tb.FPATAN_REDUCED_VECTORING=1']
    active=params+['-Pround_c1_tb.FPATAN_NO_ROTATION=1']
    plans=[('unit-direct',topunit,uf,len(unit),[],False),('seq-primary',topseq,seq,len(primary),active,False),('seq-primary-c1-off',topseq,seq,len(primary),active+['-Pround_c1_tb.ENABLED=0'],False),
           ('seq-replace-fixed',topseq,cv,len(compat),active,False),('seq-combined-fixed',topseq,cv,len(compat),active+['-Pround_c1_tb.FPATAN_PC53_FIXED=1'],False),
           ('unit-previous','fpatan_reduced_vectoring_tb',old_unit,old_r['unit_rows'],['-Pfpatan_reduced_vectoring_tb.NO_ROTATION=1'],False),
           ('unit-common','fpatan_pc64_general_tb',cu.with_name('vectors.hex'),ru['cases'],[],False),
           ('seq-previous-reduced',topseq,old_seq,old_r['rows'],active,False),('seq-previous-pc64',topseq,old64seq,old64r['rows'],active,False),('seq-common',topseq,cr.with_name('vectors.hex'),rc['rows'],active,False),
           ('seq-mixed',topseq,mv,len(mixed),active,False)]
    plans.extend((k+'-negative',topunit,out/(k+'.hex'),1,[f'-P{topunit}.CANCELLATIONS=0'],True) for k in sorted(neg))
    plans.extend((k+'-disabled',topseq,out/f'cancel-{k}.hex',1,params,True) for k in ('pc24','equal'))
    # Long/short PC53 use witnesses in the old table bands for priority;
    # a separate witness below d24 must be rejected with the new flag off.
    w=next(r for r in primary if pc(r)==2 and 15<=gap(r)<=23);write_fixture(out/'disabled-pc53.hex',[w]);plans.append(('pc53-disabled',topseq,out/'disabled-pc53.hex',1,params,True))
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    files=[*rtl,*benches.values(),Path(__file__).resolve(),*sorted((ROOT/'verification').glob('fpatan*reference.py'))];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(plan):
        name,top,vec,count,opts,negative=plan;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top==topseq else [producer]
        if negative and top==topunit:
            s=producer.read_text()
            def rep(old,new):
                nonlocal s
                assert s.count(old)==1,(name,old);s=s.replace(old,new)
            if name=='equal-negative':rep("80'h3ffec90fdaa22168c235","80'h3ffec90fdaa22168c234")
            elif name=='integer-negative':rep("q67<={66'd0,divide_take}","q67<=0")
            elif name=='renorm-negative':rep("original_exponent-15'd1,no_rotation_pc24[25:0]","original_exponent,no_rotation_pc24[25:0]");rep("original_exponent-15'd2,no_rotation_pc24[24:0]","original_exponent,no_rotation_pc24[24:0]")
            elif name=='clear-negative':rep("no_rotation_cell[0] && q67[66:40]<=27'h5555555","no_rotation_cell[0]")
            elif name=='borrow-negative':rep("no_rotation_cell=q67[66:40]-27'd1","no_rotation_cell=q67[66:40]")
            elif name=='shift-negative':rep("6'(({1'b0,request_no_rotation_gap}-7'd15)<<1)","6'((({1'b0,request_no_rotation_gap}-7'd15)<<1)+7'd1)")
            elif name=='skip-negative':rep("original_exponent<=15'd16350","original_exponent<=15'd16351")
            mut=folder/producer.name;mut.write_text(s,newline='\n');sources=[mut]
        cmd=[str(iv),'-g2012','-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        p=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-3000:])
        p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if negative:assert p.returncode and b'FATAL' in raw and (top!=topunit or b'exact result' in raw or (name=='skip-negative' and b'response only at path-specific enabled edge' in raw)),(name,raw)
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-4000:])
        entry=dict(name=name,cases=count,expected_negative=negative,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(entry,flush=True);return entry
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:tests=list(pool.map(run,plans))
    assert hashes=={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    report=dict(schema='palim8087-fpatan-no-rotation-rtl-v1',passed=True,rows=len(rows),primary_rows=len(primary),compat_rows=len(compat),counts=counts,unit_rows=len(unit),cancellations=17,latencies={'PC24':68,'PC53_d15_30':180,'PC53_d31_63':68,'equal':1},tests=tests,inputs_sha256=inputs,source_sha256=hashes,rows_sha256=sha(out/'rows.json'),unit_fixture_sha256=sha(uf),primary_fixture_sha256=sha(seq),compat_fixture_sha256=sha(cv),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
