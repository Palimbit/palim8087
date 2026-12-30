# SPDX-License-Identifier: GPL-3.0-or-later
"""Partition own generated DOS files into deterministic 720KB data transports."""
import argparse,hashlib,json,zipfile
from pathlib import Path

from build_storage import is_build_output
ROOT=Path(__file__).resolve().parents[1]
def sha(b):return hashlib.sha256(b).hexdigest()
def allocated(files):return sum(((len(b)+1023)//1024)*1024 for _,b in files)+(((len(files)+2)*32+1023)//1024)*1024
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['build','output']:p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    manifest=json.loads((a.build/'manifest.json').read_text());source=a.build/'DOS'
    files=[(f.name,f.read_bytes()) for f in sorted(source.iterdir()) if f.is_file()]
    assert len(files)==len(list(source.iterdir()))
    for n,b in files:
        assert Path(n).name==n
        if n in manifest['files']:assert sha(b)==manifest['files'][n]['sha256']
    disks=[[]]
    # Reserve 720KB media for data only, not a boot disk or DOS distribution.
    for item in files:
        if allocated(disks[-1]+[item])>713*1024:disks.append([])
        disks[-1].append(item);assert allocated(disks[-1])<=713*1024
    out.mkdir(parents=True);receipts=[];roundtrip={}
    for i,group in enumerate(disks,1):
        path=out/f'DISCO{i}.zip'
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED) as z:
            for n,b in group:
                info=zipfile.ZipInfo('P87DOS/'+n,(2026,10,28,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
        with zipfile.ZipFile(path) as z:
            for name in z.namelist():assert name not in roundtrip;roundtrip[name]=z.read(name)
        receipts.append(dict(archive=path.name,allocated_FAT12_bytes=allocated(group),sha256=sha(path.read_bytes()),files={n:sha(b) for n,b in group}))
    assert roundtrip=={'P87DOS/'+n:b for n,b in files}
    result=dict(schema='palim8087-data-transports-v1',passed=True,suite_id=manifest['suite_id'],media=receipts,
        all_files_preserved=True,roundtrip_files=len(files),single_collection_after_merge=True,
        source_git_lf_sha256={'tools/package_8087_media.py':sha(Path(__file__).read_bytes().replace(b'\r\n',b'\n'))},
        input_manifest_sha256=sha((a.build/'manifest.json').read_bytes()),
        qualification='Data transport archives only; unzip on preparation PC, copy both P87DOS contents to same writable DOS hard-disk folder before P87ALL. No boot sector, DOS or native execution included.')
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=True,media=len(disks),files=len(files),allocated=[allocated(d) for d in disks])))
if __name__=='__main__':main()
