# SPDX-License-Identifier: GPL-3.0-or-later
"""Read pinned reference objects in RAM and retain metadata only; no execution."""
import argparse,hashlib,json,urllib.request
from pathlib import Path
from inspect_omf16 import inspect

ROOT=Path(__file__).resolve().parents[1]
OBJECTS=[
 ('e8087-1.1','e8087/1.1/e8087',20782,'a6dab8947b66d6e3c58c386b50ed9538a3d0b17071cf8da790aaace99c7b534e'),
 ('e8087-1.3','e8087/1.3/e8087',21136,'efc9d6abf13ffe5b91be9d14006e12b3f3539b0898a4c1b8dcc4f3692d0f2165'),
 ('e8087-interface-1.3','e8087.lib/1.3/e8087.lib',1825,'74000566275fdbacd4a7bd9bc42f43e3b8bcf40bd5bff46dea4f696b150e13f2')]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build'):p.error('output must be below build')
    objects=[]
    for label,path,size,pin in OBJECTS:
        url='https://mark-ogden.uk/files/intel/Intel86/libraries.86/'+path
        with urllib.request.urlopen(url,timeout=30) as stream:data=stream.read(size+1)
        if len(data)!=size or hashlib.sha256(data).hexdigest()!=pin:raise ValueError('reference bytes differ from pin: '+label)
        result=inspect(data);result.update(id=label,source_url=url,consulted_in_RAM=True,original_retained_on_disk=False,
            disassembled=False,distribution='unknown',rights='Intel notices present; archive access does not grant redistribution rights')
        objects.append(result)
    exported={p['name'] for obj in [objects[1],objects[2]] for m in obj['modules'] for p in m['publics']}
    requested={p['name'] for m in objects[2]['modules'] for p in m['externals']}
    result=dict(schema='palim8087-e8087-object-metadata-audit-v1',date='2026-10-30',objects=objects,
        interface_1p3_name_closure=dict(exported_names=len(exported),requested_unique_names=len(requested),
            unresolved_names=sorted(requested-exported),type_compatibility_checked=False),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in ['tools/inspect_omf16.py','tools/audit_e8087_objects.py']},
        hardware_observations=False,reference_software_executed=False,originals_retained_on_disk=False,
        original_chip_expected_values=False,security_scan_performed=False,
        limitation='Passive framing/metadata audit only. Not authenticity, security, linker/fixup completion, original arithmetic inspection or a numerical oracle.')
    with a.output.open('x',encoding='utf-8',newline='\n') as out:out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(objects=len(objects),records=sum(o['record_count'] for o in objects),name_closure=result['interface_1p3_name_closure'])))


if __name__=='__main__':main()
