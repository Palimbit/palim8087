# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the serial PC64 residue producer against frozen E8087 observations."""
import argparse,json,os,re,subprocess
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_f2xm1_neighborhood import ROOT
from fpatan_pc64_general_qualified_reference import evaluate,J,MASK

def sha(p):return sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--capture',type=Path,action='append',required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new output required')
    records=[];inputs=[]
    for file in a.capture:
        raw=json.loads(file.read_bytes());assert not raw.get('failures',[])
        inputs.append(dict(path=str(file),sha256=sha(file)))
        for rows in (raw['results'],raw.get('seeded',[])):
            for r in rows:
                if 'x' in r:x,y=(int(r[k],16) for k in ('x','y'));actual=int(r['result'],16)
                else:x,y=r['a'],r['b'];actual=r['expected'];assert r['fields_match'] and r['c1_match']
                result,_=evaluate(x,y);assert result==actual
                aa,bb=x&MASK,y&MASK;s=int(bb<aa);e=(x>>64)-(y>>64)+s;q67=(bb<<(66+s))//aa
                records.append((q67,e,s,actual))
    assert len(records)>=16125 and len(records)<=32768
    out.mkdir(parents=True);vec=out/'vectors.hex'
    vec.write_text(''.join(f'{((((q<<6)|e)<<1|s)<<80)|v:039x}\n' for q,e,s,v in records),encoding='ascii',newline='\n')
    rtl=ROOT/'rtl/palim8087_fpatan_pc64_general.sv';bench=ROOT/'sim/fpatan_pc64_general_tb.sv'
    sources={f.relative_to(ROOT).as_posix():sha(f) for f in (rtl,bench,Path(__file__).resolve(),ROOT/'verification/fpatan_pc64_general_qualified_reference.py')}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    sim=out/'sim.vvp';cmd=[str(iv),'-g2012','-s','fpatan_pc64_general_tb','-o',str(sim),str(rtl),str(bench)]
    r=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(out/'compile.log').write_bytes(r.stdout+r.stderr);assert not r.returncode,r.stderr[-2000:]
    r=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(len(records))],env=env,capture_output=True,timeout=3600)
    raw=r.stdout+r.stderr;(out/'run.log').write_bytes(raw);m=re.search(rb'PASS PC64 general residue: (\d+) checks, (\d+) vectors, 10 cancellations',raw)
    assert not r.returncode and m and int(m[2])==len(records),raw[-3000:];sim.unlink()
    report=dict(schema='palim8087-fpatan-pc64-general-unit-v1',passed=True,cases=len(records),checks=int(m[1]),cancellations=10,enabled_edges_after_accept=151,sources_sha256=sources,inputs=inputs,fixture_sha256=sha(vec),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
    print(report['cases'],report['checks'],flush=True)
if __name__=='__main__':main()
