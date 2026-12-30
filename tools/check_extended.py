# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify extended numeric operations with integer/rational oracles."""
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
from constant_reference import certificates
from sqrt_reference import packed_vectors
from transfer_reference import packed_vectors as packed_transfer_vectors, encodings, VALUES, INITIAL
from round_integer_reference import packed_vectors as packed_integer_round_vectors
from extract_reference import packed_vectors as packed_extract_vectors


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path)
    parser.add_argument('--output',type=Path,default=ROOT/'build/extended')
    args=parser.parse_args()
    suffix='.exe' if os.name=='nt' else ''
    def executable(name):
        path=args.iverilog_bin/(name+suffix) if args.iverilog_bin else shutil.which(name)
        if not path or not Path(path).is_file():
            parser.error(f'{name} not found; use --iverilog-bin')
        return str(Path(path).resolve())
    compiler,runtime=executable('iverilog'),executable('vvp')
    output=args.output.resolve()
    if not is_build_output(output,ROOT):
        parser.error('output must be inside project build directory')
    output.mkdir(parents=True,exist_ok=False)
    sources=['rtl/palim8087_sqrt.sv','rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','sim/sqrt_tb.sv',
             'verification/sqrt_reference.py','verification/arithmetic_reference.py',
             'verification/load_reference.py','verification/special_reference.py','tools/check_extended.py']
    sources += [p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))
                if p.relative_to(ROOT).as_posix() not in sources]
    sources += ['sim/sqrt_slice_tb.sv']
    sources += ['sim/transfer_slice_tb.sv','verification/transfer_reference.py','verification/constant_reference.py']
    sources += ['sim/round_integer_slice_tb.sv','verification/round_integer_reference.py','verification/store_reference.py','verification/bcd_store_reference.py']
    sources += ['docs/sqrt.md','docs/register-transfers.md','docs/sources.json']
    sources += ['docs/round-to-integer.md','docs/constants.md','tools/build_storage.py']
    sources += ['sim/extract_tb.sv','sim/extract_slice_tb.sv','verification/extract_reference.py','docs/extract.md']
    for source in sources:
        snapshot=output/'source'/source
        snapshot.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/source,snapshot)
    certificate_file=output/'constants.json'
    certificate_file.write_bytes((json.dumps({f'{op:02x}':dict(row,payload=f"{row['payload']:020x}") for op,row in certificates().items()},indent=2)+'\n').encode())
    vectors=list(packed_vectors())
    fixture=output/'sqrt.hex'
    fixture.write_bytes(''.join(f'{v:048x}\n' for v in vectors).encode('ascii'))
    transfers=list(packed_transfer_vectors())
    transfer_file=output/'transfers.hex'
    transfer_file.write_bytes(''.join(f'{v:0184x}\n' for v in transfers).encode('ascii'))
    decoder=[0]*65536
    for opcode,op,index in encodings():
        assert not decoder[opcode]
        decoder[opcode]=128|(op<<3)|(int(op in [1,7,8,10] or op>=11)<<2)|(int(op in [3,9])<<1)
    decoder_file=output/'transfer-decode.hex'
    decoder_file.write_bytes(''.join(f'{v:02x}\n' for v in decoder).encode('ascii'))
    load_file=output/'loads.hex'
    load_file.write_bytes(''.join(f'{((n&((1<<64)-1))<<80)|payload:036x}\n' for n,payload in zip(VALUES,INITIAL)).encode('ascii'))
    integer_rounds=list(packed_integer_round_vectors())
    integer_round_file=output/'round-integer.hex'
    integer_round_file.write_bytes(''.join(f'{v:048x}\n' for v in integer_rounds).encode('ascii'))
    extracts=list(packed_extract_vectors());extract_file=output/'extract.hex'
    extract_file.write_bytes(''.join(f'{v:064x}\n' for v in extracts).encode('ascii'))
    extract_slice_file=output/'extract-slice.hex';extract_slice_vectors=[]
    for v in extracts[-128:]:
        for pc in range(4):
            for rc in range(4):extract_slice_vectors.append((v<<16)|(0xff|(pc<<8)|(rc<<10)))
    extract_slice_file.write_bytes(''.join(f'{v:068x}\n' for v in extract_slice_vectors).encode('ascii'))
    result={'sources_sha256':{s:sha(output/'source'/s) for s in sources},
            'tools_sha256':{Path(p).name:sha(Path(p)) for p in [compiler,runtime]},
            'sqrt_vectors':len(vectors),'sqrt_vector_sha256':sha(fixture),
            'constant_certificates_sha256':sha(certificate_file),'constant_profile':'intel-1987-c5-fixed-chopped',
            'constant_mode_independence':'documented RC ignored; PC exact-transfer rule; not chip observations',
            'transfer_sequences':len(transfers),'transfer_vector_sha256':sha(transfer_file),
            'transfer_decode_sha256':sha(decoder_file),'transfer_encodings':sum(bool(v) for v in decoder),
            'transfer_load_sha256':sha(load_file),
            'round_integer_vectors':len(integer_rounds),'round_integer_sha256':sha(integer_round_file),
            'extract_vectors':len(extracts),'extract_sha256':sha(extract_file),
            'extract_slice_sequences':len(extract_slice_vectors),'extract_slice_sha256':sha(extract_slice_file),
            'steps':[],'passed':False,'original_8087_hardware_vectors':False,
            'original_instruction_timing':False,'board_tested':False}
    env=os.environ.copy()
    env['PATH']=str(Path(compiler).parent)+os.pathsep+env.get('PATH','')
    commands=[('version',[compiler,'-V']),
              ('extract-compile',[compiler,'-g2012','-Wall','-s','extract_tb','-o',str(output/'extract.vvp'),
                                   str(output/'source/rtl/palim8087_extract.sv'),str(output/'source/sim/extract_tb.sv')]),
              ('extract-simulate',[runtime,str(output/'extract.vvp'),'+vectors='+str(extract_file),'+count='+str(len(extracts))]),
              ('extract-slice-compile',[compiler,'-g2012','-Wall','-s','extract_slice_tb','-o',str(output/'extract-slice.vvp'),
                                         *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim/extract_slice_tb.sv')]),
              ('extract-slice-simulate',[runtime,str(output/'extract-slice.vvp'),'+vectors='+str(extract_slice_file),'+count='+str(len(extract_slice_vectors))]),
              ('sqrt-compile',[compiler,'-g2012','-Wall','-s','sqrt_tb','-o',str(output/'sqrt.vvp'),
                               *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim/sqrt_tb.sv')]),
              ('sqrt-simulate',[runtime,str(output/'sqrt.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors))]),
              ('slice-compile',[compiler,'-g2012','-Wall','-s','sqrt_slice_tb','-o',str(output/'slice.vvp'),
                                *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim/sqrt_slice_tb.sv')]),
              ('slice-simulate',[runtime,str(output/'slice.vvp'),'+vectors='+str(fixture),'+count='+str(len(vectors))]),
              ('transfer-compile',[compiler,'-g2012','-Wall','-s','transfer_slice_tb','-o',str(output/'transfer.vvp'),
                                   *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],str(output/'source/sim/transfer_slice_tb.sv')]),
              ('transfer-simulate',[runtime,str(output/'transfer.vvp'),'+vectors='+str(transfer_file),'+count='+str(len(transfers)),
                                    '+decode='+str(decoder_file),'+loads='+str(load_file)]),
              ('integer-round-slice-compile',[compiler,'-g2012','-Wall','-s','round_integer_slice_tb','-o',str(output/'round-integer-slice.vvp'),
                                              *[str(output/'source'/s) for s in sources if s.startswith('rtl/')],
                                              str(output/'source/sim/round_integer_slice_tb.sv')]),
              ('integer-round-slice-simulate',[runtime,str(output/'round-integer-slice.vvp'),'+vectors='+str(integer_round_file),'+count='+str(len(integer_rounds))])]
    passed=True
    for name,command in commands:
        run=subprocess.run(command,env=env,capture_output=True,timeout=300)
        log=output/(name+'.log')
        log.write_bytes(run.stdout+run.stderr)
        step={'name':name,'command':command,'exit_code':run.returncode,'log_sha256':sha(log)}
        if name.endswith('simulate'):
            match=re.search(rb'PASS [a-z ]+: (\d+) checks',run.stdout)
            step['checks']=int(match[1]) if match else 0
            passed &= bool(match)
        result['steps'].append(step)
        if run.returncode:
            passed=False
            break
    result['passed']=passed and len(result['steps'])==len(commands)
    result['checks']=sum(s.get('checks',0) for s in result['steps'])
    (output/'result.json').write_bytes((json.dumps(result,indent=2)+'\n').encode())
    print(json.dumps({'passed':result['passed'],'checks':result['checks'],'output':str(output)}))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    sys.exit(main())
