# SPDX-License-Identifier: GPL-3.0-or-later
"""Check original comparison/FXAM policy and condition-field validity."""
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
from build_storage import is_build_output
from compare_reference import packed_vectors,sequence_vectors,encodings
from transfer_reference import VALUES,INITIAL


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'build/compare')
    args=parser.parse_args()
    suffix='.exe' if os.name=='nt' else ''
    def executable(name):
        path=args.iverilog_bin/(name+suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler,runtime=executable('iverilog'),executable('vvp')
    output=args.output.resolve()
    if not is_build_output(output,ROOT):parser.error('new output under build required')
    output.mkdir(parents=True,exist_ok=False)
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    sources+=['sim/compare_tb.sv','verification/compare_reference.py','verification/special_reference.py',
              'verification/arithmetic_reference.py','verification/load_reference.py','verification/transfer_reference.py','verification/extract_reference.py','tools/check_compare.py',
              'sim/compare_slice_tb.sv','docs/comparison.md','docs/sources.json']
    for source in sources:
        snapshot=output/'source'/source;snapshot.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,snapshot)
    vectors=list(packed_vectors());fixture=output/'compare.hex'
    fixture.write_bytes(''.join(f'{v:048x}\n' for v in vectors).encode('ascii'))
    sequences=list(sequence_vectors(INITIAL));sequence_file=output/'compare-sequences.hex'
    sequence_file.write_bytes(''.join(f'{v:024x}\n' for v in sequences).encode('ascii'))
    decoder=[0]*65536
    for opcode,exam,test,pops,index in encodings():
        assert not decoder[opcode];decoder[opcode]=128|(int(exam)<<6)|(int(test)<<5)|(pops<<3)|index
    decoder_file=output/'compare-decode.hex'
    decoder_file.write_bytes(''.join(f'{v:02x}\n' for v in decoder).encode('ascii'))
    load_file=output/'loads.hex'
    load_file.write_bytes(''.join(f'{((n&((1<<64)-1))<<80)|payload:036x}\n' for n,payload in zip(VALUES,INITIAL)).encode('ascii'))
    result={'sources_sha256':{s:sha(output/'source'/s) for s in sources},
            'tools_sha256':{Path(p).name:sha(Path(p)) for p in [compiler,runtime]},
            'compare_vectors':len(vectors),'compare_vector_sha256':sha(fixture),
            'sequences':len(sequences),'sequence_sha256':sha(sequence_file),'decode_sha256':sha(decoder_file),
            'decoded_byte_pairs':sum(bool(v) for v in decoder),'load_sha256':sha(load_file),
            'steps':[],'passed':False,'original_8087_hardware_vectors':False,'original_instruction_timing':False,'board_tested':False}
    env=os.environ.copy();env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    rtl=[str(output/'source'/s) for s in sources if s.startswith('rtl/')]
    commands=[('version',[compiler,'-V']),
              ('compare-compile',[compiler,'-g2012','-Wall','-s','compare_tb','-o',str(output/'compare.vvp'),*rtl,str(output/'source/sim/compare_tb.sv')]),
              ('compare-simulate',[runtime,str(output/'compare.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors))])]
    commands += [('slice-compile',[compiler,'-g2012','-Wall','-s','compare_slice_tb','-o',str(output/'slice.vvp'),*rtl,str(output/'source/sim/compare_slice_tb.sv')]),
                 ('slice-simulate',[runtime,str(output/'slice.vvp'),'+vectors='+str(sequence_file),'+count='+str(len(sequences)),
                                    '+decode='+str(decoder_file),'+loads='+str(load_file)])]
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
