# SPDX-License-Identifier: GPL-3.0-or-later
"""Package the PCS 86 campaign for hard-disk execution with floppy transport.

One program floppy installs to C:\\P87. Modules run from the hard disk, each
completed text is renamed atomically, and every quarter is compressed once.
Result floppies keep the layout accepted by unpack_pcs86_zip.py.
"""
import argparse
import json
from pathlib import Path
import shutil
import zipfile
from build_pcs86_compact import sha
from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
FLOPPY = 2847 * 512
QUARTERS = 4
# UNZIP exits 1 for warnings such as a missing TZ; 2 and above are errors.

INSTALL = r'''@echo off
if exist C:\P87\SUITE.ID goto EXISTS
if not exist PRG.ZIP goto WHERE
echo Instalando en C:\P87. Necesita unos 25 MB libres.
md C:\P87
copy UNZIP.EXE C:\P87
copy PRG.ZIP C:\P87
if not exist C:\P87\PRG.ZIP goto FAIL
C:
cd \P87
set TZ=UTC0
unzip -o -qq PRG.ZIP
if errorlevel 2 goto FAIL
if not exist SUITE.ID goto FAIL
del PRG.ZIP
echo Instalado. Escribir P87ALL para empezar.
goto END
:EXISTS
echo C:\P87 ya existe. No se ha cambiado nada.
echo Para continuar: C:  luego CD \P87  luego P87ALL
goto END
:WHERE
echo Ejecutar INSTALA desde la unidad del disquete, por ejemplo A:
goto END
:FAIL
echo ERROR de instalacion. Comprobar el espacio libre de C:
:END
'''

MODULE = r'''@echo off
if exist ERROR.TXT goto END
if exist %1.TXT goto END
SPACE
if errorlevel 1 goto FULL
echo Ejecutando %1
%1 > TMP.OUT
if errorlevel 3 goto FAIL
if errorlevel 2 goto KEEP
if errorlevel 1 goto FAIL
:KEEP
ren TMP.OUT %1.TXT
if exist %1.TXT goto END
:FAIL
echo fallo en %1 > ERROR.TXT
goto END
:FULL
echo sin espacio en disco antes de %1 > ERROR.TXT
:END
'''

PACK = r'''@echo off
if exist ERROR.TXT goto END
if exist RES%1.ZIP goto END
echo Comprimiendo la parte %1 de 4. Puede tardar bastante.
if exist TMP.ZIP del TMP.ZIP
zip -q TMP.ZIP -@ < PART%1.LST
if errorlevel 1 goto FAIL
unzip -tqq TMP.ZIP
if errorlevel 2 goto FAIL
ren TMP.ZIP RES%1.ZIP
if exist RES%1.ZIP goto END
:FAIL
echo fallo al comprimir la parte %1 > ERROR.TXT
:END
'''

SKIP = r'''@echo off
if "%1"=="" goto USE
if not exist %1.COM goto USE
if exist %1.TXT goto USE
echo SALTADO > %1.TXT
echo %1 se saltara. Escribir P87ALL para continuar.
goto END
:USE
echo Uso: SALTA MODULO    Ejemplo: SALTA MTN00
:END
'''


README = r'''PCS 86 - MEDIDAS DEL 8087, VERSION PARA DISCO DURO

Hace falta DOS 3.3 o posterior, el 8087 puesto y 25 MB libres en C:

IDA
 1. Copiar todos los archivos de DISCO a un disquete de 1,44 MB.
 2. En el PCS 86, con el disquete puesto:   A:   INSTALA
 3. Quitar el disquete y escribir:   P87ALL
    Se puede apagar o cortar. Para seguir:  C:   CD \P87   P87ALL

VUELTA
 4. Con un disquete vacio y formateado:   GUARDA
    Copia SUITE.ID y la carpeta R, y comprueba la copia.
 5. No borrar C:\P87 hasta haber leido el disquete en el otro PC.

SI ALGO FALLA
 - El equipo se cuelga en un modulo: apuntar su nombre, reiniciar y
   volver a ejecutar P87ALL. Si se cuelga en el mismo, saltarlo con
   SALTA y el nombre, por ejemplo:  SALTA MTN00   y despues P87ALL.
 - Aparece un error: el texto queda en ERROR.TXT. No se pierde lo hecho.
'''


LAYOUT = dict(parts=QUARTERS, folder='P87', space=25)


def set_layout(parts, folder, space):
    global QUARTERS
    QUARTERS = parts
    LAYOUT.update(parts=parts, folder=folder, space=space)


def local(text):
    """Install folder, number of parts and free space of this package."""
    return (text.replace('\\P87', '\\' + LAYOUT['folder']).replace('de 4', f"de {LAYOUT['parts']}")
            .replace('25 MB', f"{LAYOUT['space']} MB"))


def crlf(text):
    return local(text).strip('\n').replace('\n', '\r\n').encode('ascii') + b'\r\n'


def main_batch(groups):
    lines = ['@echo off', 'if not exist SUITE.ID goto WHERE', 'set TZ=UTC0',
             'if exist ERROR.TXT del ERROR.TXT', 'if exist TMP.OUT del TMP.OUT']
    for number, modules in enumerate(groups, 1):
        lines += [f'if exist RES{number}.ZIP goto Q{number}', f'echo Parte {number} de 4']
        lines += [f'call MODULO {m["tag"]}' for m in modules]
        lines += [f'call COMPRIME {number}', 'if exist ERROR.TXT goto FAIL', f':Q{number}']
    lines += ['echo Todo terminado. Escribir GUARDA para copiar a disquete.', 'goto END',
              ':FAIL', 'type ERROR.TXT',
              'echo Se conserva lo hecho. P87ALL continua donde quedo.', 'goto END',
              ':WHERE', 'echo Ejecutar desde C:\\P87', ':END']
    return '\n'.join(lines)


def save_batch():
    lines = ['@echo off', 'set TZ=UTC0', f'if not exist RES{QUARTERS}.ZIP goto NOT',
             'echo Poner un disquete de 1,44 MB vacio y formateado en A:', 'pause']
    for n in range(1, QUARTERS + 1):
        lines += [f':C{n}', 'if not exist A:\\R\\NUL md A:\\R', 'copy SUITE.ID A:\\ > NUL',
                  f'copy RES{n}.ZIP A:\\R',
                  f'if not exist A:\\R\\RES{n}.ZIP goto F{n}',
                  f'unzip -tqq A:\\R\\RES{n}.ZIP', 'if errorlevel 2 goto B' + str(n),
                  f'goto N{n}', f':B{n}', f'del A:\\R\\RES{n}.ZIP', f':F{n}',
                  f'echo La parte {n} no cabe o el disquete falla. Poner OTRO vacio en A:',
                  'echo Ctrl+C para salir.', 'pause', f'goto C{n}', f':N{n}']
    lines += [local('echo Copia terminada y comprobada. No borrar C:\\P87 todavia.'), 'goto END',
              ':NOT', 'echo Falta terminar P87ALL.', ':END']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--package', type=Path, required=True, help='compact package, for ZIP tools and SPACE.COM')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--parts', type=int, default=QUARTERS, help='result archives, one per floppy at most')
    parser.add_argument('--folder', default='P87', help='install folder on C:')
    parser.add_argument('--space-mb', type=int, default=25, help='free space announced by INSTALA')
    a = parser.parse_args()
    set_layout(a.parts, a.folder, a.space_mb)
    if not is_build_output(a.output.resolve(), ROOT) or a.output.exists():
        parser.error('new build output required')
    m = json.loads((a.build / 'manifest.json').read_bytes())
    modules = m['modules']
    groups = [[] for _ in range(QUARTERS)]
    for i, module in enumerate(modules):
        groups[i * QUARTERS // len(modules)].append(module)
    disk = a.output / 'DISCO'
    disk.mkdir(parents=True)
    tools = a.package / 'DISCO1'
    members = {'P87ALL.BAT': crlf(main_batch(groups)), 'MODULO.BAT': crlf(MODULE),
               'COMPRIME.BAT': crlf(PACK), 'SALTA.BAT': crlf(SKIP), 'GUARDA.BAT': crlf(save_batch()),
               'SUITE.ID': (m['suite_id'] + '\r\n').encode('ascii'),
               'SPACE.COM': (tools / 'SPACE.COM').read_bytes(), 'ZIP.EXE': (tools / 'ZIP.EXE').read_bytes()}
    for n, group in enumerate(groups, 1):
        members[f'PART{n}.LST'] = ''.join(x['tag'] + '.TXT\r\n' for x in group).encode('ascii')
    for module in modules:
        src = a.build / 'DOS' / (module['tag'] + '.COM')
        assert sha(src) == module['binary_sha256']
        assert src.name not in members
        members[src.name] = src.read_bytes()
    with zipfile.ZipFile(disk / 'PRG.ZIP', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in members.items():
            info = zipfile.ZipInfo(name, (2026, 12, 16, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    (disk / 'INSTALA.BAT').write_bytes(crlf(INSTALL))
    (disk / 'LEEME.TXT').write_bytes(crlf(README))
    for name in ('UNZIP.EXE', 'ZIP-LIC.TXT', 'ZIP-INFO.TXT'):
        shutil.copyfile(tools / name, disk / name)
    used = sum((p.stat().st_size + 511) // 512 * 512 for p in disk.iterdir())
    assert used + 8192 < FLOPPY, used
    shutil.copyfile(a.build / 'manifest.json', a.output / 'manifest.json')
    print(m['suite_id'], len(modules), 'modules', used, 'of', FLOPPY, 'bytes on one floppy')


if __name__ == '__main__':
    main()
