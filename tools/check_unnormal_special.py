# SPDX-License-Identifier: GPL-3.0-or-later
"""Check original unnormal infinity/zero specials and before-exception integration."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
BASE='4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--iverilog-bin',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    out.mkdir(parents=True);suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix);runtime=compiler.with_name('vvp'+suffix)
    sources=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').glob('*.sv'))
    sources+=['sim/arithmetic_special_tb.sv','sim/unnormal_add_slice_tb.sv','sim/memory_slice_tb.sv',
              'verification/unnormal_special_reference.py','verification/special_reference.py','verification/arithmetic_reference.py',
              'verification/memory_reference.py','verification/compare_reference.py','verification/unnormal_add_reference.py',
              'verification/load_reference.py','verification/arithmetic-encodings.json','tools/check_unnormal_special.py']
    for s in sources:
        dest=out/'source'/s;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes((ROOT/s).read_bytes().replace(b'\r\n',b'\n'))
    sys.path.insert(0,str(out/'source/verification'))
    from unnormal_special_reference import unit_vectors,slice_vectors,memory_vectors,memory_decoder
    rows={'unit':list(unit_vectors()),'slice':list(slice_vectors()),'memory':list(memory_vectors())}
    for kind,values in rows.items():
        (out/(kind+'.hex')).write_text(''.join(f'{v:064x}\n' if kind=='unit' else f'{v:080x}\n' for v in values),encoding='ascii',newline='\n')
    (out/'decode.hex').write_text(''.join(f'{v:04x}\n' for v in memory_decoder()),encoding='ascii',newline='\n')
    policy='rtl/palim8087_arithmetic_special.sv';numeric='rtl/palim8087_numeric_slice.sv'
    mutations={
        'lose-unnormal-infinity-admission':(policy,'&& !unnormal_special)',')','unit'),
        'admit-pseudo-zero':(policy,'a_nonzero_unnormal=a_unnormal && !a_denormal && operand_a[63:0]!=0','a_nonzero_unnormal=a_unnormal && !a_denormal', 'unit'),
        'admit-raw-denormal':(policy,'&& !a_denormal','', 'unit'),
        'lose-invalid-divisor':(policy,'operation==3 && b_unnormal',"1'b0 && operation==3 && b_unnormal",'unit'),
        'lose-zero-sign':(policy,"end else if(operation==2 && ((a_nonzero_unnormal && b_zero) || (b_nonzero_unnormal && a_zero)))begin\n            result_data={exclusive_sign,79'd0};result_tag=1;",
            "end else if(operation==2 && ((a_nonzero_unnormal && b_zero) || (b_nonzero_unnormal && a_zero)))begin\n            result_data=0;result_tag=1;",'unit'),
        'lose-zerodivide-flag':(policy,'exceptions=4;','exceptions=0;','unit'),
        'lose-infinity-subtract-sign':(policy,'a_infinity ? operand_a[79] : effective_b_sign','a_infinity ? operand_a[79] : operand_b[79]','unit'),
        'drop-masked-source-D':(numeric,'completion_exceptions<=special_completed_exceptions;','completion_exceptions<=special_exceptions;','memory'),
        'admit-unqualified-D-Z':(numeric,"memory_kind && operand_denormal && special_handled && special_exceptions==6'd4","1'b0 && memory_kind && operand_denormal && special_handled && special_exceptions==6'd4",'memory'),
        'publish-before-exception':(numeric,'if(|(special_completed_exceptions & ~saved_masks))','if(1\'b0 && |(special_completed_exceptions & ~saved_masks))','slice'),
    }
    jobs=[('unit','unit',None),('slice','slice',None),('memory','memory',None),('prior-unit','unit','baseline')]
    jobs += [(name,entry[3],entry[:3]) for name,entry in mutations.items()]
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','');steps=[];old_hash=None
    for name,kind,change in jobs:
        folder=out/name;folder.mkdir();rtl=[out/'source'/s for s in sources if s.startswith('rtl/')]
        if change:
            if change=='baseline':
                target=policy;blob=subprocess.check_output(['git','-c','safe.directory='+ROOT.as_posix(),'show',BASE+':'+policy],cwd=ROOT);old_hash=sha(blob)
            else:
                target,old,new=change;text=(out/'source'/target).read_text();assert text.count(old)==1,(name,text.count(old));blob=text.replace(old,new).encode()
            replacement=folder/Path(target).name;replacement.write_bytes(blob);rtl=[replacement if f==out/'source'/target else f for f in rtl]
        top={'unit':'arithmetic_special_tb','slice':'unnormal_add_slice_tb','memory':'memory_slice_tb'}[kind];binary=folder/'sim.vvp'
        cmd=[str(compiler),'-g2012','-s',top]
        if kind=='unit':cmd+=['-Parithmetic_special_tb.MAX_VECTORS='+str(len(rows[kind]))]
        if kind=='slice':cmd+=['-Punnormal_add_slice_tb.UNNORMAL_SPECIAL=1']
        cmd+=['-o',str(binary),*map(str,rtl),str(out/'source/sim'/(top+'.sv'))]
        compiled=subprocess.run(cmd,env=env,capture_output=True,timeout=120);(folder/'compile.log').write_bytes(compiled.stdout+compiled.stderr);assert compiled.returncode==0,str(folder/'compile.log')
        cmd=[str(runtime),str(binary),'+vectors='+str(out/(kind+'.hex')),'+count='+str(len(rows[kind]))]
        if kind=='memory':cmd+=['+decode='+str(out/'decode.hex')]
        run=subprocess.run(cmd,env=env,capture_output=True,timeout=600)
        log=run.stdout+run.stderr;(folder/'run.log').write_bytes(log);row=dict(name=name,kind=kind,exit_code=run.returncode,expected_rejection=bool(change),log_sha256=sha(log))
        if change:
            assert run.returncode!=0 and b'FATAL' in log and b'timeout' not in log and b'watchdog' not in log,'undetected '+name
            row['failure']=log.decode(errors='replace').splitlines()[0]
        else:
            match=re.search(rb'PASS [a-z ]+: (\d+) checks',log);assert run.returncode==0 and match,log.decode(errors='replace');row['checks']=int(match[1]);row['vectors']=len(rows[kind])
        steps.append(row);print(json.dumps(row),flush=True)
    result=dict(schema='palim8087-unnormal-special-v1',passed=True,base_commit=BASE,prior_unit_git_sha256=old_hash,steps=steps,
        vector_counts={k:len(v) for k,v in rows.items()},mutants_rejected=len(mutations),
        source_git_lf_sha256={s:sha((out/'source'/s).read_bytes()) for s in sources},fixture_sha256={p.name:sha(p.read_bytes()) for p in out.glob('*.hex')},
        tools_sha256={p.name:sha(p.read_bytes()) for p in [compiler,runtime]},
        qualification='Intel S-25/26/27 bounded nonzero finite unnormal with infinity/true zero. Direct operation/sign table independent of policy classification. Masked memory D retained on successful special rows; unmasked D precedes execution; I/Z are before exceptions. Newly reachable masked source-D dividend / zero remains outside coverage, pending original D/Z flags. Pseudo-zero/raw-denormal and general unnormal arithmetic not expanded. Existing bus and acknowledgement policy unchanged; no original-chip timing or board claims.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n');print(json.dumps(dict(passed=True,counts=result['vector_counts'],mutants_rejected=len(mutations),prior_unit_failed=True)))


if __name__=='__main__':main()
