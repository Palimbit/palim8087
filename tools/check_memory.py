# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify all four memory numeric formats and composed instruction execution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
from build_storage import is_build_output
import re
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from memory_reference import packed_vectors,FORMATS,OPERATIONS


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'build/memory')
    args=parser.parse_args();suffix='.exe' if os.name=='nt' else ''
    def executable(name):
        path=args.iverilog_bin/(name+suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler,runtime=executable('iverilog'),executable('vvp');output=args.output.resolve()
    if not is_build_output(output, ROOT):parser.error('output must be inside project build directory')
    output.mkdir(parents=True,exist_ok=False)
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/memory_slice_tb.sv','verification/memory_reference.py','verification/arithmetic_reference.py',
              'verification/compare_reference.py','verification/load_reference.py','verification/special_reference.py','tools/check_memory.py',
              'docs/memory-arithmetic.md','docs/sources.json']
    sources += ['tools/build_storage.py']
    for source in sources:
        snapshot=output/'source'/source;snapshot.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,snapshot)
    vectors=list(packed_vectors());fixture=output/'memory.hex'
    fixture.write_bytes(''.join(f'{v:080x}\n' for v in vectors).encode('ascii'))
    decoder=[0]*65536
    for opcode,(fmt,width) in FORMATS.items():
        for group in range(8):
            for mode in range(3):
                for rm in range(8):
                    index=(opcode<<8)|(mode<<6)|(group<<3)|rm
                    decoder[index]=(32768|(int(group in [2,3])<<11)|(int(group==3)<<10)|
                                    (int(group in [5,7])<<9)|(OPERATIONS.get(group,1)<<7)|(fmt<<4)|width)
    decode_file=output/'memory-decode.hex';decode_file.write_bytes(''.join(f'{v:04x}\n' for v in decoder).encode('ascii'))
    result={'sources_sha256':{s:sha(output/'source'/s) for s in sources},
            'tools_sha256':{Path(p).name:sha(Path(p)) for p in [compiler,runtime]},
            'sequences':len(vectors),'sequence_sha256':sha(fixture),'decode_sha256':sha(decode_file),
            'decoded_byte_pairs':sum(bool(v) for v in decoder),'steps':[],'passed':False,
            'original_8087_hardware_vectors':False,'original_instruction_timing':False,'board_tested':False}
    env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    commands=[('version',[compiler,'-V']),
              ('compile',[compiler,'-g2012','-Wall','-s','memory_slice_tb','-o',str(output/'memory.vvp'),
                          *[str(output/'source'/s) for s in sources if s.endswith('.sv')]]),
              ('simulate',[runtime,str(output/'memory.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors)),'+decode='+str(decode_file)])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step={'name':name,'command':command,'exit_code':run.returncode,'log_sha256':sha(log)}
        if name=='simulate':
            match=re.search(rb'PASS memory numeric: (\d+) checks',run.stdout);step['checks']=int(match[1]) if match else 0;passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(json.dumps({'passed':result['passed'],'checks':result['checks'],'sequences':len(vectors),'output':str(output)}))
    return 0 if result['passed'] else 1


if __name__=='__main__':sys.exit(main())
