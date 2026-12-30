# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify masked and wrapped tiny FPATAN against frozen E8087 observations."""
import argparse,json,os,re,subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_reduced_underflow_reference import J,MASK,BITS,evaluate
from fpatan_reduced_short_reference import evaluate as normal_short
from fpatan_pc64_fixed_vector_corrected_reference import vector

def unit_record(row):
    a,b=row['a']&MASK,row['b']&MASK;d=(row['a']>>64)-(row['b']>>64);cw=row['cw'];pc,rc,um=cw>>8&3,cw>>10&3,cw>>4&1
    v,flags,tag,inc=evaluate(row['a'],row['b'],pc,rc,um)
    assert v==row['result'] and flags==row['flags'] and inc==row['c1'] and {'3FFF':0,'7FFF':1,'BFFF':2}[tag]==row['result_tag']
    shifts=min(68,d-(16339 if pc==0 else 16368));edges=68+shifts if um else 68
    n=((((((((a<<64|b)<<16|d)<<2|pc)<<2|rc)<<1|um)<<80|v)<<1|inc)<<9)|edges
    return f'{n:060x}',edges

def make(index,r,source,seeded=False):
    x,y=(int(r[k],16) for k in ('x','y'));pc,rc,um=r['pc'],r['rc'],r['um'];cw=int(r['cw' if seeded else 'control'],16)
    v=evaluate(x,y,pc,rc,um)
    if v is None:return None
    w,flags,tag,inc=v
    assert int(r['result'],16)==w and r['tag']==tag and int(r['sw'],16)&0x3a3f==0x3800|flags|inc<<9
    if seeded:assert r['matched']
    return make_record(index,dict(kind='fpatan',group=source+'/'+r.get('family','seeded'),opcode=0xd9f3,a=x,b=y,pc=pc,rc=rc,cw=cw,prior_c1=r['prior_c1'] if seeded else index%2,expected=w,flags=flags,expected_c1=inc,memory_width=0),True,True)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--jobs',type=int,default=6)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    prior=json.loads((ROOT/'evidence/fpatan-no-rotation-20261208.json').read_bytes());assert prior['passed'];refs=prior['evidence'];inputs={}
    def old(name,ref=refs,label='no-rotation'):
        f=Path(ref[name]['path']);assert sha(f)==ref[name]['sha256'];inputs[label+'/'+name]=sha(f);return f
    scout=json.loads(old('reduced-underflow-scout/result.json').read_bytes());hold=json.loads(old('reduced-underflow-holdout/result.json').read_bytes());assert hold['passed']
    rows=[];normal=[];counts=Counter()
    for name,cap in (('scout',scout),('holdout',hold)):
        for r in cap['results']:
            v=make(len(rows),r,name)
            if v is not None:rows.append(v);counts[name]+=1
            elif name=='scout':
                x,y=int(r['x'],16),int(r['y'],16);pc,rc=r['pc'],r['rc'];cw=int(r['control'],16);w,inc=normal_short(x,y,pc,rc)
                assert r['result']==f'{w:020X}' and int(r['sw'],16)&0x3a3f==0x3820|int(inc)<<9
                normal.append(make_record(len(normal),dict(kind='fpatan',group='normal-boundary',opcode=0xd9f3,a=x,b=y,pc=pc,rc=rc,cw=cw,prior_c1=len(normal)%2,expected=w,flags=32,expected_c1=int(inc),memory_width=0),True,True))
    for r in hold['seeded']:rows.append(make(len(rows),r,'seeded',True));counts['seeded']+=1
    assert len(rows)==13808 and len(normal)==448 and counts=={'scout':6176,'holdout':7424,'seeded':208}
    for i,um in enumerate((1,0)):
        j=next(j for j,r in enumerate(rows) if j>=i and r['cw']>>4&1==um and r['c1']==1);rows[i],rows[j]=rows[j],rows[i]
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    seq=out/'vectors.hex';write_fixture(seq,rows)
    nv=out/'normal.hex';write_fixture(nv,normal)
    for i,k in enumerate(('masked','unmasked')):write_fixture(out/f'cancel-{k}.hex',rows[i:i+1])
    unit=[];latency=Counter();neg={};seqneg={}
    for r in rows:
        u,e=unit_record(r);unit.append(u);pc,rc,um=r['cw']>>8&3,r['cw']>>10&3,r['cw']>>4&1;d=(r['a']>>64)-(r['b']>>64);a0,b0=r['a']&MASK,r['b']&MASK;w=r['result']
        latency[f'pc{pc}/um{um}/{e}']+=1
        if um:
            if evaluate(r['a'],r['b'],pc,rc,um,True)[0]!=w:neg.setdefault('tie-even',u)
            if rc==2 and d>=16446 and r['c1']==1:neg.setdefault('sticky',u)
            if rc==0 and d>=16446 and b0>=a0 and w==0:neg.setdefault('saturate',f'{(int(u,16)&~511)|135:060x}')
            if pc==0 and w!=0:neg.setdefault('grid',u)
            if w==0:seqneg.setdefault('zero-flags',r)
            if w==J:seqneg.setdefault('pseudo-tag',r)
        else:
            neg.setdefault('wrap-exp',u)
            if rc==2 and (b0<<BITS[pc])%a0!=0:neg.setdefault('wrap-tail',u)
        if r['c1']:seqneg.setdefault('c1',r)
        if pc==0:seqneg.setdefault('disabled-pc24',r)
        else:seqneg.setdefault('disabled-pc53',r)
    assert set(neg)=={'tie-even','sticky','saturate','grid','wrap-exp','wrap-tail'} and set(seqneg)=={'zero-flags','pseudo-tag','c1','disabled-pc24','disabled-pc53'}
    uf=out/'unit.hex';uf.write_text('\n'.join(unit)+'\n',encoding='ascii',newline='\n')
    for k,u in neg.items():(out/(k+'.hex')).write_text(u+'\n',encoding='ascii')
    for k,r in seqneg.items():write_fixture(out/(k+'.hex'),[r])
    oldr=json.loads(old('rtl-verified/result.json').read_bytes());oldp=old('rtl-verified/primary.hex');oldc=old('rtl-verified/compat.hex');oldu=old('rtl-verified/unit.hex')
    red=json.loads((ROOT/'evidence/fpatan-reduced-vectoring-20261208.json').read_bytes());pc64=json.loads((ROOT/'evidence/fpatan-vectoring-20261207.json').read_bytes())
    oldredr=json.loads(old('rtl-final/result.json',red['evidence'],'reduced').read_bytes());oldreds=old('rtl-final/vectors.hex',red['evidence'],'reduced');oldredu=old('rtl-final/unit.hex',red['evidence'],'reduced')
    old64r=json.loads(old('rtl-final/result.json',pc64['evidence'],'pc64').read_bytes());old64s=old('rtl-final/vectors.hex',pc64['evidence'],'pc64')
    cr=(Path(os.environ.get('PALIM8087_BUILDS','build'))/'palim8087-fpatan-pc64-general-20261206/build/sequencer-qualified/result.json');assert sha(cr)==old64r['inputs']['prior_common_sequencer'];rc=json.loads(cr.read_bytes());assert sha(cr.with_name('vectors.hex'))==rc['fixture_sha256']
    rng=Random(0x8087F350)
    nrrows=json.loads(old('rtl-verified/rows.json').read_bytes());redrows=json.loads(old('rtl-final/rows.json',red['evidence'],'reduced').read_bytes());pc64rows=json.loads(old('rtl-final/rows.json',pc64['evidence'],'pc64').read_bytes())
    mixed=rng.sample(rows,512)+rng.sample(nrrows,512)+rng.sample(redrows,512)+rng.sample(pc64rows,512);rng.shuffle(mixed);mv=out/'mixed.hex';write_fixture(mv,mixed)
    # D14's first-only path leaves rotation_path=10. With both flags
    # active, a subsequent U or direct quotient must still take 66 steps.
    d14receipt=json.loads((ROOT/'evidence/fpatan-d14-20261207.json').read_bytes());d14r=json.loads(old('rtl-corrected/result.json',d14receipt['evidence'],'d14').read_bytes());d14rows=Path(d14receipt['evidence']['rtl-corrected/result.json']['path']).with_name('rows.json');assert sha(d14rows)==d14r['rows_sha256']
    fast=[r for r in json.loads(d14rows.read_bytes()) if vector(r['a']&MASK,r['b']&MASK,14)[1]==(14,)]
    combined=[r for pair in zip(rng.sample(fast,128),rng.sample(rows,64)+rng.sample(nrrows,64)) for r in pair];fv=out/'fast-mixed.hex';write_fixture(fv,combined)
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';numeric=ROOT/'rtl/palim8087_numeric_slice.sv'
    topunit='fpatan_reduced_underflow_tb';topseq='round_c1_tb';benches={k:ROOT/'sim'/f'{k}.sv' for k in (topunit,topseq,'fpatan_reduced_vectoring_tb','fpatan_no_rotation_tb')}
    params=['-Pround_c1_tb.FPATAN_SHORT=1','-Pround_c1_tb.FPATAN_MIDDLE=1','-Pround_c1_tb.FPATAN_PC64_GAP33=1','-Pround_c1_tb.FPATAN_SUB33=1','-Pround_c1_tb.FPATAN_PC64_GENERAL=1','-Pround_c1_tb.FPATAN_TINY=1','-Pround_c1_tb.FPATAN_PC64_VECTORING=1','-Pround_c1_tb.FPATAN_REDUCED_VECTORING=1','-Pround_c1_tb.FPATAN_NO_ROTATION=1'];active=params+['-Pround_c1_tb.FPATAN_REDUCED_UNDERFLOW=1']
    plans=[('unit-u',topunit,uf,len(unit),[],False),('seq-u',topseq,seq,len(rows),active,False),('seq-u-c1-off',topseq,seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),('seq-normal-boundary',topseq,nv,len(normal),active,False),
           ('seq-prior-primary',topseq,oldp,oldr['primary_rows'],active,False),('seq-prior-compat',topseq,oldc,oldr['compat_rows'],active,False),('seq-prior-rot-reduced',topseq,oldreds,oldredr['rows'],active,False),('seq-prior-rot-pc64',topseq,old64s,old64r['rows'],active,False),('seq-prior-common',topseq,cr.with_name('vectors.hex'),rc['rows'],active,False),
           ('unit-prior-direct','fpatan_no_rotation_tb',oldu,oldr['unit_rows'],[],False),('unit-prior-vectoring','fpatan_reduced_vectoring_tb',oldredu,oldredr['unit_rows'],['-Pfpatan_reduced_vectoring_tb.NO_ROTATION=1'],False),
           ('seq-mixed',topseq,mv,len(mixed),active,False),('seq-fast-mixed',topseq,fv,len(combined),active+['-Pround_c1_tb.FPATAN_PC64_D14=1','-Pround_c1_tb.FPATAN_PC64_FIRST_ROTATION=1'],False)]
    plans.extend((k+'-negative',topunit,out/(k+'.hex'),1,[f'-P{topunit}.CANCELLATIONS=0'],True) for k in sorted(neg))
    plans.extend((k+'-negative',topseq,out/(k+'.hex'),1,params if k.startswith('disabled') else active,True) for k in sorted(seqneg))
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    files=[*rtl,*benches.values(),Path(__file__).resolve(),*sorted((ROOT/'verification').glob('fpatan*reference.py'))];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(plan):
        name,top,vec,count,opts,bad=plan;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl if top==topseq else [producer]
        if bad and not name.startswith('disabled'):
            mutate=producer if top==topunit else numeric;s=mutate.read_text()
            def rep(old,new):
                nonlocal s
                assert s.count(old)==1,(name,old);s=s.replace(old,new)
            if name=='tie-even-negative':rep("(u_rc==2'd0 && u_guard)","(u_rc==2'd0 && u_guard && (u_sticky || q67[0]))")
            elif name=='sticky-negative':rep("(u_rc==2'd2 && (u_guard || u_sticky))","(u_rc==2'd2 && u_guard)")
            elif name=='saturate-negative':rep("7'd68 : 7'(request_underflow_gap","7'd67 : 7'(request_underflow_gap")
            elif name=='grid-negative':rep("{u_cell[23:0],40'd0}","{1'b0,u_cell[23:0],39'd0}")
            elif name=='wrap-exp-negative':rep("16'd40959-request_underflow_gap","16'd40958-request_underflow_gap")
            elif name=='wrap-tail-negative':rep("u_rc==2'd2 && u_wrapped_tail","1'b0")
            elif name=='zero-flags-negative':rep("(fpatan_reduced_underflow && !fpatan_u_zero) ? 6'd48","(fpatan_reduced_underflow) ? 6'd48")
            elif name=='pseudo-tag-negative':rep("(fpatan_u_zero ? 2'd1 : 2'd2)","(fpatan_u_zero ? 2'd1 : 2'd0)")
            elif name=='c1-negative':rep("rounding_c1<=fpatan_common_increment","rounding_c1<=0")
            m=folder/mutate.name;m.write_text(s,newline='\n');sources=[m if p==mutate else p for p in sources]
        cmd=[str(iv),'-g2012','-s',top,*opts,'-o',str(sim),*map(str,sources),str(benches[top])]
        p=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-3000:])
        p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if bad:assert p.returncode and b'FATAL' in raw and (top!=topunit or b'exact result' in raw),(name,raw)
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-4000:])
        e=dict(name=name,cases=count,expected_negative=bad,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(e,flush=True)
        if name=='seq-u':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[e]),indent=2)+'\n',encoding='ascii')
        return e
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:tests=list(pool.map(run,plans))
    assert hashes=={p.relative_to(ROOT).as_posix():sha(p) for p in files}
    report=dict(schema='palim8087-fpatan-reduced-underflow-rtl-v1',passed=True,rows=len(rows),normal_boundary=len(normal),counts=counts,unit_rows=len(unit),latency=latency,cancellations=7,tests=tests,source_sha256=hashes,inputs_sha256=inputs,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),unit_fixture_sha256=sha(uf),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
