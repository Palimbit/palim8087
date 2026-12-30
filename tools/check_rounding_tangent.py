# SPDX-License-Identifier: GPL-3.0-or-later
"""Qualify 64+GRS rounding and original FPTAN stack responses; no numeric FPTAN."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification'))
from rounding_reference import fixtures,double_rounding_examples


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be a new directory below build')
    output.mkdir(parents=True,exist_ok=False)
    suffix='.exe' if os.name=='nt' else ''
    compiler=(args.iverilog_bin/('iverilog'+suffix)).resolve();runtime=compiler.with_name('vvp'+suffix)
    assert compiler.is_file() and runtime.is_file()
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources += ['sim/rounding_grs_tb.sv','sim/tangent_stack_tb.sv','verification/rounding_reference.py',
                'tools/check_rounding_tangent.py','tools/check_rounding_tangent_mutations.py',
                'docs/rounding-tangent.md','docs/sources.json']
    for source in sources:
        target=output/'source'/source;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,target)
    rows=list(fixtures());fixture=output/'rounding.hex'
    fixture.write_bytes(''.join(f'{value:035x}\n' for value,_ in rows).encode('ascii'))
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    result=dict(schema='palim8087-rounding-tangent-v1',passed=False,original_hardware=False,
                numeric_FPTAN=False,stack_FPTAN=True,original_instruction_timing=False,board_tested=False,
                vectors=len(rows),exact_rational_witnesses=sum(count for _,count in rows),vector_sha256=sha(fixture),
                double_rounding_counterexamples=double_rounding_examples(),
                sources_sha256={s:sha(output/'source'/s) for s in sources},
                tools_sha256={p.name:sha(p) for p in (compiler,runtime)},steps=[])
    commands=[('rounding-compile',[str(compiler),'-g2012','-Wall','-s','rounding_grs_tb','-o',str(output/'rounding.vvp'),
                                  str(output/'source/rtl/palim8087_round.sv'),str(output/'source/rtl/palim8087_round_port.sv'),str(output/'source/sim/rounding_grs_tb.sv')]),
              ('rounding-simulate',[str(runtime),str(output/'rounding.vvp'),'+vectors='+str(fixture),'+count='+str(len(rows))]),
              ('stack-compile',[str(compiler),'-g2012','-Wall','-s','tangent_stack_tb','-o',str(output/'stack.vvp'),
                                *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim/tangent_stack_tb.sv')]),
              ('stack-simulate',[str(runtime),str(output/'stack.vvp')])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step=dict(name=name,command=command,exit_code=run.returncode,log_sha256=sha(log))
        if name.endswith('simulate'):
            match=re.search(rb'PASS (?:rounding GRS|tangent stack): (\d+) checks',run.stdout)
            step['checks']=int(match[1]) if match else 0;passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands)
    result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps({k:result[k] for k in ('passed','checks','vectors','exact_rational_witnesses')}))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
