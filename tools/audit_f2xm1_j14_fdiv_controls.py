# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare pinned J14/FDIV control metadata, without retaining a microprogram."""
import argparse
import concurrent.futures
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from audit_f2xm1_grs_controls import ASSETS, BASE

ROOT = Path(__file__).resolve().parents[1]


def get(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'palim8087-source-audit'})
    return urllib.request.urlopen(request, timeout=30).read()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    urls = {name: BASE+path for name, (path, _, _) in ASSETS.items()}
    for name, (path, _, _) in ASSETS.items():
        relative = path.split('/', 1)[1]
        urls[name+'-current'] = BASE+'main/'+relative
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        pending = {name: pool.submit(get, url) for name, url in urls.items()}
        bodies = {name: future.result() for name, future in pending.items()}
    assets = {}
    latest = {}
    for name, (path, size, digest) in ASSETS.items():
        assert len(bodies[name]) == size and hashlib.sha256(bodies[name]).hexdigest() == digest
        assets[name] = dict(url=urls[name], bytes=size, sha256=digest, retained=False)
        current = bodies[name+'-current']
        latest[name] = dict(url=urls[name+'-current'], sha256=hashlib.sha256(current).hexdigest(),
                            bytes=len(current), matches_pinned_content=current == bodies[name],
                            retained=False, latest_commit_not_claimed=True)
    records = {}
    for line in bodies['listing'].decode().splitlines():
        match = re.match(r'^#(\d{4})\t[^\t]*\t([0-9a-f]{4})\t(.*)$', line)
        if match:
            records[int(match[1])] = (int(match[2], 16), match[3])
    assert len(records) == 1648
    j14 = [records[i][1] for i in range(859, 868)]
    fdiv = [records[i][1] for i in range(410, 439)]
    assert '-------J3-------' in fdiv[0] and '-------J14-------' in j14[0]
    assert 'BCop' in records[414][1] and 'BCop' in records[859][1]
    assert records[414][0] != records[859][0]
    assert records[418][0] == records[864][0]
    assert sum(word == records[859][0] for word, _ in records.values()) == 1
    shared_occurrences = sum(word == records[864][0] for word, _ in records.values())
    assert shared_occurrences == 7
    assert '[0x16] -> [0x10]' in records[422][1]
    assert '[0x16] -> [0x12]' in records[866][1]
    assert sum('call J11,' in s for s in fdiv) == 1 and not any('call J11,' in s for s in j14)
    assert '[0x8]expA' in records[437][1] and ' -> [0x8]' in records[437][1]
    assert not any(re.search(r' -> \[0x(?:8|9|c|d)\]', s) for s in j14)
    # Only relative placement metadata; do not retain opcode words or a trace.
    assert 'SUB [0x6]' in records[419][1] and 'SUB [0x6]' in records[863][1]
    assert 418 < 419 and 864 > 863
    findings = dict(entry_controls_identical=False,
                    entry_control_hamming_distance=(records[414][0] ^ records[859][0]).bit_count(),
                    J14_entry_control_occurrences=1,
                    shared_control_occurrences=shared_occurrences,
                    shared_control_order_relative_to_subtract_differs=True,
                    explicit_precision_helper_calls=dict(FDIV=1, J14=0),
                    explicit_exponent_write_in_FDIV=True, explicit_exponent_write_in_J14=False,
                    quotient_destination_selectors_differ=True)
    sources = ['tools/audit_f2xm1_j14_fdiv_controls.py', 'tools/audit_f2xm1_grs_controls.py']
    result = dict(schema='palim8087-f2xm1-j14-fdiv-controls-v1', passed=True, metadata_checks=12,
                  assets=assets, current_main_content=latest, consulted_windows=dict(FDIV=[410,438], J14=[859,867]),
                  global_search_scope='Exact control equality and counts across the pinned words; no other routine bodies inspected.',
                  findings=findings, complete_FDIV_J14_equivalence_established=False,
                  opaque_control_semantics_qualified=False, precision_latency_scale_qualified=False,
                  inference='J14 cannot be assigned the complete FDIV contract solely from a quotient read or a shared control. Explicit differences require a separate nanomachine/rounding-state contract; their numeric effects remain unknown.',
                  native_capture=False, RTL_changed=False, new_numeric_profile_selected=False,
                  original_listing_or_ROM_retained=False, translated_microprogram_distributed=False,
                  third_party_decoder_read=False,
                  rights='Granite GPL-3.0 repository, original Intel ROM rights separate/unknown. Aggregate factual metadata only retained; exposure acknowledged, no unexposed clean-room claim.',
                  source_git_lf_sha256={s:hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for s in sources})
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(passed=True, findings=findings, current_main_content=latest)))


if __name__ == '__main__':
    main()
