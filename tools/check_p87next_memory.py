# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify raw ST0 denormal arithmetic against normal memory operands.
Hold the final byte, reject every faulted byte, and cancel at each boundary.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess
from build_storage import is_build_output
from check_mister_p87next import ROOT, J, oracle, pack
from context_reference import fixtures
from load_reference import convert

FORMATS=((0xd8,3,0x3f800000,0xbf800000),
         (0xda,1,1,0xffffffff),
         (0xdc,4,0x3ff0000000000000,0xbff0000000000000),
         (0xde,0,1,0xffff))


def vectors():
    for opcode,fmt,positive,negative in FORMATS:
        for masks in (63,31,61):
            yield 1,opcode,fmt,positive,3,0,0,masks
    for (opcode,fmt,positive,negative),raw,negative_source,pc,rc,group,masks in itertools.product(
            FORMATS,(1,J-1,(1<<79)|1,(1<<79)|(J-1)),range(2),(0,2,3),range(4),(0,4,5),(63,31,61)):
        yield raw,opcode,fmt,negative if negative_source else positive,pc,rc,group,masks


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--iverilog-bin',type=Path,required=True)
    a=p.parse_args()
    out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new own build output required')
    out.mkdir(parents=True)
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    rows=[]
    for raw,opcode,fmt,source,pc,rc,group,masks in vectors():
        if masks&2:
            b=convert(fmt,source)[0]
            aa,bb=(b,raw) if group==5 else (raw,b)
            data,tag,flags,unsupported,_=oracle(int(group!=0),aa,bb,pc,rc,masks)
            assert not unsupported
        else:
            data,tag,flags=raw,2,2
        code=2 if flags&~masks else 0
        cw=0xc0|masks|pc<<8|rc<<10
        ins=opcode<<8|group<<3
        rows.append(pack((raw,ins,source,cw,0,data,tag,code,flags,0,0,0),
                         (80,16,80,16,1,80,2,2,6,1,4,4)))
    own=out/'memory.hex'
    own.write_text(''.join(f'{v:080x}\n' for v in rows),encoding='ascii',newline='\n')
    contexts=fixtures()
    selected=[contexts[t*32+g*4] for t in range(8) for g in range(4)]
    for name,vals,width in [('vectors',[int.from_bytes(v,'little') for v,_ in selected],188),
                            ('physical',[int.from_bytes(v,'little') for _,v in selected],160),('bases',[0]*32,5)]:
        (out/(name+'.hex')).write_text(''.join(f'{v:0{width}x}\n' for v in vals),encoding='ascii',newline='\n')
    rtl=sorted((ROOT/'rtl').glob('*.sv'))
    bench=ROOT/'sim/numeric_memory_tb.sv'
    source_files=rtl+[bench,Path(__file__).resolve(),ROOT/'tools/check_mister_p87next.py',
                      ROOT/'verification/context_reference.py',ROOT/'verification/load_reference.py']
    hashes={f.relative_to(ROOT).as_posix():digest(f) for f in source_files}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=dict(os.environ)
    env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    binary=out/'sim.vvp'
    cmd=[str(iv),'-g2012','-s','numeric_memory_tb','-Pnumeric_memory_tb.UNNORMAL_SPECIAL_ONLY=1',
         '-Pnumeric_memory_tb.EXACT_ZERO_PC_ONLY=1','-Pnumeric_memory_tb.RAW_DENORMAL_ONLY=1',
         '-o',str(binary),*map(str,rtl),str(bench)]
    comp=subprocess.run(cmd,env=env,capture_output=True,timeout=120)
    (out/'compile.log').write_bytes(comp.stdout+comp.stderr)
    assert not comp.returncode
    run=subprocess.run([str(vvp),str(binary),'+special='+str(own),'+count='+str(len(rows)),
                        *['+'+n+'='+str(out/(n+'.hex')) for n in ('vectors','physical','bases')]],
                       env=env,capture_output=True,timeout=900)
    raw=run.stdout+run.stderr
    (out/'run.log').write_bytes(raw)
    m=re.search(rb'PASS unnormal special bytes: (\d+) checks, (\d+) sequences, (\d+) commands, (\d+) faults, (\d+) cancellations',raw)
    assert not run.returncode and m and int(m[2])==len(rows),raw.decode(errors='replace')
    assert int(m[4])==18 and int(m[5])==22
    assert hashes=={f.relative_to(ROOT).as_posix():digest(f) for f in source_files}
    binary.unlink()
    result=dict(schema='palim8087-p87next-memory-v1',passed=True,cases=len(rows),
                checks=int(m[1]),commands=int(m[3]),faults=int(m[4]),cancellations=int(m[5]),
                sources_sha256=hashes,fixture_sha256=digest(own),log_sha256=digest(out/'run.log'),
                original_chip_tested=False,native_timing=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print({k:result[k] for k in ('passed','cases','checks','faults','cancellations')},flush=True)


if __name__=='__main__':
    main()
