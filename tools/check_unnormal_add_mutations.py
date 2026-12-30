# SPDX-License-Identifier: GPL-3.0-or-later
"""Sensitivity checks for S-70 add/sub and retained masked memory-source D."""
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
    ('reject-supported-unnormal','unit','palim8087_arithmetic.sv',
     '&& !normal_dominant_add)', "&& 1'b1)"),
    ('omit-working-normalization','unit','palim8087_arithmetic.sv',
     '$signed({12\'d0,a_leading})', "18'sd0"),
    ('compare-raw-exponents','unit','palim8087_arithmetic.sv',
     'wire a_larger=a_strictly_larger || (!b_strictly_larger && !a_zero);',
     'wire a_larger=request_a[78:0]>=request_b[78:0];'),
    ('unsigned-working-exponent','unit','palim8087_arithmetic.sv',
     'a_exponent>b_exponent', '$unsigned(a_exponent)>$unsigned(b_exponent)'),
    ('admit-undefined-tie','unit','palim8087_arithmetic.sv',
     '(a_normal && b_unnormal && a_strictly_larger)', '(a_normal && b_unnormal && a_larger)'),
    ('leak-into-multiply-divide','unit','palim8087_arithmetic.sv',
     'normal_dominant_add=request_operation<2', "normal_dominant_add=1'b1"),
    ('range-exception-before-write','slice','palim8087_numeric_slice.sv',
     'if(arithmetic_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end\n                            else begin',
     'if(arithmetic_unsupported)begin completion_code<=1;commit_payload<=0;state<=METADATA;end\n                            else if(|(arithmetic_exceptions[4:3] & ~saved_masks[4:3]))begin completion_code<=2;commit_payload<=0;state<=METADATA;end\n                            else begin'),
    ('drop-masked-memory-D','memory','palim8087_numeric_slice.sv',
     '((memory_kind && operand_denormal && !arithmetic_unsupported) ? 6\'d2 : 6\'d0)',
     "((memory_kind && operand_denormal && !arithmetic_unsupported) ? 6'd0 : 6'd0)"),
]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures',type=Path,required=True)
    parser.add_argument('--memory-fixtures',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    args=parser.parse_args();fixtures=args.fixtures.resolve();memory=args.memory_fixtures.resolve();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be a new directory below build')
    receipts={}
    for folder in (fixtures,memory):
        receipt=json.loads((folder/'result.json').read_text());assert receipt['passed'],folder
        for source,h in receipt['sources_sha256'].items():
            assert sha(folder/'source'/source)==h and sha(ROOT/source)==h,source
        receipts[str(folder)]=receipt
    output.mkdir(parents=True,exist_ok=False);suffix='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')

    def run(mutation):
        name,kind,file,old,new=mutation;source=memory if kind=='memory' else fixtures
        folder=output/name;rtl=folder/'rtl';shutil.copytree(source/'source/rtl',rtl)
        target=rtl/file;text=target.read_text();assert text.count(old)==1,(name,text.count(old))
        target.write_text(text.replace(old,new),encoding='utf-8',newline='\n')
        top={'unit':'arithmetic_tb','slice':'unnormal_add_slice_tb','memory':'memory_slice_tb'}[kind]
        bench=folder/(top+'.sv');shutil.copyfile(source/('source/sim/'+top+'.sv'),bench)
        binary=folder/'test.vvp';commands=[[str(compiler),'-g2012','-s',top,'-o',str(binary),*map(str,sorted(rtl.glob('*.sv'))),str(bench)]]
        compiled=subprocess.run(commands[0],env=env,capture_output=True,timeout=60)
        (folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,(name,compiled.stderr)
        data=source/({'unit':'unnormal-add.hex','slice':'unnormal-add-slice.hex','memory':'memory.hex'}[kind])
        count=receipts[str(source)]['vectors' if kind=='unit' else 'sequences']
        commands.append([str(runtime),str(binary),'+vectors='+str(data),'+count='+str(count)])
        if kind=='memory':commands[-1].append('+decode='+str(source/'memory-decode.hex'))
        result=subprocess.run(commands[-1],env=env,capture_output=True,timeout=300)
        log=folder/'simulate.log';log.write_bytes(result.stdout+result.stderr);failure=log.read_text()
        return dict(name=name,source='rtl/'+file,replace=old,with_text=new,killed=result.returncode!=0 and 'FATAL:' in failure and 'timeout' not in failure,
                    exit_code=result.returncode,mutated_source_sha256=sha(target),fixture_sha256=sha(data),log_sha256=sha(log),
                    failure=failure.splitlines()[0] if failure else '',commands=commands)

    with ThreadPoolExecutor(max_workers=3) as pool:results=list(pool.map(run,MUTATIONS))
    report=dict(schema='palim8087-unnormal-add-mutations-v1',original_hardware=False,passed=all(r['killed'] for r in results),mutations=results,
                baseline_receipts_sha256={str(p):sha(p/'result.json') for p in (fixtures,memory)},
                sources_sha256=receipts[str(fixtures)]['sources_sha256'],runner_sha256=sha(Path(__file__)),
                tools_sha256={p.name:sha(p) for p in (compiler,runtime)})
    (output/'result.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=report['passed'],mutations=len(results))))
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
