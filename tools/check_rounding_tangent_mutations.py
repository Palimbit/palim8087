# SPDX-License-Identifier: GPL-3.0-or-later
"""Kill rounding and FPTAN stack-policy defects with retained baseline fixtures."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
ROUND='rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'
SLICE='rtl/palim8087_numeric_slice.sv'
MUTATIONS=[
    ('sticky-does-not-break-tie',ROUND,'discarded_mask >> 1',"(discarded_mask >> 1) & ~67'd1"),
    ('ties-always-up',ROUND,'guard_bit && (below_guard || retained[0])','guard_bit'),
    ('ignore-round-bit',ROUND,'below_guard=|(significand_grs & (discarded_mask >> 1));',"below_guard=significand_grs[0];"),
    ('down-ignores-sign',ROUND,'magnitude_increased=sign && inexact','magnitude_increased=!sign && inexact'),
    ('lose-rounding-carry',ROUND,'carry=rounded[64]','carry=0'),
    ('wrong-53-bit-boundary',ROUND,"trailing=6'd11","trailing=6'd10"),
    ('wrong-24-bit-boundary',ROUND,"trailing=6'd40","trailing=6'd39"),
    ('enable-reserved-PC',ROUND,"unsupported=precision_control==2'b01","unsupported=1'b0"),
    ('admit-masked-empty-pair',SLICE,'(!control_word[0] || overflow)',"1'b1"),
    ('overwrite-source-on-overflow',SLICE,'original_top<=stack_top;source_slot<=stack_top;destination<=proposed_top;',
     'original_top<=stack_top;source_slot<=stack_top;destination<=stack_top;'),
    ('lose-stack-I',SLICE,'completion_reported<=0;completion_tag<=2;completion_exceptions<=1;',
     'completion_reported<=0;completion_tag<=2;completion_exceptions<=0;'),
    ('invent-P-before-stack-I',SLICE,'completion_reported<=0;completion_tag<=2;completion_exceptions<=1;',
     'completion_reported<=0;completion_tag<=2;completion_exceptions<=33;'),
    ('publish-unmasked-before-I',SLICE,'commit_payload<=control_word[0];indefinite_result<=1;',
     'commit_payload<=1;indefinite_result<=1;'),
    ('omit-masked-overflow-push',SLICE,'push_after<=1;pop_after<=0;exchange_more<=0;saved_transfer<=0;',
     'push_after<=0;pop_after<=0;exchange_more<=0;saved_transfer<=0;'),
    ('extract-ignore-empty-source-overflow',SLICE,'if(overflow)begin indefinite_result<=1;completion_tag<=2;state<=WRITE_REQUEST;end',
     'if(overflow && top_tag!=3)begin indefinite_result<=1;completion_tag<=2;state<=WRITE_REQUEST;end'),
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
    assert sha(fixtures/'rounding.hex')==baseline['vector_sha256']
    output.mkdir(parents=True,exist_ok=False);suffix='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    def check(mutation):
        name,source,old,new=mutation;folder=output/name;folder.mkdir()
        text=(fixtures/'source'/source).read_text();assert text.count(old)==1,(name,text.count(old))
        mutated=folder/Path(source).name;mutated.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        rounding=source==ROUND;top='rounding_grs_tb' if rounding else 'tangent_stack_tb'
        rtl=[mutated] if rounding else [mutated if s==source else fixtures/'source'/s for s in baseline['sources_sha256'] if s.startswith('rtl/')]
        command=[str(compiler),'-g2012','-s',top,'-o',str(folder/'test.vvp'),*[str(p) for p in rtl],str(fixtures/'source/sim'/(top+'.sv'))]
        run=subprocess.run(command,env=env,capture_output=True,timeout=60)
        (folder/'compile.log').write_bytes(run.stdout+run.stderr);assert not run.returncode,(name,run.stderr)
        simulate=[str(runtime),str(folder/'test.vvp')]
        if rounding:simulate+=['+vectors='+str(fixtures/'rounding.hex'),'+count='+str(baseline['vectors'])]
        run=subprocess.run(simulate,env=env,capture_output=True,timeout=300);log=folder/'simulate.log';log.write_bytes(run.stdout+run.stderr)
        failure=log.read_text()
        return dict(name=name,source=source,replaced=old,with_text=new,killed=run.returncode!=0 and 'FATAL:' in failure and 'timeout' not in failure,
                    exit_code=run.returncode,failure=failure.splitlines()[0] if failure else '',
                    mutated_source_sha256=sha(mutated),log_sha256=sha(log),commands=[command,simulate])
    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(check,MUTATIONS))
    report=dict(schema='palim8087-rounding-tangent-mutations-v1',passed=all(r['killed'] for r in results),
                sources_sha256=baseline['sources_sha256'],baseline_sha256=sha(fixtures/'result.json'),
                runner_sha256=sha(Path(__file__)),vector_sha256=sha(fixtures/'rounding.hex'),
                tools_sha256={p.name:sha(p) for p in (compiler,runtime)},mutations=results)
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=report['passed'],mutations=len(results))))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
