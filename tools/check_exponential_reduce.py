# SPDX-License-Identifier: GPL-3.0-or-later
"""Check a pure experimental reduction contract, never chip F2XM1 outputs."""
import argparse,hashlib,json,os,re,shutil,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
import exponential_reduce_reference as model
from build_storage import is_build_output


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','verilator-bin','runtime-bin','output']:p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--observations',type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    sources=['rtl/experimental/palim8087_exponential_reduce.sv','sim/exponential_reduce_tb.sv',
        'verification/exponential_reduce_reference.py','verification/f2xm1_reconstruction_reference.py',
        'verification/f2xm1_tiny_interval_reference.py','verification/f2xm1_reference.py',
        'verification/tangent_seed_reference.py','verification/rounding_reference.py','verification/load_reference.py',
        'tools/check_exponential_reduce.py','tools/build_storage.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    core=out/'source'/sources[0];text=core.read_text();assert model.table() in text
    rows=list(model.cases());coupled=0
    if a.observations:
        capture=json.loads(a.observations.read_text());assert capture['capture_checks_passed']
        for row in {r['angle']:r for r in capture['results'] if r['pc']==3}.values():
            raw=int(row['angle'],16);biased=raw>>64
            if not 16367<=biased<=16382:continue
            first=16382-biased;value=(raw&((1<<64)-1))<<3
            residual,q,cycles,bad=model.evaluate(value,first)
            from fractions import Fraction
            assert Fraction(residual,1<<82)==Fraction(row['prediction']['residual'])
            assert q==sum(1<<(16-index) for index in row['prediction']['decisions'])
            rows.append((value<<94)|(first<<90)|(residual<<22)|(q<<6)|(cycles<<1)|bad);coupled+=1
    assert 0<len(rows)<=10000
    fixture=out/'vectors.hex';fixture.write_text(''.join(f'{v:041x}\n' for v in rows),encoding='ascii',newline='\n')
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe');lint=(a.verilator_bin/'verilator_bin.exe').resolve()
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator');bench=out/'source'/sources[1];steps={}
    def run(name,command):
        r=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in command],exit_code=r.returncode,log_sha256=sha(log))
    r,steps['lint']=run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_exponential_reduce',core]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['compile']=run('compile',[compiler,'-g2012','-Wall','-s','exponential_reduce_tb','-o',out/'test.vvp',core,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
    r,steps['simulate']=run('simulate',[runtime,out/'test.vvp','+vectors='+str(fixture),'+count='+str(len(rows))]);match=re.search(rb'PASS exponential reduce: (\d+) checks',r.stdout)
    assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    word=model.constants()[1]['word']+1
    faults={
        'inclusive-equality':('residual>threshold','residual>=threshold'),
        'lost-scale-step':('residual<=remaining<<1','residual<=remaining'),
        'wrong-decision-index':("decisions[4'(4'd15-index)]",'decisions[index]'),
        'floor-instead-of-ceil':(f"67'h{word:017x}",f"67'h{word-1:017x}"),
        'paused-progress':('else if(active && step_enable)','else if(active)'),
        'uncanceled-active':('if(initialize)begin active<=0;pending<=0;end','if(initialize)begin if(active)active<=1;else active<=0;pending<=0;end'),
        'ignore-first-index':('index<=request_first_index;','index<=0;'),
    };killed={}
    for name,(old,new) in faults.items():
        assert text.count(old)==1,(name,text.count(old));path=out/(name+'.sv');path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        r,_=run(name+'-compile',[compiler,'-g2012','-s','exponential_reduce_tb','-o',out/(name+'.vvp'),path,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,meta=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        assert r.returncode!=0 and b'FATAL' in r.stdout,name;killed[name]=meta
    receipt=dict(schema='palim8087-exponential-reduction-laboratory-v1',passed=True,vectors=len(rows),observed_input_coupling_vectors=coupled,observations_sha256=sha(a.observations) if a.observations else None,RTL_checks=int(match[1]),
        maximum_enabled_service_edges=16,INIT_points=17,detected_faults=killed,steps=steps,
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tools_sha256={v.name:sha(v) for v in [compiler,runtime,lint]},fixture_sha256=sha(fixture),
        native_capture=False,instruction_F2XM1_enabled=False,original_constants_or_controls_qualified=False,
        original_instruction_timing=False,qualification='Exact own normalized-word reducer with rational oracle and mathematically generated ceil67 log factors. It does not qualify a numerical F2XM1 seed, reconstruction, native comparison policy or physical ROM.')
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,vectors=len(rows),checks=int(match[1]),faults=len(killed))))


if __name__=='__main__':main()
