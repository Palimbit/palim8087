# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the historical FPATAN sequencer corpus with only the new dyadic
admissions changed, verified against the original receipt and exact bounds."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_mister_p87next import ROOT, atan_word, pack, J, MASK


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decode(line):
    v=int(line,16)
    fields=[]
    for w in reversed((1,80,80,16,80,2,6,1,3)):
        fields.append(v & ((1<<w)-1))
        v >>= w
    assert not v
    return fields[::-1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--historical',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--iverilog-bin',type=Path,required=True)
    a=p.parse_args()
    out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new own build output required')
    archived=a.historical.resolve()
    receipt=json.loads((archived/'result.json').read_bytes())
    original=(archived/'vectors.hex').read_bytes()
    assert receipt['passed'] and sha(original)==receipt['fixture_sha256']
    out.mkdir(parents=True)
    rows=original.decode('ascii').splitlines()
    assert len(rows)==38510
    change=[]
    revised=[]
    for i,line in enumerate(rows):
        k,x,y,cw,result,tag,flags,rejected,top=decode(line)
        d=(x>>64&32767)-(y>>64&32767)
        selected=(cw>>8&3)==3 and 26<=d<=33 and x&MASK==y&MASK and bool(x&J) and not(x|y)>>79
        if selected:
            assert rejected and result==0 and flags==0
            result=atan_word(d)
            revised.append(f'{pack((k,x,y,cw,result,0,32,0,top),(1,80,80,16,80,2,6,1,3)):068x}')
            change.append(dict(row=i,gap=d,cw=f'{cw:04X}',result=f'{result:020X}'))
        else:
            revised.append(line)
    assert len(change)==8 and all(r['gap']==33 for r in change)
    new=out/'vectors.hex'
    new.write_text('\n'.join(revised)+'\n',encoding='ascii',newline='\n')
    rtl=sorted((ROOT/'rtl').rglob('*.sv'))
    bench=ROOT/'sim/fyl2x_numeric_slice_tb.sv'
    source_files=rtl+[bench,Path(__file__).resolve(),ROOT/'tools/check_mister_p87next.py']
    hashes={f.relative_to(ROOT).as_posix():sha(f.read_bytes().replace(b'\r\n',b'\n')) for f in source_files}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=dict(os.environ)
    env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    binary=out/'sim.vvp'
    cmd=[str(iv),'-g2012','-s','fyl2x_numeric_slice_tb','-Pfyl2x_numeric_slice_tb.FPATAN=1',
         '-Pfyl2x_numeric_slice_tb.FPATAN_PC53_FIXED=1','-o',str(binary),*map(str,rtl),str(bench)]
    comp=subprocess.run(cmd,env=env,capture_output=True,timeout=120)
    (out/'compile.log').write_bytes(comp.stdout+comp.stderr)
    assert not comp.returncode
    run=subprocess.run([str(vvp),str(binary),'+vectors='+str(new),'+count='+str(len(rows))],
                       env=env,capture_output=True,timeout=900)
    raw=run.stdout+run.stderr
    (out/'run.log').write_bytes(raw)
    m=re.search(rb'PASS binary transcendental slice: (\d+) checks, (\d+) vectors',raw)
    assert not run.returncode and m and int(m[2])==len(rows), raw.decode(errors='replace')
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f.read_bytes().replace(b'\r\n',b'\n')) for f in source_files}
    binary.unlink()
    result=dict(schema='palim8087-p87next-prior-fpatan-replay-v1',passed=True,
                cases=len(rows),checks=int(m[1]),unchanged_expectations=len(rows)-len(change),
                new_admissions=change,original_fixture_sha256=sha(original),
                original_receipt_sha256=sha((archived/'result.json').read_bytes()),
                fixture_sha256=sha(new.read_bytes()),sources_sha256=hashes,
                log_sha256=sha(raw),original_chip_tested=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print({k:result[k] for k in ('passed','cases','checks','unchanged_expectations')},flush=True)


if __name__=='__main__':
    main()
