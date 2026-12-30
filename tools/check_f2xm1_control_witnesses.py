# SPDX-License-Identifier: GPL-3.0-or-later
"""Audit frozen software PC/RC observations and current native-test coverage."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification'))
import f2xm1_reconstruction_words_reference as m


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not out.is_relative_to(ROOT/'build') or out.exists():
        p.error('new build directory required')
    out.mkdir(parents=True)
    paths = [ROOT/'evidence/f2xm1-control-witnesses.json', ROOT/'evidence/f2xm1-fdiv-control.json']
    capture, division = [json.loads(path.read_text()) for path in paths]
    source_hashes = {}
    for data, keys in [(capture, ['angle','pc','rc','cw','baseline_PC3_RC0','role']),
                       (division, ['pc','rc','cw','top','bottom','mathematical_prediction'])]:
        assert data['capture_checks_passed'] and data['frozen_before_capture']
        encoded = json.dumps([{k:r[k] for k in keys} for r in data['results']], separators=(',', ':')).encode()
        assert hashlib.sha256(encoded).hexdigest() == data['plan_sha256']
        for s, h in data['source_git_lf_sha256'].items():
            assert s not in source_hashes or source_hashes[s] == h
            source_hashes[s] = h
            assert hashlib.sha256((ROOT/s).read_bytes().replace(b'\r\n', b'\n')).hexdigest() == h
        for s, h in data['input_receipts_sha256'].items():
            assert hashlib.sha256(Path(s).read_bytes()).hexdigest() == h
    rows = capture['results']
    lookup = {(r['angle'], r['pc'], r['rc']):r for r in rows}
    assert len(lookup) == len(rows) == 336
    angles = sorted({r['angle'] for r in rows})
    assert len(angles) == 28
    stats = []
    for pc, bits in [(0,24), (2,53), (3,64)]:
        selected = [r for r in rows if r['pc'] == pc]
        varying = [s for s in angles if len({lookup[s,pc,rc]['result'] for rc in range(4)}) > 1]
        off_grid = sum(bool(int(r['result'],16) & ((1 << (64-bits))-1)) for r in selected)
        unnormal = sum(0 < int(r['result'],16) >> 64 < 32767 and not int(r['result'],16) & (1 << 63)
                       for r in selected)
        changed_PC = sum(lookup[s,pc,0]['result'] != lookup[s,3,0]['result'] for s in angles)
        post_matches = 0
        for r in selected:
            raw = int(lookup[r['angle'],3,0]['result'],16)
            value = m.F(raw & ((1 << 64)-1))*m.F(2)**((raw >> 64)-16383-63)
            rounded = m.quantize(value, bits, ['nearest','floor','ceil','floor'][r['rc']])
            post_matches += f'{m.packet(rounded):020X}' == r['result']
        stats.append(dict(pc=pc, nominal_bits=bits, observations=len(selected),
                          RC_varying_angles=varying, off_nominal_precision_grid=off_grid,
                          nonzero_exponent_without_integer_bit=unnormal,
                          changed_from_PC3_at_RC0=changed_PC, PC3_value_final_quantization_matches=post_matches))
    assert all(not s['RC_varying_angles'] for s in stats)
    assert [s['changed_from_PC3_at_RC0'] for s in stats] == [25,25,0]
    assert [s['off_nominal_precision_grid'] for s in stats] == [88,88,0]
    assert all(lookup[s,3,0]['same_as_PC3_RC0'] for s in angles)
    for r in division['results']:
        rounded = m.quantize(m.F(14,5), {0:24,2:53,3:64}[r['pc']], ['nearest','floor','ceil','floor'][r['rc']])
        assert r['result'] == r['mathematical_prediction'] == f'{m.packet(rounded):020X}'
    assert len(division['results']) == 12
    assert all(len({r['result'] for r in division['results'] if r['pc'] == pc}) == 2 for pc in [0,2,3])
    delivery_path = ROOT/'evidence/dos-campaign-f2xm1-residual-pairs.json'
    delivery = json.loads(delivery_path.read_text())
    directory = Path(delivery['delivery_directory'])
    manifest_path = directory/'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    present = {(v['code'][0].replace(' ','').lower(),tuple(v['stack80']),v['cw'])
               for mod in manifest['modules'] if mod['kind'] == 'suite' for v in mod['cases'] if len(v['code']) == 1}
    for r in rows:
        assert ('d9f0',(r['angle'],),r['cw']) in present
    for r in division['results']:
        assert ('d8f1',(r['top'],r['bottom']),r['cw']) in present
    for name, h in delivery['delivery_sha256'].items():
        assert hashlib.sha256((directory/name).read_bytes()).hexdigest() == h
    source_hashes['tools/check_f2xm1_control_witnesses.py'] = hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest()
    inputs = paths+[delivery_path,manifest_path]
    result = dict(schema='palim8087-f2xm1-control-witness-analysis-v1', passed=True,
                  F2XM1_observations=336, PC3_RC0_replays=28, unchanged_replays=True,
                  pending_discrepancies=21, matching_controls=7, PC_stats=stats,
                  changed_from_PC3_RC0=sum(not r['same_as_PC3_RC0'] for r in rows),
                  FDIV_control_matches=12, FDIV_RC_varies_at_each_PC=True,
                  current_delivery_files_verified=len(delivery['delivery_sha256']),
                  current_DOS_suite=manifest['suite_id'], prepared_F2XM1_cases=336, prepared_FDIV_cases=12,
                  source_git_lf_sha256=source_hashes,
                  input_receipts_sha256={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs},
                  native_capture=False, original_J14_controls_qualified=False, RTL_changed=False,
                  qualification='Software observations only. PC changes25/28 witnesses; RC has no observed effect in this finite F2XM1 sample. Generic FDIV14/5 matches all twelve modes, qualifying only this harness control. Off-grid reduced-PC F2XM1 results exclude a simple final24/53-bit rounding model; they do not establish native behavior or a complete internal algorithm. Twenty-one PC3/RC0 profile discrepancies remain unchanged.')
    (out/'result.json').write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8', newline='\n')
    print(json.dumps(dict(PC_stats=stats, FDIV_matches=12, prepared_cases=348,
                          delivery_files=result['current_delivery_files_verified'], source_files=len(source_hashes))))


if __name__ == '__main__':
    main()
