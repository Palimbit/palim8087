# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify complete DOS ZIP captures, integrity failures and 8086 space checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import zipfile
from unicorn import Uc,UC_ARCH_X86,UC_MODE_16,UC_HOOK_INTR
from unicorn.x86_const import *
from unpack_pcs86_zip import restore

def space(binary,free,sectors=1,bytes_per_sector=512,invalid=False):
    u=Uc(UC_ARCH_X86,UC_MODE_16)
    u.mem_map(0,0x20000)
    u.mem_write(0x10100,binary)
    u.reg_write(UC_X86_REG_CS,0x1000)
    result=[]
    def interrupt(uc,num,_):
        assert num==0x21
        ah=uc.reg_read(UC_X86_REG_AX)>>8
        if ah==0x36:
            assert uc.reg_read(UC_X86_REG_DX)&255==0
            for reg,value in ((UC_X86_REG_AX,65535 if invalid else sectors),
                              (UC_X86_REG_BX,free),(UC_X86_REG_CX,bytes_per_sector)):
                uc.reg_write(reg,value)
        elif ah==0x4c:
            result.append(uc.reg_read(UC_X86_REG_AX)&255)
            uc.emu_stop()
        else:raise AssertionError(ah)
    u.hook_add(UC_HOOK_INTR,interrupt)
    u.emu_start(0x10100,0x10100+len(binary),count=1000)
    return result[0]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--package',type=Path,required=True)
    parser.add_argument('--dos-test',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    a=parser.parse_args()
    m=json.loads((a.package/'manifest.json').read_bytes())
    proof=json.loads((a.build/'runner-check.json').read_bytes())
    assert proof['passed'] and proof['rows']==m['expected_rows']==57524
    a.output.mkdir(exist_ok=False)
    disks=[a.dos_test/f'C{i}' for i in range(1,5)]
    for disk in disks:
        assert (disk/'DONE.TXT').exists()
    assert restore(m,disks,a.output/'restored')==len(m['modules'])
    totals=dict(raw=0,zip=0)
    for module in m['modules']:
        name=module['tag']+'.TXT'
        actual=(a.output/'restored'/name).read_bytes()
        expected=(a.build/'synthetic-only'/name).read_bytes()
        assert actual==expected
        totals['raw']+=len(actual)
    for disk in disks:
        totals['zip']+=sum(p.stat().st_size for p in (disk/'R').glob('*.ZIP'))
    # Missing and duplicate volumes are rejected before creating output.
    faults=[]
    for name,parts in [('missing',disks[:-1]),('duplicate',disks+[disks[0]])]:
        try:restore(m,parts,a.output/name)
        except ValueError:faults.append(name)
        else:raise AssertionError(name)
        assert not (a.output/name).exists()
    broken=a.output/'broken-disk'
    shutil.copytree(disks[0],broken)
    target=next((broken/'R').glob('*.ZIP'))
    raw=target.read_bytes()
    target.write_bytes(raw[:-12])
    try:restore(m,[broken,*disks[1:]],a.output/'damaged')
    except (ValueError,zipfile.BadZipFile):faults.append('truncated-zip')
    else:raise AssertionError('truncated archive accepted')
    assert not (a.output/'damaged').exists()
    binary=(a.package/'SPACE.COM').read_bytes()
    checks=0
    for clusters,expected in ((0,2),(511,2),(512,0),(513,0),(2847,0)):
        assert space(binary,clusters)==expected
        checks+=1
    assert space(binary,0,invalid=True)==4
    volume=json.loads((a.package/'volumes.json').read_bytes())
    for item in volume['volumes']:
        disk=a.package/f"DISCO{item['disk']}"
        size=sum((p.stat().st_size+511)//512*512 for p in disk.iterdir())
        assert size+131072+262144+8192<2847*512
        with zipfile.ZipFile(disk/'PRG.ZIP') as z:
            assert z.testzip() is None
            for tag in item['modules']:
                assert z.read(tag+'.COM')==(a.build/'DOS'/(tag+'.COM')).read_bytes()
    report=dict(passed=True,suite_id=m['suite_id'],rows=m['expected_rows'],
                modules=len(m['modules']),initial_disks=4,
                continuation_supported=True,totals=totals,negative_controls=faults,
                space_checks=checks+1,every_restored_byte_equal=True,
                dos_zip_execution='DOSBox-X normal core, cputype=8086, XMS/EMS disabled',
                collector_execution='Unicorn, every FPU operation intercepted',
                numerical_oracle=False,original_hardware_tested=False,
                manifest_sha256=hashlib.sha256((a.package/'manifest.json').read_bytes()).hexdigest())
    (a.output/'result.json').write_text(json.dumps(report,indent=2)+'\n','ascii')
    print(report)
if __name__=='__main__':
    main()
