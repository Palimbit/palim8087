# SPDX-License-Identifier: GPL-3.0-or-later
"""Check original FYL2XP1 zero-path control metadata without retaining ROM data."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.request import urlopen

from audit_f2xm1_grs_controls import ASSETS, BASE, ROOT
from build_storage import is_build_output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path)
    out=parser.parse_args().output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new build directory required')
    revision,size,digest=ASSETS['listing']
    uri=BASE+revision
    with urlopen(uri,timeout=30) as response:
        data=response.read()
    assert len(data)==size and sha256(data).hexdigest()==digest
    wanted=set(range(1446,1461))|{410,1259,1287}
    rows={}
    for line in data.decode().splitlines():
        match=re.match(r'^#(\d{4})\t[^\t]*\t([0-9a-f]{4})\t(.*)$',line)
        if match and int(match[1]) in wanted:
            rows[int(match[1])]=(match[2],match[3])
    assert set(rows)==wanted
    assert '->#1285' in rows[1259][1]
    assert 'farjump J13,' in rows[1287][1] and 'cond=0x20' in rows[1287][1]
    assert 'set st(0) empty' in rows[1446][1] and 'stack pop' in rows[1447][1]
    assert rows[1449][0]==rows[410][0]
    assert '->#1454' in rows[1450][1] and 'cond=!(0x24' in rows[1450][1]
    assert 'tmpB' in rows[1452][1] and 'st(0)' in rows[1452][1]
    assert '->#1459' in rows[1454][1] and 'cond=0x20' in rows[1454][1]
    assert 'tmpA' in rows[1459][1] and 'st(0)' in rows[1459][1]
    assert all('RNI' in rows[i][1] for i in (1453,1460))
    direct=(1446,1447,1448,1449,1450,1451,1452,1453,1454,1459,1460)
    assert all('call ' not in rows[i][1] and 'exception:' not in rows[i][1] for i in direct)
    findings=dict(argument_zero_branch=True,shared_path_pop=1,zero_or_normal_class_copies_a_temporary=True,
                  generic_product_path_bypassed=True,explicit_precision_exception_in_zero_route=False,
                  shared_control_at_divide_entry=True,opaque_sign_control_semantics_resolved=False)
    result=dict(schema='palim8087-fyl2xp1-zero-control-metadata-v1',passed=True,native_capture=False,
                listing=dict(uri=uri,bytes=size,sha256=digest,retained=False),
                consulted_addresses=dict(fyl2xp1=[1259,1287],zero_and_product=[1446,1460],divide=[410]),
                findings=findings,ROM_or_microprogram_retained=False,
                source_git_lf_sha256={name:sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
                                      for name in ('tools/audit_fyl2xp1_zero_controls.py','tools/audit_f2xm1_grs_controls.py')})
    out.mkdir(parents=True)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(findings))


if __name__=='__main__':
    main()
