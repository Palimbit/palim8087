# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify the S-70 normal-dominant unnormal add/subtract domain with exact rational expectations."""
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
from unnormal_add_reference import primitive_vectors as packed_vectors,slice_vectors as packed_slice_vectors


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'build/unnormal-add')
    args=parser.parse_args();suffix='.exe' if os.name=='nt' else ''
    def executable(name):
        path=args.iverilog_bin/(name+suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler,runtime=executable('iverilog'),executable('vvp');output=args.output.resolve()
    if not output.is_relative_to(ROOT/'build'):parser.error('output must be inside project build directory')
    output.mkdir(parents=True,exist_ok=False)
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/arithmetic_tb.sv','sim/unnormal_add_slice_tb.sv','verification/unnormal_add_reference.py','verification/arithmetic_reference.py','verification/arithmetic-encodings.json',
              'verification/load_reference.py','tools/check_unnormal_add.py','tools/check_unnormal_add_mutations.py','docs/unnormal-add.md','docs/sources.json']
    for source in sources:
        snapshot=output/'source'/source;snapshot.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,snapshot)
    vectors=list(packed_vectors());sequences=list(packed_slice_vectors())
    fixture=output/'unnormal-add.hex';sequence_file=output/'unnormal-add-slice.hex'
    for file,data in [(fixture,vectors),(sequence_file,sequences)]:file.write_bytes(''.join(f'{v:072x}\n' for v in data).encode('ascii'))
    result={'sources_sha256':{s:sha(output/'source'/s) for s in sources},
            'tools_sha256':{Path(p).name:sha(Path(p)) for p in [compiler,runtime]},
            'vectors':len(vectors),'vector_sha256':sha(fixture),'sequences':len(sequences),'sequence_sha256':sha(sequence_file),
            'steps':[],'passed':False,'original_8087_hardware_vectors':False,'original_instruction_timing':False,'board_tested':False}
    env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    rtl=[str(output/'source'/s) for s in sources if s.startswith('rtl/')]
    commands=[('version',[compiler,'-V'])]
    for label,top,data,number in [('arithmetic','arithmetic_tb',fixture,len(vectors)),('slice','unnormal_add_slice_tb',sequence_file,len(sequences))]:
        commands += [(label+'-compile',[compiler,'-g2012','-Wall','-s',top,'-o',str(output/(label+'.vvp')),*rtl,str(output/'source/sim'/(top+'.sv'))]),
                     (label+'-simulate',[runtime,str(output/(label+'.vvp')),'+vectors='+str(data),'+count='+str(number)])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300);log=output/(name+'.log');log.write_bytes(run.stdout+run.stderr)
        step={'name':name,'command':command,'exit_code':run.returncode,'log_sha256':sha(log)}
        if name.endswith('simulate'):
            match=re.search(rb'PASS [a-z ]+: (\d+) checks',run.stdout);step['checks']=int(match[1]) if match else 0;passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:passed=False;break
    result['passed']=passed and len(result['steps'])==len(commands);result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(json.dumps({'passed':result['passed'],'checks':result['checks'],'output':str(output)}))
    return 0 if result['passed'] else 1


if __name__=='__main__':sys.exit(main())
