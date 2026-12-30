# SPDX-License-Identifier: GPL-3.0-or-later
"""Special FPATAN cases and final combined sign/positive regression."""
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
    for k in ('output','iverilog-bin','raw','endpoints','signed'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    raw=json.loads(a.raw.read_bytes());ep=json.loads(a.endpoints.read_bytes());si=json.loads(a.signed.read_bytes());assert raw['passed'] and ep['passed'] and si['passed'];prior=json.loads((ROOT/'evidence/fpatan-zero-y-20261208.json').read_bytes());assert prior['passed'];inputs={'raw':sha(a.raw),'endpoints':sha(a.endpoints),'signed':sha(a.signed)}
    def src(n):
        p=Path(prior['evidence'][n]['path']);assert sha(p)==prior['evidence'][n]['sha256'];inputs[n]=sha(p);return p
    rows=[];counts=Counter();neg={};families={}
    for scope,cases in [('raw-replayed',raw['replayed']),('raw-fresh',raw['results']),('endpoint',ep['results'])]:
        for r in cases:
            assert r['matched'];x,y=(int(r[k],16) for k in ('x','y'));cw=int(r['cw'],16);sw=int(r['sw'],16);word=int(r['result'],16);flags=sw&63;c1=sw>>9&1
            family=r['family'] if scope=='endpoint' else scope;row=make_record(len(rows),dict(kind='fpatan',group=f'special/{family}/'+str(r.get('gap',x>>64&32767)),opcode=0xd9f3,a=x,b=y,pc=r['pc'],rc=r['rc'],cw=cw,prior_c1=1,expected=word,flags=flags,expected_c1=c1,memory_width=0),True,True)
            top=row['top'];s=32+2*top;t=32+2*((top+1)%8);row['image']=(row['image']&~((3<<s)|(3<<t)))|(r['x_tag']<<s)|(r['y_tag']<<t)
            assert row['result_tag']=={'3FFF':0,'7FFF':1,'BFFF':2}[r['tag']];row['x_tag']=r['x_tag'];row['y_tag']=r['y_tag'];rows.append(row);counts[family]+=1;families.setdefault(family,[]).append(row)
            if scope.startswith('raw') and r.get('edge')==1 and r['pc']==3 and r['gap']==64:neg.setdefault('raw-bypass',row)
            if family=='equal-raw' and not x&(1<<63) and (x>>79)!=(y>>79):neg.setdefault('raw-equal',row)
            if family=='signed-zero' and (x>>64&32767)>=64:neg.setdefault('zero-x-sign',row)
    assert counts=={'raw-replayed':1824,'raw-fresh':288,'signed-zero':432,'equal-raw':960} and len(neg)==3
    out.mkdir(parents=True);seq=out/'vectors.hex';write_fixture(seq,rows);(out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n')
    ss=a.signed.with_name('vectors.hex');assert sha(ss)==si['fixture_sha256'];srows=json.loads(a.signed.with_name('rows.json').read_bytes());assert sha(a.signed.with_name('rows.json'))==si['rows_sha256'];rng=Random(0x8087F35E);mix=rng.sample(rows,512)+rng.sample(srows,512);rng.shuffle(mix);mv=out/'mixed.hex';write_fixture(mv,mix)
    zero=src('final/rtl/vectors.hex');prior_mix=src('final/rtl/mixed.hex');ur=json.loads((ROOT/'evidence/fpatan-reduced-underflow-20261208.json').read_bytes())['evidence']['rtl/vectors.hex'];prior_u=Path(ur['path']);assert sha(prior_u)==ur['sha256'];inputs['prior-u']=sha(prior_u)
    for n,r in neg.items():write_fixture(out/(n+'.hex'),[r]);
    for n,rs in families.items():write_fixture(out/(n+'.hex'),rs[:1])
    active=['-Pround_c1_tb.FPATAN_'+k+'=1' for k in ('SHORT','MIDDLE','PC64_GAP33','SUB33','PC64_GENERAL','TINY','PC64_VECTORING','REDUCED_VECTORING','NO_ROTATION','REDUCED_UNDERFLOW','ZERO_Y','SIGNED','RAW_SPECIAL')]
    plans=[('seq-special',seq,len(rows),active,False),('seq-special-c1-off',seq,len(rows),active+['-Pround_c1_tb.ENABLED=0'],False),('seq-signed',ss,si['rows'],active,False),('seq-signed-c1-off',ss,si['rows'],active+['-Pround_c1_tb.ENABLED=0'],False),('seq-zero',zero,3024,active,False),('seq-prior-u',prior_u,13808,active,False),('seq-mixed',mv,len(mix),active,False),('seq-prior-mixed',prior_mix,1024,active,False),('disabled-negative',out/'raw-bypass.hex',1,[x for x in active if 'RAW_SPECIAL' not in x],True)]
    plans += [(n+'-cancel',out/(n+'.hex'),1,active,False) for n in families]
    mutations={'raw-bypass-negative':("else if(special_handled && !fpatan_raw_normalized)begin","else if(special_handled)begin"),'raw-equal-negative':("operand_a[78:0]==operand_b[78:0] && saved_tag_a==saved_tag_b","operand_a==operand_b && saved_tag_a==saved_tag_b"),'zero-x-sign-negative':("(operand_b[79] ^ (EXPERIMENTAL_FPATAN_SIGNED && operand_a[79])) && !fpatan_zero_early","operand_b[79] && !fpatan_zero_early")}
    plans += [(n+'-negative',out/(n+'.hex'),1,active,True) for n in neg]
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];bench=ROOT/'sim/round_c1_tb.sv';numeric=ROOT/'rtl/palim8087_numeric_slice.sv';iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','');files=[*rtl,bench,Path(__file__).resolve()];hashes={f.relative_to(ROOT).as_posix():sha(f) for f in files}
    def run(t):
        name,vec,count,opts,bad=t;folder=out/name;folder.mkdir();sim=folder/'sim.vvp';sources=rtl
        if name in mutations:
            before,after=mutations[name];s=numeric.read_text();assert s.count(before)==1,name;mod=folder/numeric.name;mod.write_text(s.replace(before,after),encoding='utf8',newline='\n');sources=[mod if p==numeric else p for p in rtl]
        p=subprocess.run([str(iv),'-g2012','-s','round_c1_tb',*opts,'-o',str(sim),*map(str,sources),str(bench)],env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,(name,p.stderr[-3000:]);p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600);raw=p.stdout+p.stderr;(folder/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw)
        if bad:assert p.returncode and b'FATAL' in raw,(name,raw[-1000:])
        else:assert not p.returncode and m and int(m[2])==count,(name,raw[-2000:])
        e=dict(name=name,cases=count,expected_negative=bad,exit=p.returncode,checks=int(m[1]) if m else 0,log_sha256=sha(folder/'run.log'));sim.unlink();print(e,flush=True)
        if name=='seq-special':(out/'pin-input.json').write_text(json.dumps(dict(passed=True,rows=len(rows),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),tests=[e]),indent=2)+'\n',encoding='ascii')
        return e
    with ThreadPoolExecutor(max_workers=5) as pool:tests=list(pool.map(run,plans))
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in files};report=dict(schema='palim8087-fpatan-special-rtl-v1',passed=True,rows=len(rows),counts=counts,tests=tests,source_sha256=hashes,inputs_sha256=inputs,rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(seq),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
