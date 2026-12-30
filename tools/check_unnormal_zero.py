# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the original unnormal/zero fixture inventory with the current exact-PC guard."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='7c767856d998e52197689aab4fc24770ac2460bb'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():p.error('new output under build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/arithmetic_tb.sv','sim/unnormal_add_slice_tb.sv','verification/unnormal_zero_reference.py','verification/arithmetic_reference.py',
              'verification/unnormal_add_reference.py','verification/load_reference.py','verification/arithmetic-encodings.json','tools/check_unnormal_zero.py']
    sources += ['tools/build_storage.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path.insert(0,str(out/'source/verification'));from unnormal_zero_reference import primitive_vectors,slice_vectors
    rows={'unit':list(primitive_vectors()),'slice':list(slice_vectors())}
    assert len(rows['unit'])==130064 and len(rows['slice'])==9504
    for kind,values in rows.items():(out/(kind+'.hex')).write_text(''.join(f'{v:072x}\n' if kind=='unit' else f'{v:080x}\n' for v in values),encoding='ascii',newline='\n')
    mutations={
        'lose-PC64-guard':("operation_mode<2 && (precision_mode==2'd3 || reduced_exact_zero_precision) &&",'operation_mode<2 &&'),
        'admit-tiny-unnormal':('a_unnormal && a_exponent>=1 && b_zero','a_unnormal && b_zero'),
        'lose-reverse-zero-case':('|| (b_unnormal && b_exponent>=1 && a_zero)',"|| (1'b0 && b_unnormal && b_exponent>=1 && a_zero)"),
        'normalize-copy':('response_data<=a_unnormal ? operand_a_raw : {b_sign,operand_b_raw[78:0]};',
            'response_data<=a_unnormal ? {operand_a_raw[79],a_exponent[14:0],a_significand} : {b_sign,b_exponent[14:0],b_significand};'),
        'lose-subtract-sign':('response_data<=a_unnormal ? operand_a_raw : {b_sign,operand_b_raw[78:0]};','response_data<=a_unnormal ? operand_a_raw : operand_b_raw;'),
        'leak-into-multiply-divide':("unnormal_zero_add=operation_mode<2 &&", "unnormal_zero_add=1'b1 &&"),
        'invent-precision-flag':('pending<=1;response_tag<=0;','pending<=1;response_tag<=0;response_exceptions<=32;'),
    }
    jobs=[('unit','unit',None),('slice','slice',None),('prior-unit','unit','baseline')]+[(name,'unit',pair) for name,pair in mutations.items()]
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');steps=[];old_hash=None
    for name,kind,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            path='rtl/palim8087_arithmetic.sv'
            if change=='baseline':blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+path],cwd=ROOT);old_hash=sha(blob)
            else:
                old,new=change;text=(out/'source'/path).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            replacement=folder/Path(path).name;replacement.write_bytes(blob);rtl=[replacement if f==out/'source'/path else f for f in rtl]
        top='arithmetic_tb' if kind=='unit' else 'unnormal_add_slice_tb';binary=folder/'sim.vvp'
        cmd=[str(compiler),'-g2012','-s',top]
        if kind=='slice':cmd+=['-Punnormal_add_slice_tb.UNNORMAL_ZERO=1']
        cmd+=['-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        run=subprocess.run([str(runtime),str(binary),'+vectors='+str(out/(kind+'.hex')),'+count='+str(len(rows[kind]))],env=env,capture_output=True,timeout=600)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log);row=dict(name=name,kind=kind,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[0]
        else:
            match=re.search(rb'PASS [a-z ]+: (\d+) checks',log);assert run.returncode==0 and match,log.decode(errors='replace');row['checks']=int(match[1]);row['vectors']=len(rows[kind])
        steps.append(row)
    result=dict(schema='palim8087-unnormal-zero-v1',passed=True,base_commit=BASE,prior_unit_git_sha256=old_hash,steps=steps,
        primitive_vectors=len(rows['unit']),slice_vectors=len(rows['slice']),mutants_rejected=len(mutations),
        supported_primitive_vectors=sum(not(v&2) for v in rows['unit']),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Intel S-70/S-71 selected exact PC64 nonzero finite unnormal +/- true zero whose mathematical magnitude is at least minimum normal. Rational value reconstructed on original exponent grid; no normalization or flags invented; exact smaller-PC copies selected by current oracle, inexact/tiny rules excluded, no native timing inferred. Own numeric sequencer checks pop/destinations/pointers, paused reads/held reply, captured controls and INIT on the new path. Memory/bus acknowledgement policy unchanged.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,positives=steps[:2],mutants_rejected=len(mutations),prior_unit_failed=True)))


if __name__=='__main__':main()
