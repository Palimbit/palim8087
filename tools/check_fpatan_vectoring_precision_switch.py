# SPDX-License-Identifier: GPL-3.0-or-later
"""Reorder all three FPATAN residue modes and test independent reduced enable."""
import argparse,json,os,re,subprocess
from pathlib import Path
from random import Random
from build_storage import is_build_output
from check_mister_p87next import ROOT
from check_fpatan_reduced_short import sha,write_fixture

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--reduced',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--iverilog-bin',type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    r=json.loads(a.reduced.read_bytes());assert r['passed'];uf=a.reduced.with_name('unit.hex');rf=a.reduced.with_name('rows.json');assert sha(uf)==r['unit_fixture_sha256'] and sha(rf)==r['rows_sha256']
    prior=json.loads((ROOT/'evidence/fpatan-vectoring-20261207.json').read_bytes());pr=Path(prior['evidence']['rtl-final/rows.json']['path']);assert sha(pr)==prior['evidence']['rtl-final/rows.json']['sha256']
    rows=json.loads(rf.read_bytes())+json.loads(pr.read_bytes());unit=uf.read_text().splitlines();assert len(unit)==30107
    rng=Random(0x8087F334);chosen=[];selected=[]
    for pc in (0,2,3):
        chosen.extend(rng.sample([u for u in unit[2:] if int(u,16)>>89&3==pc],512))
        selected.extend(rng.sample([r for r in rows if r['cw']>>8&3==pc],512))
    rng.shuffle(chosen);rng.shuffle(selected);chosen=unit[:2]+chosen
    out.mkdir(parents=True);uf2=out/'unit.hex';uf2.write_text('\n'.join(chosen)+'\n',encoding='ascii',newline='\n')
    vf=out/'mixed.hex';write_fixture(vf,selected);vf2=out/'reduced-only.hex';write_fixture(vf2,[r for r in selected if r['cw']>>8&3!=3])
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv'];producer=ROOT/'rtl/palim8087_fpatan_pc64_general.sv'
    benches={k:ROOT/'sim'/f'{k}.sv' for k in ('round_c1_tb','fpatan_reduced_vectoring_tb')}
    sources=[*rtl,*benches.values(),Path(__file__).resolve()];hashes={p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog');vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp');env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    args=['-Pround_c1_tb.FPATAN_TINY=1','-Pround_c1_tb.FPATAN_REDUCED_VECTORING=1']
    plans=[('unit-mixed','fpatan_reduced_vectoring_tb',uf2,len(chosen),[]),
           ('seq-mixed','round_c1_tb',vf,len(selected),args+['-Pround_c1_tb.FPATAN_PC64_VECTORING=1']),
           ('seq-reduced-only','round_c1_tb',vf2,1024,args)]
    tests=[]
    for name,top,vec,n,params in plans:
        d=out/name;d.mkdir();sim=d/'sim.vvp';files=rtl if top=='round_c1_tb' else [producer]
        p=subprocess.run([str(iv),'-g2012','-s',top,*params,'-o',str(sim),*map(str,files),str(benches[top])],capture_output=True,env=env,timeout=120);(d/'compile.log').write_bytes(p.stdout+p.stderr);assert not p.returncode,p.stderr[-3000:]
        p=subprocess.run([str(vvp),str(sim),'+vectors='+str(vec),'+count='+str(n)],capture_output=True,env=env,timeout=3600);raw=p.stdout+p.stderr;(d/'run.log').write_bytes(raw);m=re.search(rb'PASS .*?: (\d+) checks, (\d+) vectors',raw);assert not p.returncode and m and int(m[2])==n,raw[-3000:]
        sim.unlink();tests.append(dict(name=name,cases=n,checks=int(m[1]),sha256=sha(d/'run.log')));print(tests[-1],flush=True)
    assert hashes=={p.relative_to(ROOT).as_posix():sha(p) for p in sources}
    report=dict(schema='palim8087-fpatan-vectoring-precision-switch-v1',passed=True,prior_sha256=sha(a.reduced),source_sha256=hashes,fixtures_sha256={v.name:sha(v) for v in (uf2,vf,vf2)},tests=tests)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='ascii',newline='\n')
if __name__=='__main__':main()
