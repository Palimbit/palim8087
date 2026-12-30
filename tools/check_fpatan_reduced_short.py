# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the qualified short FPATAN words and retirement in the RTL."""
import argparse,json,os,re,subprocess
from hashlib import sha256
from pathlib import Path
from build_storage import is_build_output
from check_round_c1 import make_record
from check_mister_p87next import ROOT,pack,J,MASK
from fpatan_reduced_short_reference import evaluate

KEYS=('image','opcode','result','result_tag','flags','code','dest','pop','store_size','qualified','c1')
WIDTHS=(752,16,80,2,6,2,3,1,4,1,1)

def sha(p):return sha256(p.read_bytes()).hexdigest()

def make(index,x,y,cw,seed,group):
    pc,rc=(cw>>8)&3,(cw>>10)&3; result,c1=evaluate(x,y,pc,rc)
    return make_record(index,dict(kind='fpatan',group=group,opcode=0xd9f3,a=x,b=y,pc=pc,rc=rc,cw=cw,
        prior_c1=seed,expected=result,flags=32,expected_c1=c1,memory_width=0),True,True)

def write_fixture(path,rows):
    path.write_text(''.join(f'{pack(tuple(r[k] for k in KEYS),WIDTHS):0217x}\n' for r in rows),encoding='ascii',newline='\n')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('reference','seeded','output','iverilog-bin'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args(); out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    ref,seeded=(json.loads(path.read_bytes()) for path in (a.reference,a.seeded)); assert ref['passed'] and seeded['passed']
    out.mkdir(parents=True)
    # Inexact positive RC2 with b<a distinguishes fixed chopping + LSB; also
    # exercises cancellation before pop on the first vector.
    rows=[make(0,(16383<<64)|J+1,((16383-64)<<64)|J,0x08ff,0,'first-witness')]; old=[]
    for r in ref['results']:
        x,y,cw=(int(r[k],16) for k in ('x','y','control')); row=make(len(rows),x,y,cw,len(rows)%2,r['source']); assert row['result']==int(r['predicted'],16) and bool(row['c1'])==r['predicted_c1']; rows.append(row)
        if r.get('exact') is not None:
            z=make(len(old),x,y,cw,len(old)%2,'legacy-exact'); assert z['result']==int(r['exact'],16); z['qualified']=False; old.append(z)
    for r in seeded['rows']:
        row=make(len(rows),r['a'],r['b'],r['cw'],r['prior_c1'],r['group']); assert row['result']==r['expected'] and row['c1']==r['expected_c1']; rows.append(row)
    assert 0<len(rows)<=16384 and old
    (out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='ascii',newline='\n'); fixture=out/'vectors.hex'; write_fixture(fixture,rows)
    legacy=out/'legacy.hex'; write_fixture(legacy,old); first=out/'witness.hex'; write_fixture(first,rows[:1])
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']
    bench=ROOT/'sim/round_c1_tb.sv'; sources=[*rtl,bench,Path(__file__).resolve(),ROOT/'tools/check_round_c1.py',ROOT/'verification/fpatan_reduced_short_reference.py']; hashes={f.relative_to(ROOT).as_posix():sha(f) for f in sources}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog'); vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp'); env=dict(os.environ); env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    results=[]
    for label,short,c1,vec,count,negative in [('enabled',1,1,fixture,len(rows),False),('c1-disabled',1,0,fixture,len(rows),False),('legacy-exact',0,1,legacy,len(old),False),('legacy-rejects-witness',0,1,first,1,True)]:
        folder=out/label; folder.mkdir(); sim=folder/'sim.vvp'; cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={c1}',f'-Pround_c1_tb.FPATAN_SHORT={short}', '-Pround_c1_tb.FPATAN_TINY=1','-o',str(sim),*map(str,rtl),str(bench)]
        r=subprocess.run(cmd,env=env,capture_output=True,timeout=120); (folder/'compile.log').write_bytes(r.stdout+r.stderr); assert not r.returncode,(label,r.stderr[-3000:]); r=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(count)],env=env,capture_output=True,timeout=3600); raw=r.stdout+r.stderr; log=folder/'run.log'; log.write_bytes(raw)
        found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if negative:assert r.returncode and b'FATAL' in raw,(label,raw)
        else:assert not r.returncode and found and int(found[2])==count,(label,raw[-3000:])
        result=dict(label=label,cases=count,expected_negative=negative,exit=r.returncode,checks=int(found[1]) if found else 0,final_commits=int(found[3]) if found else 0,log_sha256=sha(log)); results.append(result); print(result,flush=True); sim.unlink()
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in sources}
    report=dict(schema='palim8087-fpatan-reduced-short-sequencer-v1',passed=True,rows=len(rows),legacy_exact_cases=len(old),default_enabled=False,original_chip_tested=False,reference_sha256=sha(a.reference),seeded_sha256=sha(a.seeded),rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(fixture),source_sha256=hashes,steps=results)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')

if __name__=='__main__':main()
