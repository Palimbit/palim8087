# SPDX-License-Identifier: GPL-3.0-or-later
"""Build a reproducible, single-session DOS campaign; no hardware execution."""
import argparse
import binascii
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from build_storage import is_build_output

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
import importlib
from probe_suite_cases import ANCHORS,raw
MAX_MODULE_CASES=512


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def quiet_restore_wait(case):
    if case.group not in ['SKE','SNN','RC2','IFX','RDN','UAD','UMQ']:return False
    opcodes=['d8 c1','d8 e1'] if case.group=='UAD' else ['d8 c9'] if case.group=='UMQ' else ['d9 fd','d9 f8']
    if case.code not in [['dd26','@mem_in+0','9b',op] for op in opcodes]:return False
    if len(case.memory)!=94:return False
    cw=int.from_bytes(case.memory[:2],'little');sw=int.from_bytes(case.memory[2:4],'little')
    return cw==case.cw and not sw&0x8080 and not (sw&63)&~(cw&63)


def batch(modules):
    lines=['echo off','rem Original palim8087 campaign: never overwrite an existing RUN directory.']
    lines += [f'if not exist {m["tag"]}.COM goto FAIL' for m in modules]
    for n in range(1,33):
        lines += [f'if not exist RUN{n:04d}\\NUL goto R{n:04d}']
    lines += ['echo No free RUN0001..RUN0032 directory.','goto END']
    for n in range(1,33):
        lines += [f':R{n:04d}',f'set P87RUN=RUN{n:04d}','goto RUN']
    lines += [':RUN','md %P87RUN%','if not exist %P87RUN%\\NUL goto FAIL',
              'copy SUITE.ID %P87RUN%\\SUITE.ID > NUL','if errorlevel 1 goto FAIL',
              'echo module,status> %P87RUN%\\STATUS.CSV']
    for i,module in enumerate(modules):
        tag=module['tag']
        lines += [f'echo {i+1}/{len(modules)} {tag}',f'{tag} > %P87RUN%\\{tag}.TXT',
                  'if errorlevel 3 goto FAIL','if errorlevel 2 goto T'+str(i),'if errorlevel 1 goto FAIL',
                  f'echo {tag},collected>> %P87RUN%\\STATUS.CSV','goto N'+str(i),':T'+str(i),
                  f'echo {tag},timeout>> %P87RUN%\\STATUS.CSV',':N'+str(i)]
    lines += ['echo Collection finished. This is not a numerical PASS.',
              'echo collection-finished> %P87RUN%\\DONE.TXT',
              'echo Keep the whole %P87RUN% directory.','goto END',':FAIL',
              'echo Collection stopped: keep the partial RUN directory.',':END','set P87RUN=']
    return ('\r\n'.join(lines)+'\r\n').encode('ascii')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--cases',default='probe_suite_cases',help='Case module in verification/ with campaign()')
    parser.add_argument('--no-bcd',action='store_true',help='Leave out the FBSTP midpoint probe')
    parser.add_argument('--nasm-bin',type=Path,default=Path('C:/msys64/usr/bin') if os.name=='nt' else Path('/usr/bin'))
    args=parser.parse_args();output=args.output.resolve()
    if not is_build_output(output,ROOT):parser.error('new project or dedicated G: build required')
    output.mkdir(parents=True,exist_ok=False)
    tool=args.nasm_bin.resolve()/('nasm.exe' if os.name=='nt' else 'nasm')
    disasm=args.nasm_bin.resolve()/('ndisasm.exe' if os.name=='nt' else 'ndisasm')
    env=os.environ.copy();env['PATH']=str(tool.parent)+os.pathsep+env.get('PATH','')
    sources=['diagnostics/suite_runner.asm','verification/probe_suite_cases.py',*([f'verification/{args.cases}.py'] if args.cases!='probe_suite_cases' else []),'verification/load_reference.py',
             'tools/build_8087_suite.py','tools/build_storage.py','tools/analyze_8087_suite.py','tools/build_8087_probe.py',
             'tools/analyze_8087_probe.py','diagnostics/probe_bcd.asm','verification/store_reference.py','verification/bcd_store_reference.py',
             'verification/arithmetic_reference.py','verification/test_probe_analysis.py',
             'verification/tangent_reference.py','verification/constant_reference.py',
             'verification/suite_dos_harness.py','verification/suite_batch_harness.py',
             'tools/check_8087_suite.py','tools/plan_control_observations.py','tools/plan_fnstenv_observations.py','tools/plan_restore_observations.py','tools/plan_unnormal_zero_observations.py','tools/plan_unnormal_special_observations.py','tools/plan_unnormal_exact_pc_observations.py','tools/plan_scale_empty_observations.py','tools/plan_scale_infinity_observations.py','verification/scale_infinity_reference.py','tools/plan_nan_c2_observations.py','verification/nan_c2_observations.py','verification/scale_nan_remainder_c2_reference.py','verification/context_reference.py','verification/remainder_partial_observations.py','tools/plan_remainder_partial_observations.py','verification/remainder_denormal_observations.py','tools/plan_remainder_denormal_observations.py','verification/unnormal_dominant_observations.py','tools/plan_unnormal_dominant_observations.py','docs/diagnostic-suite.md','LICENSE']
    for source in sources:
        dest=output/'source'/source;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/source,dest)
    def run(command,cwd,log):
        p=subprocess.run([str(v) for v in command],cwd=cwd,env=env,capture_output=True,timeout=120)
        log.write_bytes(p.stdout+p.stderr)
        if p.returncode:raise RuntimeError(f'failed: {log}')
    run([tool,'-v'],output,output/'nasm-version.log')
    cases=importlib.import_module(args.cases).campaign()
    canonical=json.dumps([c.metadata() for c in cases],sort_keys=True).encode()
    identity=hashlib.sha256(canonical+f'module_limit={MAX_MODULE_CASES};'.encode()+
                            (ROOT/'diagnostics/suite_runner.asm').read_text().encode()+b''.join(raw(v) for v in ANCHORS)).hexdigest()[:16].upper()
    pack=output/'DOS';pack.mkdir()
    modules=[];global_id=0
    groups={}
    for case in cases:groups.setdefault(case.group,[]).append(case)
    for group,items in groups.items():
        for chunk_index,start in enumerate(range(0,len(items),MAX_MODULE_CASES)):
            chunk=items[start:start+MAX_MODULE_CASES];tag=f'{group}{chunk_index:02d}'
            folder=output/tag;folder.mkdir()
            (folder/'suite_config.inc').write_text(f'%define SUITE_ID "{identity}"\n%define MODULE_TAG "{tag}"\n%define PROBE_CASE_COUNT {len(chunk)}\n',encoding='ascii')
            (folder/'suite_anchors.inc').write_text('db '+','.join(str(b) for v in ANCHORS for b in raw(v))+'\n',encoding='ascii')
            records=[];text=[]
            for case in chunk:
                meta=case.metadata();meta['id']=f'{global_id:04X}';global_id+=1;records.append(meta)
                pieces=[];code_len=0
                for piece in case.code:
                    if piece.startswith('@'):
                        symbol=piece[1:]
                        assert symbol.split('+')[0] in ['mem_in','mem_out','guard_delay','op_buffer']
                        pieces.append('dw '+symbol);code_len+=2
                    else:
                        data=bytes.fromhex(piece);pieces.append('db '+','.join(str(b) for b in data));code_len+=len(data)
                assert code_len<=32,(case.name,code_len)
                if case.group in ['SKE','SNN','RC2','IFX','RDN','UAD','UMQ']:assert quiet_restore_wait(case),case.name
                if case.cw&63!=63 and not quiet_restore_wait(case):
                    assert all(0x9b not in bytes.fromhex(p) for p in case.code if not p.startswith('@')),case.name
                text += [f'dw {int(meta["id"],16)}, {case.cw}',f'db {int(case.timing)}, {len(case.stack)}, {len(case.memory)}, {case.capture}, {code_len}']
                data=b''.join(raw(v) for v in reversed(case.stack))+case.memory
                if data:text+=['db '+','.join(str(b) for b in data)]
                text+=pieces
            (folder/'suite_cases.inc').write_text('\n'.join(text)+'\n',encoding='ascii')
            source=output/'source/diagnostics/suite_runner.asm'
            run([tool,'-f','bin','-O0','-l',tag+'.lst','-o',tag+'.COM',source],folder,folder/'assemble.log')
            run([tool,'-f','bin','-O0','-o','repeat.bin',source],folder,folder/'reproduce.log')
            binary=(folder/(tag+'.COM')).read_bytes()
            assert binary==(folder/'repeat.bin').read_bytes() and len(binary)<65280
            begin=binary.index(b'P87_CASES_BEGIN')+len(b'P87_CASES_BEGIN');end=binary.index(b'P87_CASES_END',begin)
            cursor=begin
            for case,meta in zip(chunk,records):
                head=binary[cursor:cursor+9];length=9+head[5]*10+head[6]+head[8]
                record=binary[cursor:cursor+length];cursor+=length
                assert int.from_bytes(head[:2],'little')==int(meta['id'],16)
                assert int.from_bytes(head[2:4],'little')==case.cw
                assert record[9:9+head[5]*10+head[6]]==b''.join(raw(v) for v in reversed(case.stack))+case.memory
                meta['crc16']=f'{binascii.crc_hqx(record,0xffff):04X}'
                meta['compiled_code_le']=record[-head[8]:].hex().upper() if head[8] else ''
                meta['record_sha256']=hashlib.sha256(record).hexdigest()
            assert cursor==end
            code_end=binary.index(b'PALIM8087_SUITE_V1,')
            (folder/'code.bin').write_bytes(binary[:code_end])
            run([disasm,'-b','16','-o','0x100','code.bin'],folder,folder/'disassembly.log')
            shutil.copyfile(folder/(tag+'.COM'),pack/(tag+'.COM'))
            modules.append(dict(tag=tag,kind='suite',binary_sha256=sha(pack/(tag+'.COM')),binary_bytes=len(binary),
                                case_count=len(chunk),cases=records,code_bytes=code_end))
    # Keep the FBSTP midpoint/ULP campaign intact, including its independent parser.
    bcd_output=output/'bcd'
    if not args.no_bcd:run([sys.executable,ROOT/'tools/build_8087_probe.py','--nasm-bin',tool.parent,'--output',bcd_output],ROOT,output/'bcd-build.log')
    if not args.no_bcd:
        bcd=json.loads((bcd_output/'manifest.json').read_text())
        shutil.copyfile(bcd_output/'P87BCD.COM',pack/'P87BCD.COM')
        modules.append(dict(tag='P87BCD',kind='bcd',binary_sha256=bcd['binary_sha256'],binary_bytes=bcd['binary_bytes'],
                            case_count=bcd['expected_rows'],manifest=bcd))
    (pack/'P87ALL.BAT').write_bytes(batch(modules))
    (pack/'SUITE.ID').write_bytes((identity+'\r\n').encode('ascii'))
    readme=('PALIM8087 - CAMPANA COMPLETA DOS\r\n\r\n'
            'Copiar esta carpeta a un disco escribible del PCS86. DOS 2+ y 8087.\r\n'
            'Arrancar DOS sin aplicaciones ni gestores que utilicen la FPU.\r\n'
            'Desde esta carpeta ejecutar: P87ALL\r\n'
            'Guardar entera la carpeta RUNxxxx creada. No editar los TXT.\r\n'
            'Cada nueva ejecucion usa otra carpeta (hasta 32).\r\n'
            'Se necesitan 16 MB libres para los resultados de cada ejecucion.\r\n'
            'No mide electricamente MHz ni identifica la revision del chip.\r\n'
            'No cambia discos, BIOS ni configura el temporizador.\r\n'
            'La FPU se inicializa: no ejecutar desde una aplicacion que la use.\r\n'
            'Si se detiene, conservar tambien los archivos parciales.\r\n'
            'La recogida completa NO significa que el core FPGA este validado.\r\n')
    (pack/'LEEME.TXT').write_bytes(readme.encode('ascii'))
    (pack/'LICENSE.TXT').write_bytes((ROOT/'LICENSE').read_text().replace('\n','\r\n').encode('ascii'))
    files={p.name:dict(bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(pack.iterdir())}
    (pack/'FILES.LST').write_bytes(('\r\n'.join(f'{v["sha256"]} {k}' for k,v in files.items())+'\r\n').encode('ascii'))
    # Standard 720 KB FAT12: 1024-byte clusters, 713 data clusters. Account
    # for the P87DOS subdirectory as well as file allocation, without DOS files.
    allocated=sum(((f.stat().st_size+1023)//1024)*1024 for f in pack.iterdir())
    directory_bytes=(((len(list(pack.iterdir()))+2)*32+1023)//1024)*1024
    manifest=dict(schema='palim8087-suite-v1',suite_id=identity,modules=modules,
                  generic_cases=len(cases),expected_rows=sum(m['case_count'] for m in modules),
                  module_case_limit=MAX_MODULE_CASES,
                  fits_720k_data_disk=allocated+directory_bytes<=713*1024,
                  allocated_720k_bytes=allocated+directory_bytes,
                  anchors80=[f'{v:020X}' for v in ANCHORS],files=files,
                  source_sha256={s:sha(output/'source'/s) for s in sources},nasm_sha256=sha(tool),ndisasm_sha256=sha(disasm),
                  hardware_tested=False,executed=False,clock_identification=False,stepping_identification=False,
                  numerical_pass=False,raw_pit_samples_only=True)
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    with zipfile.ZipFile(output/'P87DOS.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for p in sorted(pack.iterdir()):
            info=zipfile.ZipInfo('P87DOS/'+p.name,(2026,10,28,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            archive.writestr(info,p.read_bytes())
    print(json.dumps(dict(built=True,suite_id=identity,modules=len(modules),cases=manifest['expected_rows'],
                          dos_bytes=sum(p.stat().st_size for p in pack.iterdir()),output=str(output))))


if __name__=='__main__':main()
