# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify experimental tangent arithmetic and analytic bounds, not chip bits."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from tangent_reference import angle_constants,certify,evaluate,global_certificate,inputs,packing_inputs,encode_nearest,Q
from fractions import Fraction


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'build/tangent-kernel')
    args=parser.parse_args();suffix='.exe' if os.name=='nt' else ''
    def executable(name):
        p=args.iverilog_bin/(name+suffix) if args.iverilog_bin else shutil.which(name)
        if not p or not Path(p).is_file():parser.error(f'{name} missing; use --iverilog-bin')
        return str(Path(p).resolve())
    compiler,runtime=executable('iverilog'),executable('vvp');output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be a new directory below build')
    output.mkdir(parents=True,exist_ok=False)
    sources=['rtl/experimental/palim8087_tangent_kernel.sv','sim/tangent_kernel_tb.sv',
             'verification/tangent_reference.py','verification/constant_reference.py','verification/load_reference.py',
             'tools/check_tangent_kernel.py','tools/check_tangent_mutations.py','docs/tangent-kernel.md','docs/sources.json']
    for source in sources:
        p=output/'source'/source;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,p)
    constants=angle_constants();text=(output/'source'/sources[0]).read_text()
    block=text.split('// BEGIN MATHEMATICALLY GENERATED ATAN TABLE')[1].split('// END MATHEMATICALLY GENERATED ATAN TABLE')[0]
    actual={int(i):int(v,16) for i,v in re.findall(r"5'd(\d+): atan_constant=128'h([0-9a-f]{32});",block)}
    assert actual=={r['index']:r['value'] for r in constants}
    proof=global_certificate();worst=Fraction();patterns=set();vectors=[];certified=0
    for raw in inputs():
        x,y,q,unsupported=evaluate(raw)
        if not unsupported:
            worst=max(worst,certify(raw,x,y));patterns.add(q);certified+=1
        vectors.append((raw<<177)|(x<<97)|(y<<17)|(q<<1)|unsupported)
    assert all(any(q&(1<<i) for q in patterns) and any(not q&(1<<i) for q in patterns) for i in range(16))
    fixture=output/'tangent.hex';fixture.write_bytes(''.join(f'{v:072x}\n' for v in vectors).encode('ascii'))
    pack=[]
    for value in packing_inputs():
        expected=encode_nearest(Fraction(value,Q)) if value else 0
        pack.append((value<<80)|expected)
    pack_file=output/'packing.hex';pack_file.write_bytes(''.join(f'{v:056x}\n' for v in pack).encode('ascii'))
    proof.update(angle_cases_certified=certified,quotient_patterns=len(patterns),all_16_decisions_taken_and_skipped=True,
                 worst_sample_error_numerator_hex=f'{worst.numerator:x}',worst_sample_error_denominator_hex=f'{worst.denominator:x}',
                 constants=constants)
    proof_file=output/'mathematical-certificate.json';proof_file.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8',newline='\n')
    result=dict(sources_sha256={s:sha(output/'source'/s) for s in sources},
                tools_sha256={Path(p).name:sha(Path(p)) for p in (compiler,runtime)},
                vectors=len(vectors),packing_vectors=len(pack),vector_sha256=sha(fixture),packing_sha256=sha(pack_file),
                mathematical_certificate_sha256=sha(proof_file),passed=False,steps=[],original_hardware=False,
                original_67_bit_profile=False,architectural_FPTAN=False,board_tested=False,original_instruction_timing=False)
    env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    commands=[('compile',[compiler,'-g2012','-Wall','-s','tangent_kernel_tb','-o',str(output/'tangent.vvp'),
                         str(output/'source'/sources[0]),str(output/'source'/sources[1])]),
              ('simulate',[runtime,str(output/'tangent.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors)),
                           '+packing='+str(pack_file),'+packing_count='+str(len(pack))])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step=dict(name=name,command=command,exit_code=run.returncode,log_sha256=sha(log))
        if name=='simulate':
            match=re.search(rb'PASS tangent kernel: (\d+) checks',run.stdout);step['checks']=int(match[1]) if match else 0;passed &=bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=result['passed'],checks=result['checks'],vectors=len(vectors),output=str(output))))
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
