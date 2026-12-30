# SPDX-License-Identifier: GPL-3.0-or-later
"""Constrain reference changes against the exact prior project oracle, not a chip oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import types

ROOT=Path(__file__).resolve().parents[1]
BASE='7c767856d998e52197689aab4fc24770ac2460bb'
AFTER='b09802dc55104167f78a4028d643493f2a26a825'
sha=lambda b:hashlib.sha256(b).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();out=args.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():p.error('new output under build required')
    git=['git','-c','safe.directory='+ROOT.as_posix()]
    def prior(path):return subprocess.check_output(git+['show',BASE+':'+path],cwd=ROOT)
    for s in ['verification/load_reference.py','verification/compare_reference.py','verification/unnormal_add_reference.py']:
        assert (ROOT/s).read_bytes().replace(b'\r\n',b'\n')==prior(s),s
    sys.path.insert(0,str(ROOT/'verification'))
    after_blob=subprocess.check_output(git+['show',AFTER+':verification/arithmetic_reference.py'],cwd=ROOT)
    current=types.ModuleType('frozen_PC64_arithmetic');exec(compile(after_blob,AFTER+':arithmetic_reference.py','exec'),current.__dict__)
    from load_reference import convert,decode_extended,power_two
    # Isolate this arithmetic delta from later special-policy extensions.
    # Both sides use the exact same original memory/special composition.
    memory_blob=prior('verification/memory_reference.py');special_blob=prior('verification/special_reference.py')
    memory=types.ModuleType('zero_stage_memory');exec(compile(memory_blob,BASE+':memory_reference.py','exec'),memory.__dict__)
    special=types.ModuleType('zero_stage_special');exec(compile(special_blob,BASE+':special_reference.py','exec'),special.__dict__)
    memory.special_result=special.special_result;memory.arithmetic=current.evaluate
    old=types.ModuleType('prior_arithmetic_reference');blob=prior('verification/arithmetic_reference.py');exec(compile(blob,BASE+':arithmetic_reference.py','exec'),old.__dict__)
    before_inputs=list(old.vectors());after_inputs=list(current.vectors());assert before_inputs==after_inputs
    def unnormal(v):return 0<((v>>64)&32767)<32767 and 0<(v&((1<<64)-1))<1<<63
    def allowed(op,a,b,pc):
        zero=lambda v:(v&((1<<79)-1))==0
        return op<2 and pc==3 and ((unnormal(a) and zero(b)) or (unnormal(b) and zero(a))) and max(abs(decode_extended(a)),abs(decode_extended(b)))>=power_two(-16382)
    ordinary=[]
    for index,fields in enumerate(after_inputs):
        a=old.evaluate(*fields);b=current.evaluate(*fields)
        if a!=b:
            op,x,y,pc,*_=fields;assert allowed(op,x,y,pc) and a[3]==1 and b[3]==0
            ordinary.append(index)
    changed=[];total=0
    for opcode,group,a,source,empty,cw,counter in memory.cases():
        instruction=(opcode<<8)|((counter%3)<<6)|(group<<3)|(counter%8)
        after=memory.evaluate(instruction,a,source,cw,empty)
        saved=memory.arithmetic
        try:memory.arithmetic=old.evaluate;before=memory.evaluate(instruction,a,source,cw,empty)
        finally:memory.arithmetic=saved
        total+=1
        if before!=after:
            converted,_,load_flags,unsupported,_=convert(memory.FORMATS[opcode][0],source);assert not unsupported
            x,y=(converted,a) if group==5 else (a,converted)
            assert group in [0,4,5] and not empty and allowed(memory.OPERATIONS[group],x,y,(cw>>8)&3)
            assert before[2]==1 and after[2]==0 and after[3]==(load_flags&2) and not after[4]
            if load_flags&2:assert cw&2
            value=decode_extended(x)+(decode_extended(y) if group==0 else -decode_extended(y));assert decode_extended(after[0])==value
            changed.append(dict(index=counter,instruction=f'{instruction:04X}',CW=f'{cw:04X}',source_D=bool(load_flags&2),prior_code=before[2],new_code=after[2]))
    assert changed
    sources=['tools/audit_unnormal_zero_delta.py','verification/arithmetic_reference.py','verification/load_reference.py','verification/compare_reference.py','verification/unnormal_add_reference.py']
    result=dict(schema='palim8087-unnormal-zero-reference-delta-v3',passed=True,base_commit=BASE,frozen_after_commit=AFTER,frozen_after_arithmetic_git_sha256=sha(after_blob),prior_arithmetic_reference_git_sha256=sha(blob),
        frozen_memory_git_sha256=sha(memory_blob),frozen_special_git_sha256=sha(special_blob),both_sides_use_identical_frozen_composition=True,
        ordinary_inputs_identical=True,ordinary_inputs=len(after_inputs),changed_ordinary_indices=ordinary,
        memory_inputs=total,changed_memory_cases=changed,only_new_domain_changed=True,source_D_before_policy_unchanged=True,
        source_git_lf_sha256={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in sources},
        hardware_oracle=False,qualification='Own prior/frozen-PC64 mathematical arithmetic comparison using exact base memory/special composition on both sides, isolated from later special and exact reduced-PC extensions. All output differences must be previous out-of-coverage -> exact PC64 unnormal/zero; source D survives only when masked. No native-chip answer or timing inference.')
    out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,ordinary_inputs=len(after_inputs),ordinary_changes=len(ordinary),memory_inputs=total,memory_changes=len(changed))))


if __name__=='__main__':main()
