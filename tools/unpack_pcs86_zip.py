# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate and restore all PCS 86 module texts from ZIP floppy volumes."""
import argparse
import json
from pathlib import Path
import zipfile

def restore(manifest, disks, output):
    records={}
    expected={m['tag']+'.TXT':m for m in manifest['modules']}
    identity=manifest['suite_id']
    for disk in disks:
        if (disk/'SUITE.ID').read_text('ascii').strip()!=identity:
            raise ValueError('wrong suite '+str(disk))
        for archive in sorted(p for p in (disk/'R').iterdir() if p.suffix.upper()=='.ZIP'):
          with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                name=info.filename.upper()
                if name not in expected or '/' in name or '\\' in name or name in records:
                    raise ValueError('unexpected or duplicate entry '+name)
                module=expected[name]
                bound=1024+module['case_count']*(80 if module['kind']=='bcd' else 512)
                if info.file_size>bound:
                    raise ValueError('oversized module '+name)
                raw=z.read(info)
                text=raw.decode('ascii')
                if module['kind']=='suite':
                    from analyze_8087_suite import analyze_module
                    result=analyze_module(text,manifest,module)
                    if result['recovery_failures']:raise ValueError('recovery failed '+name)
                    status='timeout' if result['timeouts'] else 'collected'
                else:
                    from analyze_8087_probe import analyze
                    analyze(text,module['manifest'],'PCS86 collection, native origin unverified')
                    status='collected'
                records[name]=(raw,status)
    if set(records)!=set(expected):
        raise ValueError('missing modules '+str(set(expected)-set(records)))
    output.mkdir(exist_ok=False,parents=True)
    (output/'SUITE.ID').write_text(identity+'\n','ascii')
    statuses=['module,status']
    for name in expected:
        raw,status=records[name]
        (output/name).write_bytes(raw)
        statuses.append(name[:-4]+','+status)
    (output/'STATUS.CSV').write_text('\n'.join(statuses)+'\n','ascii')
    (output/'DONE.TXT').write_text('collection-finished\n','ascii')
    return len(records)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('disks',nargs='+',type=Path)
    a=parser.parse_args()
    print(restore(json.loads(a.manifest.read_bytes()),a.disks,a.output),'modules restored')

if __name__=='__main__':
    main()
