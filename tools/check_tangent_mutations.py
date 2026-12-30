# SPDX-License-Identifier: GPL-3.0-or-later
"""Deliberate faults for the experimental tangent profile; no chip oracle."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
MUTATIONS=[
    ('reverse-reduction-test','if(residual>angle_constant)begin','if(residual<angle_constant)begin'),
    ('reverse-quotient-bits',"response_pseudoquotient[4'(5'd16-index)]<=1", "response_pseudoquotient[4'(index-5'd1)]<=1"),
    ('square-stale-final-residue','multiplier<=residual>angle_constant ? residual-angle_constant : residual;', 'multiplier<=residual;'),
    ('divide-one-bit-short','if(iteration==127)begin\n                            coordinate_x', 'if(iteration==126)begin\n                            coordinate_x'),
    ('rotation-uses-new-X',"{1'b0,(coordinate_x>>index)}", "{1'b0,((coordinate_x-subtract_y)>>index)}"),
    ('omit-rational-correction',"{2'd3,128'd0}-{2'd0,product_next[255:128]}", "{2'd3,128'd0}"),
    ('extend-tiny-copy',"request_angle[78:64]<15'd16351", "request_angle[78:64]<15'd16352"),
    ('force-unit-X','response_x<=encode_nearest(coordinate_x)', "response_x<=80'h3fff8000000000000000"),
    ('round-tie-up','low>half || (low==half && retained[0])','low>=half'),
    ('ignore-work-pause','else if(step_enable && working)begin','else if(working)begin'),
    ('accept-replay-while-held','(!pending || response_ready)', "1'b1"),
]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    args=parser.parse_args();fixtures=args.fixtures.resolve();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be a new directory below build')
    baseline=json.loads((fixtures/'result.json').read_text());assert baseline['passed']
    for source,h in baseline['sources_sha256'].items():assert sha(ROOT/source)==h and sha(fixtures/'source'/source)==h,source
    output.mkdir(parents=True,exist_ok=False);suffix='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    def run(m):
        name,old,new=m;folder=output/name;folder.mkdir();rtl=folder/'palim8087_tangent_kernel.sv'
        text=(fixtures/'source/rtl/experimental/palim8087_tangent_kernel.sv').read_text();assert text.count(old)==1,(name,text.count(old))
        rtl.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        bench=folder/'tangent_kernel_tb.sv';shutil.copyfile(fixtures/'source/sim/tangent_kernel_tb.sv',bench)
        binary=folder/'test.vvp';commands=[[str(compiler),'-g2012','-s','tangent_kernel_tb','-o',str(binary),str(rtl),str(bench)]]
        result=subprocess.run(commands[0],env=env,capture_output=True,timeout=60)
        (folder/'compile.log').write_bytes(result.stdout+result.stderr);assert result.returncode==0,(name,result.stderr)
        commands.append([str(runtime),str(binary),'+vectors='+str(fixtures/'tangent.hex'),'+count='+str(baseline['vectors']),
                         '+packing='+str(fixtures/'packing.hex'),'+packing_count='+str(baseline['packing_vectors'])])
        result=subprocess.run(commands[-1],env=env,capture_output=True,timeout=300);log=folder/'simulate.log';log.write_bytes(result.stdout+result.stderr)
        failure=log.read_text();return dict(name=name,replace=old,with_text=new,killed=result.returncode!=0 and 'FATAL:' in failure and 'timeout' not in failure,
                                           exit_code=result.returncode,mutated_source_sha256=sha(rtl),log_sha256=sha(log),
                                           failure=failure.splitlines()[0] if failure else '',commands=commands)
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,MUTATIONS))
    report=dict(schema='palim8087-tangent-mutations-v1',passed=all(r['killed'] for r in results),original_hardware=False,
                original_67_bit_profile=False,architectural_FPTAN=False,mutations=results,
                sources_sha256=baseline['sources_sha256'],baseline_sha256=sha(fixtures/'result.json'),runner_sha256=sha(Path(__file__)),
                vector_sha256=sha(fixtures/'tangent.hex'),packing_sha256=sha(fixtures/'packing.hex'),
                tools_sha256={p.name:sha(p) for p in (compiler,runtime)})
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=report['passed'],mutations=len(results))))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
