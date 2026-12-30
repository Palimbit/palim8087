# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare short F2XM1 controls to the published FPTAN exponent gate in RAM."""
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
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build directory required')
    revision,size,expected=ASSETS['listing']
    uri=BASE+revision
    with urlopen(uri,timeout=30) as remote:
        blob=remote.read()
    assert len(blob)==size and sha256(blob).hexdigest()==expected
    needed=set(range(900,924))|set(range(1045,1057))|{1003,1004,1014}
    records={}
    for line in blob.decode().splitlines():
        m=re.match(r'^#(\d{4})\t[^\t]*\t([0-9a-f]{4})\t(.*)$',line)
        if m and int(m[1]) in needed:
            records[int(m[1])]=(m[2],m[3])
    assert set(records)==needed
    equal=[(901,1045),(912,1050),(913,1051),(916,1054),(917,1055),(912,1003)]
    assert all(records[x][0]==records[y][0] for x,y in equal)
    assert all('out=0x10' in records[a][1] and 'SUB [0x6]' in records[a][1] for a in (915,1053))
    assert all('cond=0x1a' in records[a][1] and 'cond=!' not in records[a][1] for a in (918,1056))
    assert '->#0950' in records[918][1] and '->#1082' in records[1056][1]
    assert 'fracConst' in records[919][1] and 'fracB' in records[919][1]
    assert 'call J3,' in records[920][1] and 'call J16,' in records[921][1]
    assert 'FLD1,FLDL2T,FLD2E,FLDPI' in records[1003][1]
    assert 'fracConst' in records[1014][1] and 'fracA' in records[1014][1]
    assert records[914][1]!=records[1052][1]
    sources=['tools/audit_f2xm1_short_controls.py','tools/audit_f2xm1_grs_controls.py']
    findings=dict(shared_exponent_selector_and_transfers=len(equal),
                  same_exponent_difference_operation=True,same_gate_polarity=True,
                  exponent_copy_destinations_differ=True,short_division_and_range_handler=True,
                  constant_selector_shared_by_4_architectural_constant_loads=True,
                  sign_exponent_inference='The analogous documented FPTAN branch bypasses division/rational work at unbiased exponent <= -64. The shared comparator supports the same threshold for the F2XM1 short path, pending chip confirmation.',
                  internal_fraction_mapping_established=False,full_selected_PC_resolved=False)
    result=dict(schema='palim8087-f2xm1-short-controls-v1',passed=True,findings=findings,
                listing=dict(uri=uri,sha256=expected,bytes=size,retained=False),
                consulted_addresses=dict(F2XM1=[900,923],FPTAN=[1045,1056],constant_load=[1003,1004,1014]),
                interpreted_FPTAN='https://www.righto.com/2026/09/8087-tangent-cordic.html',
                source_git_lf_sha256={f:sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
                native_capture=False,original_timing_qualified=False,ROM_or_microprogram_retained=False)
    out.mkdir(parents=True)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(findings))


if __name__=='__main__':
    main()
