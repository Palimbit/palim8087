# SPDX-License-Identifier: GPL-3.0-or-later
"""Distribute the verified PCS 86 campaign using DOS real-mode ZIP."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def batch(modules,number):
    lines=['@echo off',f'echo PCS86 DISCO {number} DE 4',
           'if not exist COMMAND.COM goto COMMAND',
           'if not exist PRG.ZIP goto FAIL',
           'if not exist R\\NUL md R']
    for i,m in enumerate(modules):
        tag=m['tag']
        lines += [f'if exist {tag}.OK goto N{i}',
                  'SPACE','if errorlevel 3 goto FAIL','if errorlevel 2 goto FULL',
                  f'if exist {tag}.TXT goto RECOVER',f'if exist {tag}.COM goto RECOVER',
                  f'unzip -o -qq PRG.ZIP {tag}.COM','if errorlevel 1 goto FAIL',
                  f'echo Ejecutando {tag}',f'{tag} > {tag}.TXT',
                  'if errorlevel 3 goto FAIL',f'if errorlevel 2 goto Z{i}',
                  'if errorlevel 1 goto FAIL',f':Z{i}',
                  f'zip -q R\\{tag}.ZIP {tag}.TXT','if errorlevel 1 goto FAIL',
                  f'unzip -C -tqq R\\{tag}.ZIP {tag}.TXT','if errorlevel 1 goto FAIL',
                  f'echo ok> {tag}.OK',f'del {tag}.TXT',f'del {tag}.COM',f':N{i}']
    lines += ['echo Disquete terminado. Conservar la carpeta R y los OK.',
              'echo terminado> DONE.TXT','goto END',':FULL',
              'echo Espacio reservado agotado. Conservar este disquete.',
              f'echo Preparar otra copia del DISCO {number} y copiar los OK a ella.',
              'echo Continuar con P87ALL en la nueva copia.',
              'echo Conservar las carpetas R de ambas partes.',
              'goto END',':RECOVER',
              'echo Hay TXT o COM de una prueba interrumpida. Conservar todo.',
              'goto END',':COMMAND',
              'echo Copiar COMMAND.COM de la misma version de su DOS.',
              'goto END',':FAIL','echo ERROR. Conservar todos los archivos.','goto END',':END']
    return ('\r\n'.join(lines)+'\r\n').encode('ascii')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--tools',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    from build_storage import is_build_output
    if not is_build_output(a.output.resolve(),ROOT) or a.output.exists():
        parser.error('new build output required')
    build=a.build
    m=json.loads((build/'manifest.json').read_bytes())
    proof=json.loads((build/'runner-check.json').read_bytes())
    assert proof['passed'] and proof['rows']==m['expected_rows']
    a.output.mkdir()
    subprocess.run(['C:/msys64/usr/bin/nasm.exe','-f','bin','-o',str(a.output/'SPACE.COM'),
                    str(ROOT/'diagnostics/floppy_space.asm')],check=True)
    groups=[[] for _ in range(4)]
    for i,module in enumerate(m['modules']):
        groups[i*4//len(m['modules'])].append(module)
    volumes=[]
    for number,modules in enumerate(groups,1):
        disk=a.output/f'DISCO{number}'
        disk.mkdir()
        for src,dst in [('Zip.exe','ZIP.EXE'),('UnZip.exe','UNZIP.EXE'),
                        ('LICENSE.TXT','ZIP-LIC.TXT'),('README.TXT','ZIP-INFO.TXT')]:
            shutil.copyfile(a.tools/src,disk/dst)
        shutil.copyfile(a.output/'SPACE.COM',disk/'SPACE.COM')
        (disk/'P87ALL.BAT').write_bytes(batch(modules,number))
        (disk/'SUITE.ID').write_text(m['suite_id']+'\r\n','ascii')
        (disk/'DISK.ID').write_text(f'{m["suite_id"]},DISCO{number}\r\n','ascii')
        with zipfile.ZipFile(disk/'PRG.ZIP','w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for module in modules:
                src=build/'DOS'/(module['tag']+'.COM')
                assert sha(src)==module['binary_sha256']
                info=zipfile.ZipInfo(src.name,(2026,12,16,0,0,0))
                info.compress_type=zipfile.ZIP_DEFLATED
                z.writestr(info,src.read_bytes())
        allocated=sum((p.stat().st_size+511)//512*512 for p in disk.iterdir())
        assert allocated+131072+262144+8192<2847*512
        with zipfile.ZipFile(a.output/f'DISCO{number}.zip','w',zipfile.ZIP_DEFLATED) as z:
            for p in sorted(disk.iterdir()):z.write(p,p.name)
        volumes.append(dict(disk=number,modules=[x['tag'] for x in modules],input_allocated=allocated))
    shutil.copyfile(build/'manifest.json',a.output/'manifest.json')
    (a.output/'volumes.json').write_text(json.dumps(dict(suite_id=m['suite_id'],
         initial_disks=4,continuation_supported=True,volumes=volumes),indent=2)+'\n','ascii')
    print(m['suite_id'],m['expected_rows'],len(m['modules']),'modules in 4 initial disks')
if __name__=='__main__':
    main()
