# SPDX-License-Identifier: GPL-3.0-or-later
"""Bound special-policy changes against the exact prior own reference."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

ROOT=Path(__file__).resolve().parents[1]
BASE='4dfdac5551c5b7cc0aae95f51d2407a2211b4a2d'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    git=['git','-c','safe.directory='+ROOT.as_posix()]
    def prior(path):return subprocess.check_output(git+['show',BASE+':'+path],cwd=ROOT)
    for path in ['verification/load_reference.py','verification/compare_reference.py']:
        assert (ROOT/path).read_bytes().replace(b'\r\n',b'\n')==prior(path),path
    sys.path.insert(0,str(ROOT/'verification'))
    import special_reference as current
    import memory_reference as memory
    from unnormal_special_reference import unit_vectors
    old=types.ModuleType('prior_special');blob=prior('verification/special_reference.py');exec(compile(blob,BASE+':special_reference.py','exec'),old.__dict__)
    old_memory=types.ModuleType('prior_memory');memory_blob=prior('verification/memory_reference.py');exec(compile(memory_blob,BASE+':memory_reference.py','exec'),old_memory.__dict__)
    frozen_arithmetic_blob=prior('verification/arithmetic_reference.py')
    frozen_arithmetic=types.ModuleType('special_stage_arithmetic');exec(compile(frozen_arithmetic_blob,BASE+':arithmetic_reference.py','exec'),frozen_arithmetic.__dict__)
    memory.arithmetic=frozen_arithmetic.evaluate;old_memory.arithmetic=frozen_arithmetic.evaluate
    old_memory.special_result=old.special_result
    assert list(memory.cases())==list(old_memory.cases())
    def allowed(op,a,b):
        magnitude=lambda v:v&((1<<79)-1)
        un=lambda v:0<(v>>64&32767)<32767 and 0<(v&((1<<64)-1))<1<<63
        inf=lambda v:magnitude(v)==current.INFINITY
        zero=lambda v:magnitude(v)==0
        return ((un(a) and inf(b)) or (un(b) and inf(a) and op!=3) or
                (un(a) and zero(b) and op in [2,3]) or (un(b) and zero(a) and op==2))
    changed=0;total=0
    for packed in unit_vectors():
        # Packed fields: op2/a80/b80/IC1/DM1/handled1/data80/tag2/flags6.
        v=packed>>89;dm=v&1;v>>=1;ic=v&1;v>>=1;b=v&((1<<80)-1);v>>=80;a=v&((1<<80)-1);op=v>>80
        before=old.special_result(op,a,b,ic,dm);after=current.special_result(op,a,b,ic,dm);total+=1
        if before!=after:
            assert before is None and after is not None and allowed(op,a,b),(op,a,b,before,after)
            changed+=1
    differences=[]
    for opcode,group,a,source,empty,cw,index in memory.cases():
        instruction=opcode<<8|(index%3)<<6|group<<3|index%8
        before=old_memory.evaluate(instruction,a,source,cw,empty);after=memory.evaluate(instruction,a,source,cw,empty)
        if before!=after:
            b,_,load_flags,_,_=memory.convert(memory.FORMATS[opcode][0],source)
            x,y=(b,a) if group in [5,7] else (a,b)
            assert group in memory.OPERATIONS and not empty and allowed(memory.OPERATIONS[group],x,y)
            assert before[2]==1 and after[2] in [0,2]
            if load_flags&2:
                assert cw&2
                # Existing I/Z before-exception policy remains selected;
                # successful special rows must retain masked source D.
                assert after[3]&2 if not after[3]&5 else after[3] in [1,4]
            differences.append(dict(index=index,instruction=f'{instruction:04X}',CW=f'{cw:04X}',new_code=after[2],new_flags=after[3]))
    assert changed>0 and differences
    sources=['tools/audit_unnormal_special_delta.py','verification/unnormal_special_reference.py','verification/special_reference.py',
             'verification/memory_reference.py','verification/arithmetic_reference.py','verification/load_reference.py','verification/compare_reference.py','verification/unnormal_add_reference.py','verification/arithmetic-encodings.json']
    result=dict(schema='palim8087-unnormal-special-reference-delta-v2',passed=True,base_commit=BASE,frozen_arithmetic_git_sha256=sha(frozen_arithmetic_blob),both_sides_use_identical_frozen_arithmetic=True,prior_special_git_sha256=sha(blob),prior_memory_git_sha256=sha(memory_blob),
        primitive_inputs=total,newly_handled_primitive_inputs=changed,only_new_domain_changed=True,memory_inputs=12480,changed_memory_cases=differences,
        existing_memory_input_inventory_unchanged=True,source_D_before_policy_unchanged=True,hardware_oracle=False,
        source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        qualification='Exact prior/current own special-policy comparison with identical frozen finite arithmetic on both sides, isolated from later reduced-PC extensions; never a chip oracle. Existing masked I/Z and raw-denormal/pseudo-zero boundaries unchanged; newly successful memory special rows retain source D.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,primitive_inputs=total,newly_handled=changed,memory_changes=len(differences))))


if __name__=='__main__':main()
