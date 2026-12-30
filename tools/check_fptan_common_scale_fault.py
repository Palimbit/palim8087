# SPDX-License-Identifier: GPL-3.0-or-later
"""Check that a common factor-two output error is caught despite equal Y/X."""
import argparse,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from load_reference import decode_extended

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--fixtures',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();fixtures=a.fixtures.resolve();out=a.output.resolve()
    if not fixtures.is_relative_to(ROOT/'build') or not out.is_relative_to(ROOT/'build'):p.error('paths must be below build')
    baseline=json.loads((fixtures/'result.json').read_text());assert baseline['passed']
    for s,h in baseline['sources_sha256'].items():assert sha(fixtures/'source'/s)==h,s
    assert sha(fixtures/'finalize.hex')==baseline['vector_sha256']['finalize']
    out.mkdir(parents=True,exist_ok=False)
    source=fixtures/'source/rtl/experimental/palim8087_tangent_finalize.sv';original=source.read_text()
    assert original.count("15'h3fff")==original.count("15'h3ffe")==1 and original.count('y_exponent[14:0],')==2
    mutant=original.replace("15'h3fff","15'h4000").replace("15'h3ffe","15'h3fff").replace('y_exponent[14:0],',"(y_exponent[14:0]+15'd1),")
    target=out/'double_output_scale.sv';target.write_text(mutant,encoding='utf-8',newline='\n')
    step=next(s for s in baseline['steps'] if s['name']=='baseline-finalize');command=step['compile_command'].copy()
    command[command.index('-o')+1]=str(out/'mutant.vvp');command=[str(target) if v==str(source) else v for v in command]
    compiler=Path(command[0]);runtime=Path(step['command'][0])
    for tool in [compiler,runtime]:assert sha(tool)==baseline['tools_sha256'][tool.name]
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    comp=subprocess.run(command,capture_output=True,env=env,timeout=60);(out/'compile.log').write_bytes(comp.stdout+comp.stderr);assert comp.returncode==0
    sim_cmd=step['command'].copy();sim_cmd[1]=str(out/'mutant.vvp')
    sim=subprocess.run(sim_cmd,capture_output=True,env=env,timeout=60);log=out/'simulate.log';log.write_bytes(sim.stdout+sim.stderr)
    match=re.search(rb'fractional value and scale contract vector (\d+)',sim.stdout);assert sim.returncode!=0 and match,'fault not detected as an absolute-coordinate mismatch'
    index=int(match[1]);row=int((fixtures/'finalize.hex').read_text().splitlines()[index],16);mask=(1<<80)-1
    x=(row>>81)&mask;y=(row>>1)&mask;assert not row&1 and x and y
    assert decode_extended(y)/decode_extended(x)==decode_extended(y+(1<<64))/decode_extended(x+(1<<64))
    result=dict(schema='palim8087-common-scale-fault-v1',passed=True,mutants_killed=1,failed_vector=index,
        quotient_preserved=True,absolute_pair_mismatch_detected=True,hardware_observation=False,
        baseline_sha256=sha(fixtures/'result.json'),vector_sha256=sha(fixtures/'finalize.hex'),mutant_sha256=sha(target),
        tool_sha256={t.name:sha(t) for t in [compiler,runtime]},log_sha256=sha(log),compile_command=command,simulate_command=sim_cmd,
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in [
            'tools/check_fptan_common_scale_fault.py','verification/load_reference.py']})
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,failed_vector=index,quotient_preserved=True)))
if __name__=='__main__':main()
