# SPDX-License-Identifier: GPL-3.0-or-later
"""RTL and atomic retirement of zero-Y FPATAN against E8087 captures."""
import argparse,json,os,re,subprocess
from pathlib import Path
from random import Random
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture
from fpatan_zero_v2_reference import evaluate


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('output','masks','iverilog-bin'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    prior=json.loads((ROOT/'evidence/fpatan-reduced-underflow-20261208.json').read_bytes());assert prior['passed'];inputs={}
    def old(n):
        v=prior['evidence'][n];f=Path(v['path']);assert sha(f)==v['sha256'];inputs[n]=v['sha256'];return f
    masks=json.loads(a.masks.read_bytes());assert masks['passed'];inputs['masks']=sha(a.masks)
    rows=[];counts=Counter();neg={}
    def add(r,name,seeded=False):
        x,y=(int(r[k],16) for k in ('x','y'));v,flags,tag,c1=evaluate(x,y);cw=int(r['cw' if seeded else 'control'],16)
        assert r['result']==f'{v:020X}' and r['tag']==tag and int(r['sw'],16)&0x3a3f==0x3820 and (not seeded or r['matched'])
        e=x>>64
        row=make_record(len(rows),dict(kind='fpatan',group=f'zero-y/{name}/e{e}',opcode=0xd9f3,a=x,b=y,pc=r['pc'],rc=r['rc'],cw=cw,prior_c1=r['prior_c1'] if seeded else len(rows)%2,expected=v,flags=flags,expected_c1=c1,memory_width=0),True,True)
        assert row['result_tag']==(0 if tag=='3FFF' else 1);rows.append(row);counts[name]+=1
        if e==16:neg.setdefault('clamp',row)
        if e==63 and y:neg.setdefault('early-sign',row)
        if e==64 and y:neg.setdefault('late-sign',row)
        if e==16382:neg.setdefault('tag-zero',row)
        if r.get('prior_c1')==1:neg.setdefault('c1',row)
    for name,cap in (('scout','zero-scout'),('holdout','zero-holdout'),('holdout-v2','zero-v2-holdout')):
        for r in json.loads(old(cap+'/result.json').read_bytes())['results']:add(r,name)
    for r in masks['results']:add(r,'masks',True)
    assert len(rows)==3024 and counts=={'scout':384,'holdout':1824,'holdout-v2':432,'masks':384} and len(neg)==5
    out.mkdir(parents=True);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n');seq=out/'vectors.hex';write_fixture(seq,rows)
    u=json.loads(old('rtl/result.json').read_bytes());uvec=old('rtl/vectors.hex');normal=old('rtl/normal.hex');mixed_prior=old('rtl/mixed.hex');orows=json.loads(old('rtl/rows.json').read_bytes());rng=Random(8087355)
    mix=rng.sample(rows,512)+rng.sample(orows,512);rng.shuffle(mix);mixed=out/'mixed.hex';write_fixture(mixed,mix)
    for n,r in neg.items():write_fixture(out/(n+'.hex'),[r])
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';numeric=ROOT/'rtl/palim8087_numeric_slice.sv'
    params=['-Pround_c1_tb.FPATAN_'+k+'=1' for k in ('SHORT','MIDDLE','PC64_GAP33','SUB33','PC64_GENERAL','TINY','PC64_VECTORING','REDUCED_VECTORING','NO_ROTATION','REDUCED_UNDERFLOW')];active=params+['-Pround_c1_tb.FPATAN_ZERO_Y=1']
    plans=[('seq-zero',seq,len(rows),active,False),('seq-zero-c1-off',seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),('seq-prior-u',uvec,u['rows'],active,False),('seq-normal-boundary',normal,448,active,False),('seq-prior-mixed',mixed_prior,2048,active,False),('seq-mixed',mixed,len(mix),active,False),('disabled-negative',out/'clamp.hex',1,params,True),('tiny-disabled-negative',out/'clamp.hex',1,active+['-Pround_c1_tb.FPATAN_TINY=0'],True)]
    plans += [(k+'-negative',out/(k+'.hex'),1,active,True) for k in neg]
    mutations={'clamp-negative':("operand_a[78:64]<15'd16 ? 15'h3fee", "operand_a[78:64]<15'd17 ? 15'h3fee"),'early-sign-negative':('operand_b[79] && !fpatan_zero_early','operand_b[79]'),'late-sign-negative':('operand_b[79] && !fpatan_zero_early',"1'b0"),'tag-zero-negative':("completion_tag<=fpatan_zero_exponent==15'd0 ? 2'd1 : 2'd0;","completion_tag<=2'd0;"),'c1-negative':("if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=0;end\n                            state<=WRITE_REQUEST;\n                        end else if(fpatan_tiny_kind", "if(EXPERIMENTAL_ROUND_C1)begin rounding_c1_valid<=1;rounding_c1<=1;end\n                            state<=WRITE_REQUEST;\n                        end else if(fpatan_tiny_kind")}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');files=[*rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_zero_v2_reference.py'];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(t):
        name,vec,count,opts,bad=t;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl
        if name in mutations:
            before,after=mutations[name];s=numeric.read_text();assert s.count(before)==1,name
            mod=folder/numeric.name;mod.write_text(s.replace(before,after),encoding='utf-8',newline='\n');sources=[mod if p==numeric else p for p in rtl]
        cmd=[str(iv),'-g2012','-s','round_c1_tb',*opts,'-o',str(sim),*map(str,sources),str(bench)];p=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-3000:])
        p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if bad:assert p.returncode and b'FATAL' in raw,(name,raw[-500:])
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-4000:])
        e=dict(name=name,cases=count,expected_negative=bad,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(e,flush=True)
        if name=='seq-zero':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[e]),indent=2)+'\n',encoding='ascii')
        return e
    with ThreadPoolExecutor(max_workers=6) as pool:tests=list(pool.map(run,plans))
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    report=dict(schema='palim8087-fpatan-zero-rtl-v1',passed=True,rows=len(rows),counts=counts,tests=tests,source_sha256=hashes,inputs_sha256=inputs,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
