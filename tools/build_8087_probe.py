# SPDX-License-Identifier: GPL-3.0-or-later
"""Build an original 8086 DOS diagnostic; never execute it on this host."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path

from build_storage import is_build_output
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from load_reference import encode_normal,decode_extended


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def adjacent(raw,direction):
    exp=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if direction>0:
        if sig==(1<<64)-1:exp+=1;sig=1<<63
        else:sig+=1
    else:
        if sig==1<<63:exp-=1;sig=(1<<64)-1
        else:sig-=1
    return (exp<<64)|sig


def probe_cases():
    cases=[]
    for integer in [0,1,2,3,7,11,15,31,127,32767,999999,999999999999999998]:
        midpoint=encode_normal(Fraction(2*integer+1,2))
        for offset in [-2,-1,0,1,2]:
            raw=midpoint
            for _ in range(abs(offset)):raw=adjacent(raw,1 if offset>0 else -1)
            for sign in range(2):
                value=raw|(sign<<79)
                cases.append({'input80':f'{value:020X}','label':f'{"-" if sign else "+"}({integer}+1/2), offset {offset:+d} ULP',
                              'exact_value':str(decode_extended(value))})
    for integer in [0,1,11,999999999999999999,1000000000000000000]:
        for sign in range(2):
            raw=(encode_normal(Fraction(integer)) if integer else 0)|(sign<<79)
            cases.append({'input80':f'{raw:020X}','label':f'{"-" if sign else "+"}{integer}',
                          'exact_value':str(decode_extended(raw))})
    for magnitude,name in [(0x7fff8000000000000000,'infinity'),(0x7fffc000000000000123,'NAN')]:
        for sign in range(2):cases.append({'input80':f'{magnitude|(sign<<79):020X}','label':f'{"-" if sign else "+"}{name}','exact_value':None})
    for index,case in enumerate(cases):case['id']=f'{index:04X}'
    return cases


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--nasm-bin',type=Path,default=Path('C:/msys64/usr/bin') if os.name=='nt' else Path('/usr/bin'))
    parser.add_argument('--output',type=Path,default=ROOT/'build/8087-probe')
    args=parser.parse_args();suffix='.exe' if os.name=='nt' else ''
    compiler=args.nasm_bin.resolve()/('nasm'+suffix);disassembler=args.nasm_bin.resolve()/('ndisasm'+suffix)
    if not compiler.is_file() or not disassembler.is_file():parser.error('nasm and ndisasm must exist in --nasm-bin')
    output=args.output.resolve()
    if not is_build_output(output,ROOT):parser.error('new project or dedicated G: build required')
    output.mkdir(parents=True,exist_ok=False)
    sources=['diagnostics/probe_bcd.asm','tools/build_8087_probe.py','tools/build_storage.py','verification/load_reference.py',
             'tools/analyze_8087_probe.py','verification/test_probe_analysis.py','verification/store_reference.py',
             'verification/arithmetic_reference.py','verification/bcd_store_reference.py','docs/diagnostic-bcd.md','docs/sources.json']
    for source in sources:
        snapshot=output/'source'/source;snapshot.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,snapshot)
    cases=probe_cases()
    (output/'cases.bin').write_bytes(b''.join(int(c['input80'],16).to_bytes(10,'little') for c in cases))
    (output/'cases.inc').write_bytes(f'%define PROBE_CASE_COUNT {len(cases)}\n'.encode('ascii'))
    env=os.environ.copy();env['PATH']=str(compiler.parent)+os.pathsep+env.get('PATH','')
    steps=[]
    def run(name,command):
        result=subprocess.run(command,cwd=output,env=env,capture_output=True,timeout=60)
        log=output/(name+'.log');log.write_bytes(result.stdout+result.stderr)
        steps.append({'name':name,'command':command,'exit_code':result.returncode,'log_sha256':sha(log)})
        if result.returncode:raise RuntimeError(f'{name} failed; inspect {log}')
    run('version',[str(compiler),'-v'])
    assembly=str(output/'source/diagnostics/probe_bcd.asm')
    run('assemble',[str(compiler),'-f','bin','-O0','-o','P87BCD.COM','-l','P87BCD.lst',assembly])
    run('reproduce',[str(compiler),'-f','bin','-O0','-o','P87BCD-verify.COM',assembly])
    binary=(output/'P87BCD.COM').read_bytes()
    assert binary==(output/'P87BCD-verify.COM').read_bytes()
    assert 0<len(binary)<65280
    code_end=binary.index(b'PALIM8087_BCD_V1\r\n')
    (output/'P87BCD-code.bin').write_bytes(binary[:code_end])
    run('disassemble',[str(disassembler),'-b','16','-o','0x100','P87BCD-code.bin'])
    run('parser-tests',[sys.executable,'-m','unittest','discover','-s',str(output/'source/verification'),
                        '-p','test_probe_analysis.py','-v'])
    manifest={'schema':'palim8087-bcd-probe-v1','case_count':len(cases),'expected_rows':len(cases)*8,
              'sources_sha256':{s:sha(output/'source'/s) for s in sources},
              'tools_sha256':{'nasm':sha(compiler),'ndisasm':sha(disassembler)},
              'binary_sha256':sha(output/'P87BCD.COM'),'case_binary_sha256':sha(output/'cases.bin'),
              'case_include_sha256':sha(output/'cases.inc'),'listing_sha256':sha(output/'P87BCD.lst'),
              'code_bytes':code_end,'binary_bytes':len(binary),'reproducible':True,
              'executed':False,'board_tested':False,'original_8087_hardware_vectors':False,
              'parser_tests_synthetic_only':True,
              'clock_measurement':False,'stepping_identification':False,'cases':cases,'steps':steps}
    (output/'manifest.json').write_bytes((json.dumps(manifest,indent=2)+'\n').encode())
    print(json.dumps({'built':True,'cases':len(cases),'rows':len(cases)*8,'binary_bytes':len(binary),
                      'sha256':manifest['binary_sha256'],'executed':False,'output':str(output)}))


if __name__=='__main__':main()
