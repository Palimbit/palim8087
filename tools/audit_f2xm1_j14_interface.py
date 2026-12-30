# SPDX-License-Identifier: GPL-3.0-or-later
"""Pinned RAM-only J14 interface metadata; no microprogram retained/translated."""
import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from audit_f2xm1_grs_controls import ASSETS, BASE

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    texts = {}
    assets = {}
    for name, (path, size, digest) in ASSETS.items():
        data = urllib.request.urlopen(BASE+path, timeout=30).read()
        assert len(data) == size and hashlib.sha256(data).hexdigest() == digest
        texts[name] = data.decode()
        assets[name] = dict(url=BASE+path, bytes=size, sha256=digest, retained=False)
    rows = {}
    for line in texts['listing'].splitlines():
        match = re.match(r'^#(\d{4})\t[^\t]*\t[0-9a-f]{4}\t(.*)$', line)
        if match:
            rows[int(match[1])] = match[2]
    assert len(rows) == 1648
    block = [rows[i] for i in range(859, 868)]
    calls = [i for i, s in rows.items() if 'call J14,' in s]
    assert len(block) == 9 and len(calls) == 6 and calls.count(973) == 1
    assert sum('[0x16] -> [0x12]' in s for s in block) == 1
    assert '0x16: quotient register' in texts['documentation']
    assert '0x12: sumReg and sign' in texts['documentation']
    assert '0x13: sumReg and sign and 3 rounding bits' in texts['documentation']
    assert 'J14: \n' in texts['documentation'].replace('\r\n', '\n')
    assert sum('mov imm0x3f -> accumulator' in s for s in block) == 1
    assert not any('call ' in s or 'jmp' in s for s in block)
    assert sum('return' in s for s in block) == 1 and 'unconditional' in block[-1]
    assert not any(re.search(r' -> \[0x(?:8|9|c|d)\]', s) for s in block)
    assert '??no idea??' in block[0] and 'ABC op=' in block[5]
    sources = ['tools/audit_f2xm1_j14_interface.py', 'tools/audit_f2xm1_grs_controls.py']
    result = dict(schema='palim8087-f2xm1-j14-interface-audit-v1', passed=True,
        assets=assets, helper_words=9, direct_call_sites=len(calls), F2XM1_calls=1,
        consulted_windows=dict(J14=[859,867], F2XM1=[961,988]),
        incidental_exposure='Manual entry-label search exposed labels at1 and410. All direct J14 call locations were searched; no other caller bodies or decoder code read.',
        metadata_checks=11,
        findings=dict(quotient_copy_destination_selector='0x12', explicit_exponent_destination_moves=0,
                      explicit_nested_calls=0, explicit_conditional_microcode_branches=0,
                      explicit_unconditional_return=True, counter_initializer=63,
                      rounding_bearing_copy_not_explicit=True),
        uncertainties=['Destination selector0x12 does not establish clear/preserve/update behavior of separate GRS state.',
                       'Unresolved controls may operate on rounding/division state implicitly; absence of a GRS-bearing copy proves no absence of rounding.',
                       'Counter initializer63 does not qualify precision, normalization, latency or enabled-edge count.',
                       'No explicit exponent destination does not rule out implicit state changes or caller-dependent scaling.'],
        quotient_width_qualified=False, return_scale_qualified=False, GRS_lifetime_qualified=False,
        native_capture=False, original_controls_qualified=False, RTL_changed=False,
        listing_retained=False, ROM_or_microprogram_distributed=False, third_party_code_imported=False,
        rights='Granite repository GPL-3.0; original Intel ROM rights unknown. Same pinned material consulted transiently; no original retained or translated microprogram committed. Exposure preserved; no unexposed clean-room claim.',
        source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources},
        qualification='Aggregate functional metadata only. Explicit transfer shape and absent explicit moves/calls are not a decoded division contract or native field policy.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, metadata_checks=11, pinned_assets=len(assets), helper_words=9, direct_calls=6)))


if __name__ == '__main__':
    main()
