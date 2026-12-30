# SPDX-License-Identifier: GPL-3.0-or-later
"""Check that interval/handshake fixtures detect deliberate packing defects."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SOURCE='rtl/palim8087_transcendental_pack.sv'
MUTATIONS=[
    ('promote-ambiguous-sticky',"7'd1 : 7'd2","7'd2 : 7'd2"),
    ('overreject-directed-tail',"7'd1 : 7'd2","7'd1 : 7'd1"),
    ('lose-shifted-round-bit','(|magnitude[1:0])','magnitude[0]'),
    ('treat-OR-tail-as-exact','saved_sticky<=request_magnitude[0]','saved_sticky<=0'),
    ('use-live-rounding','rounding_control(saved_rounding)','rounding_control(request_rounding)'),
    ('ignore-PC',"precision_control(saved_precision)","precision_control(2'b11)"),
    ('wrong-signed-scale',"{request_exponent[17],request_exponent}","{1'b0,request_exponent}"),
    ('wrap-rounded-exponent',' || final_exponent>32766',''),
    ('ignore-work-pause','else if(step_enable && working)','else if(working)'),
    ('accept-held-reply-replay','(!pending || response_ready)',"1'b1"),
]


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures',type=Path,required=True)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();fixtures=args.fixtures.resolve();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be a new directory below build')
    baseline=json.loads((fixtures/'result.json').read_text());assert baseline['passed']
    for s,h in baseline['sources_sha256'].items():assert sha(ROOT/s)==h and sha(fixtures/'source'/s)==h,s
    assert sha(fixtures/'packing.hex')==baseline['vector_sha256']
    output.mkdir(parents=True,exist_ok=False);suffix='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    def check(m):
        name,old,new=m;folder=output/name;folder.mkdir();text=(fixtures/'source'/SOURCE).read_text()
        assert text.count(old)==1,(name,text.count(old))
        rtl=folder/'palim8087_transcendental_pack.sv';rtl.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        command=[str(compiler),'-g2012','-s','transcendental_pack_tb','-o',str(folder/'test.vvp'),str(rtl),
                 str(fixtures/'source/rtl/palim8087_round.sv'),str(fixtures/'source/rtl/palim8087_round_port.sv'),str(fixtures/'source/sim/transcendental_pack_tb.sv')]
        run=subprocess.run(command,env=env,capture_output=True,timeout=60)
        (folder/'compile.log').write_bytes(run.stdout+run.stderr);assert not run.returncode,(name,run.stderr)
        simulate=[str(runtime),str(folder/'test.vvp'),'+vectors='+str(fixtures/'packing.hex'),'+count='+str(baseline['vectors'])]
        run=subprocess.run(simulate,env=env,capture_output=True,timeout=300);log=folder/'simulate.log';log.write_bytes(run.stdout+run.stderr)
        failure=log.read_text()
        return dict(name=name,replaced=old,with_text=new,killed=run.returncode!=0 and 'FATAL:' in failure and 'timeout' not in failure,
                    exit_code=run.returncode,mutated_source_sha256=sha(rtl),log_sha256=sha(log),
                    failure=failure.splitlines()[0] if failure else '',commands=[command,simulate])
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(check,MUTATIONS))
    report=dict(schema='palim8087-transcendental-pack-mutations-v1',passed=all(r['killed'] for r in results),
                runner_sha256=sha(Path(__file__)),baseline_sha256=sha(fixtures/'result.json'),
                sources_sha256=baseline['sources_sha256'],vector_sha256=sha(fixtures/'packing.hex'),
                tools_sha256={p.name:sha(p) for p in (compiler,runtime)},mutations=results)
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=report['passed'],mutations=len(results))))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
