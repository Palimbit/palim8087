# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise opt-in FPTAN recovery and sticky-P sequences, not native timing."""
import argparse,hashlib,json,os,re,shutil,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ['iverilog-bin','runtime-bin','output']:p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new build directory required')
    out.mkdir(parents=True)
    reference=ROOT/'evidence/fptan-precision-observations.json';ref=json.loads(reference.read_text());assert ref['checks_passed']
    rows=[]
    for r in ref['results']:
        if r['angle']!='3FFE8000000000000000':continue
        for top in range(8):rows.append((((int(r['cw'],16)<<80|int(r['x'],16))<<80|int(r['y'],16))<<3)|top)
    assert len(rows)==384
    fixture=out/'frames.hex';fixture.write_text(''.join(f'{v:048x}\n' for v in rows),encoding='ascii',newline='\n')
    sources=[v.relative_to(ROOT).as_posix() for v in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['rtl/experimental/palim8087_fptan_software_profile.sv','sim/fptan_recovery_tb.sv','tools/check_fptan_recovery.py']
    for f in sources:
        dest=out/'source'/f;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/f,dest)
    compiler=(a.iverilog_bin/'iverilog.exe').resolve();runtime=compiler.with_name('vvp.exe')
    env=os.environ.copy();env['PATH']=str(a.runtime_bin.resolve())+os.pathsep+str(compiler.parent)+os.pathsep+env.get('PATH','')
    rtl=[out/'source'/f for f in sources if f.startswith('rtl/')];bench=out/'source/sim/fptan_recovery_tb.sv'
    def run(name,command):
        r=subprocess.run([str(v) for v in command],env=env,capture_output=True,timeout=300)
        log=out/(name+'.log');log.write_bytes(r.stdout+r.stderr)
        return r,dict(command=[str(v) for v in command],exit_code=r.returncode,log_sha256=sha(log))
    def compile_run(name,files):
        r,c=run(name+'-compile',[compiler,'-g2012','-Wall','-s','fptan_recovery_tb','-o',out/(name+'.vvp'),*files,bench]);assert r.returncode==0,r.stderr.decode(errors='replace')
        r,s=run(name,[runtime,out/(name+'.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))])
        return r,dict(compile=c,simulate=s)
    r,steps=compile_run('recovery',rtl);match=re.search(rb'PASS FPTAN recovery: (\d+) checks',r.stdout)
    assert r.returncode==0 and match,r.stdout.decode(errors='replace')
    checks=int(match[1]);print(json.dumps(dict(vectors=len(rows),checks=checks)),flush=True)
    mutations={
        'pending-admits-NEU':('palim8087_numeric_slice.sv','regular_idle=state==IDLE && !interrupt_pending &&','regular_idle=state==IDLE &&'),
        'WAIT-hidden-by-IEM':('palim8087_control_state.sv','(!control_word[7] || cpu_waiting)','(!control_word[7] && cpu_waiting)'),
        'nonsticky-P':('palim8087_control_state.sv','next_exceptions=exceptions | exception_set;','next_exceptions=exception_set;'),
        'CLEX-resets-CW':('palim8087_control_state.sv','if (operation==4\'d2) begin','if (operation==4\'d2) begin\n                control_word<=16\'h03ff;'),
    }
    expected_failures={'pending-admits-NEU':b'pending blocks NEU',
        'WAIT-hidden-by-IEM':b'WAIT overrides IEM','nonsticky-P':b'initial P state',
        'CLEX-resets-CW':b'CLEX preserves CW TOP tags'}
    killed={}
    for name,(filename,old,new) in mutations.items():
        source=out/'source/rtl'/filename;text=source.read_text();assert text.count(old)==1
        mutated=out/(name+'.sv');mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        r,meta=compile_run(name,[mutated if f==source else f for f in rtl])
        assert r.returncode!=0 and b'FATAL' in r.stdout and expected_failures[name] in r.stdout,(name,r.stdout.decode(errors='replace'))
        meta['expected_assertion']=expected_failures[name].decode('ascii')
        killed[name]=meta
    result=dict(schema='palim8087-fptan-recovery-v1',passed=True,vectors=len(rows),checks=checks,steps=steps,detected_faults=killed,
        precision_reference_sha256=sha(reference),fixture_sha256=sha(fixture),
        source_git_lf_sha256={f:hashlib.sha256((out/'source'/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        tool_sha256={v.name:sha(v) for v in [compiler,runtime]},RTL_changes=False,production_FPTAN_enabled=False,native_capture=False,
        qualification='Existing laboratory pending/clear/IEM/WAIT policy exercised through experimental FPTAN; no new native stack, active-mask-change or physical recovery qualification.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,vectors=len(rows),checks=checks,faults=len(killed))))


if __name__=='__main__':main()
