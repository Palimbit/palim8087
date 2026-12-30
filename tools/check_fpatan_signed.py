# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify normal signed FPATAN with frozen E8087 observations and mixed old paths."""
import argparse,json,os,re,subprocess
from pathlib import Path
from random import Random
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_round_c1 import make_record
from check_fpatan_reduced_short import sha,write_fixture


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('output','iverilog-bin','u-c1'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    prior=json.loads((ROOT/'evidence/fpatan-zero-y-20261208.json').read_bytes());assert prior['passed'];inputs={}
    def old(name):
        r=prior['evidence'][name];f=Path(r['path']);assert sha(f)==r['sha256'];inputs[name]=r['sha256'];return f
    rows=[];counts=Counter();negative={}
    uc=json.loads(a.u_c1.read_bytes());assert uc['passed'];inputs['u-c1']=sha(a.u_c1)
    for scope,ref in [('scout','sign-order-scout'),('holdout','sign-holdout'),('masks','sign-masks'),('u-c1',None)]:
        cap=uc if ref is None else json.loads(old(ref+'/result.json').read_bytes());assert cap.get('passed',cap.get('capture_completed'))
        for r in cap['results']:
            if r.get('reverse'):continue
            x,y=(int(r[k],16) for k in ('x','y'));cw=int(r.get('cw',r.get('control')),16);sw=int(r['sw'],16);word=int(r['result'],16);flags=sw&63;c1=sw>>9&1
            row=make_record(len(rows),dict(kind='fpatan',group=f'signed/{scope}/d{r["gap"]}',opcode=0xd9f3,a=x,b=y,pc=r['pc'],rc=r['rc'],cw=cw,prior_c1=r.get('prior_c1',len(rows)%2),expected=word,flags=flags,expected_c1=c1,memory_width=0),True,True)
            assert row['result_tag']=={'3FFF':0,'7FFF':1,'BFFF':2}[r['tag']];rows.append(row);counts[scope]+=1
            mixed=(x>>79)^(y>>79);d=r['gap'];pc=r['pc'];rc=r['rc']
            if scope=='u-c1' and r['direct_increment']!=c1:negative.setdefault('precarry',row)
            if d==63 and mixed:negative.setdefault('early-sign',row)
            if d==64 and mixed and rc==1 and c1:negative.setdefault('rc-swap',row)
            if d==64 and mixed:negative.setdefault('late-sign',row)
            if d==64 and mixed and pc==3 and c1:negative.setdefault('pc64-c1',row)
    assert counts=={'scout':624,'holdout':1536,'masks':768,'u-c1':928} and len(negative)==5
    out.mkdir(parents=True);seq=out/'vectors.hex';write_fixture(seq,rows);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    zero=old('final/rtl/vectors.hex');zr=json.loads(old('final/rtl/rows.json').read_bytes());prior_mix=old('final/rtl/mixed.hex');rng=Random(0x8087f359);mixed=rng.sample(rows,512)+rng.sample(zr,512);rng.shuffle(mixed);mv=out/'mixed.hex';write_fixture(mv,mixed)
    for n,r in negative.items():write_fixture(out/(n+'.hex'),[r])
    active=['-Pround_c1_tb.FPATAN_'+k+'=1' for k in ('SHORT','MIDDLE','PC64_GAP33','SUB33','PC64_GENERAL','TINY','PC64_VECTORING','REDUCED_VECTORING','NO_ROTATION','REDUCED_UNDERFLOW','ZERO_Y','SIGNED')]
    plans=[('seq-signed',seq,len(rows),active,False),('seq-signed-c1-off',seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),('seq-zero',zero,len(zr),active,False),('seq-mixed',mv,len(mixed),active,False),('seq-prior-mixed',prior_mix,1024,active,False),('disabled-negative',out/'late-sign.hex',1,[x for x in active if 'SIGNED' not in x],True)]
    mutations={'early-sign-negative':("fpatan_exponent_gap>=16'd64 && (operand_a[79]^operand_b[79])","fpatan_exponent_gap>=16'd63 && (operand_a[79]^operand_b[79])"),'late-sign-negative':("{fpatan_late_negative,result_raw[78:0]}","{1'b0,result_raw[78:0]}"),'rc-swap-negative':("~saved_rounding : saved_rounding;","saved_rounding : saved_rounding;"),'precarry-negative':("&& !arithmetic_underflow_precarry;",";"),'pc64-c1-negative':("rounding_c1<=fpatan_exponent_gap>=16'd64 && (arithmetic_increased || fpatan_half_up) && !arithmetic_underflow_precarry;","rounding_c1<=0;")}
    plans += [(n+'-negative',out/(n+'.hex'),1,active,True) for n in negative]
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';numeric=ROOT/'rtl/palim8087_numeric_slice.sv';iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');files=[*rtl,bench,Path(__file__).resolve()];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(t):
        name,vec,count,opts,bad=t;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl
        if name in mutations:
            before,after=mutations[name];s=numeric.read_text();assert s.count(before)==1,name;mod=folder/numeric.name;mod.write_text(s.replace(before,after),encoding='utf8',newline='\n');sources=[mod if p==numeric else p for p in rtl]
        p=subprocess.run([str(iv),'-g2012','-s','round_c1_tb',*opts,'-o',str(sim),*map(str,sources),str(bench)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-3000:]);p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if bad:assert p.returncode and b'FATAL' in raw,(name,raw[-1000:])
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-2000:])
        e=dict(name=name,cases=count,expected_negative=bad,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(e,flush=True)
        if name=='seq-signed':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[e]),indent=2)+'\n',encoding='ascii')
        return e
    with ThreadPoolExecutor(max_workers=4) as pool:tests=list(pool.map(run,plans))
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};report=dict(schema='palim8087-fpatan-signed-rtl-v1',passed=True,rows=len(rows),counts=counts,tests=tests,source_sha256=hashes,inputs_sha256=inputs,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
