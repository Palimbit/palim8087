# SPDX-License-Identifier: GPL-3.0-or-later
"""Select small logarithm witnesses for the next combined PCS 86 run."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from random import Random

from check_log_tiny_normal import digest, verify_capture
from probe_f2xm1_neighborhood import ROOT

SCHEMA = 'palim8087-log-tiny-normal-physical-plan-v1'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--factors', action='store_true', help='Offset factors and the two earlier PC64 cells')
    modes.add_argument('--normalization', action='store_true', help='General FYL2X integer alignment')
    modes.add_argument('--overflow', action='store_true', help='General FYL2X overflow boundary')
    modes.add_argument('--offset', action='store_true', help='Both small offsets and normal multipliers')
    modes.add_argument('--boundary', action='store_true', help='Include masked and unmasked underflow')
    args = parser.parse_args()
    capture_sha = digest(args.reference)
    schema = 'palim8087-log-tiny-boundary-physical-plan-v1' if args.boundary else SCHEMA
    prefix = 'LTB' if args.boundary else 'LTN'
    if args.offset:
        schema, prefix = 'palim8087-log-offset-physical-plan-v1', 'LOB'
    if args.factors:
        schema, prefix = 'palim8087-log-factor-physical-plan-v1', 'LFA'
    if args.normalization:
        schema, prefix = 'palim8087-fyl2x-normalization-physical-plan-v1', 'FLN'
    if args.overflow:
        schema, prefix = 'palim8087-fyl2x-overflow-physical-plan-v1', 'FLO'
    evidence = ROOT / 'evidence'
    packet = json.loads((evidence / 'pcs86-transcendental-precision-dos-20261119.json').read_bytes())
    manifest_path = Path(packet['export']) / 'manifest.json'
    assert digest(manifest_path) == packet['archives']['manifest.json']
    manifest = json.loads(manifest_path.read_bytes())
    previous = {}
    for module in manifest['modules']:
        for row in module.get('cases', ()):
            if row.get('compiled_code_le') in ('D9F1', 'D9F9') and len(row.get('stack80', ())) == 2:
                previous[(row['compiled_code_le'], tuple(row['stack80']), row['cw'])] = [module['tag'], row['id']]
    for path in sorted(evidence.glob('*-physical-plan-*.json')):
        if path.resolve() == args.output.resolve():
            continue
        prior_plan = json.loads(path.read_bytes())
        if prior_plan.get('schema') == schema and prior_plan.get('reference_sha256') == capture_sha:
            continue
        for row in prior_plan.get('rows', ()):
            if row.get('opcode_le') in ('D9F1', 'D9F9') and row.get('prior_c1') is None and row.get('source_tags') is None:
                previous[(row['opcode_le'], tuple(row['stack80']), row['cw'])] = [path.name, row['id']]

    buckets = defaultdict(list)
    if args.overflow:
        from check_fyl2x_overflow import RECEIPT, archived_inputs
        archive = json.loads(RECEIPT.read_bytes())['evidence']
        assert capture_sha == archive['overflow-replay/result.json']['sha256']
        for row in archived_inputs():
            x, cw, z, sw = (int(row[k], 16) for k in ('x', 'control', 'result', 'sw'))
            if sw & 8:
                kind = 'unmasked-adjusted' if not cw & 8 else 'masked-overflow'
            elif z >> 64 & 32767 == 32767:
                kind = 'directed-infinity'
            elif z & ((1 << 79) - 1) == 0x7ffeffffffffffffffff:
                kind = 'directed-maximal'
            else:
                kind = 'finite-neighbor'
            pc = cw >> 8 & 3
            row.update(pc=pc, exponent=(x >> 64 & 32767)-16383, opcode_le='D9F1')
            key = (kind, pc, cw >> 10 & 3, z >> 79, sw >> 9 & 1, bool(row['events']), bool(cw & 128))
            buckets[key].append(row)
    elif args.normalization:
        from check_fyl2x_normalization import load_capture
        from probe_fyl2x_normalization import predict
        for row in load_capture(args.reference):
            x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
            row['opcode_le'] = 'D9F1'
            row['pc'] = cw >> 8 & 3
            if row['sample'] in (2, 3, 4) and row['exponent'] in (-1, 0):
                group = 'sqrt2'
            elif predict(x,y,cw,sticky=False)[0] != int(row['result'],16):
                group = 'sticky'
            elif row['exponent'] in (-16382, 16383):
                group = 'range'
            else:
                group = 'ordinary'
            signed_exponent = row['exponent'] < 0
            key = (group, signed_exponent, row['pc'], cw >> 10 & 3,
                   row['sample'] if group == 'sqrt2' else row['tag'],
                   row['flags'], bool(row['events']))
            buckets[key].append(row)
    elif args.factors:
        from check_log_factors import ARCHIVE, OPCODES, load_capture
        from f2xm1_reconstruction_reference import exponent_of
        from load_reference import decode_extended
        from log_factor_fixed import predict
        for row in load_capture(args.reference):
            x, y, cw = (int(row[k], 16) for k in ('x', 'y', 'control'))
            op = row['operation']
            row['opcode_le'] = f"{OPCODES[op]:04X}"
            row['pc'] = cw >> 8 & 3
            expected = int(row['result'], 16)
            if row['exponent'] == -2 and row['family'] in ('limit', 'neighbor'):
                group = row['family']
            elif predict(x, y, cw, op == 'fyl2xp1', extra=False)[0] != expected:
                group = 'first-bit'
            elif predict(x, y, cw, op == 'fyl2xp1', drop=True)[0] != expected:
                group = 'carry'
            elif row['family'] == 'underflow':
                group = 'underflow'
            elif row['exponent'] in (-3, -15):
                group = 'limit'
            else:
                group = 'interior'
            key = (group, op, row['pc'], cw >> 10 & 3,
                   row['exponent'] if group == 'limit' else row['tag'],
                   (row['x'] if row['exponent'] == -2 and group in ('limit', 'neighbor') else ''),
                   row['flags'], bool(row['events']))
            buckets[key].append(row)
        prior = json.loads(ARCHIVE.read_bytes())['evidence']['coefficient_cells']
        path = Path(prior['path'])
        assert digest(path) == prior['sha256']
        records = json.loads(path.read_bytes())
        for subject in records['results']:
            if subject['pc'] != 3:
                continue
            x = int(subject['x'], 16)
            for row in records['observations']:
                if row['x'] == subject['x']:
                    cw = int(row['control'], 16)
                    assert cw >> 8 & 3 == 3 and cw & 32
                    key = ('original-pc64', row['x'], cw >> 10 & 3)
                    buckets[key].append(dict(row, pc=3, exponent=exponent_of(abs(decode_extended(x))),
                                             opcode_le='D9F9', events=[]))
    elif args.offset:
        from check_log_offset_boundary import load_capture, OPCODES
        for row in load_capture(args.reference):
            cw = int(row['control'], 16)
            row['pc'] = cw >> 8 & 3
            row['opcode_le'] = f"{OPCODES[row['operation']]:04X}"
            # Keep both PM settings even when IEM suppresses the event.
            if row['family'] == 'old-guard':
                key = (row['family'], cw)
            else:
                key = (row['family'], row['pc'], cw >> 10 & 3, row['tag'], row['flags'],
                       cw >> 4 & 1, bool(row['events']), row['c1'])
            buckets[key].append(row)
    elif args.boundary:
        from check_log_tiny_boundary import load_capture
        for row in load_capture(args.reference):
            cw = int(row['control'], 16)
            pc, rc = cw >> 8 & 3, cw >> 10 & 3
            row['exponent'] = (int(row['x'], 16) >> 64 & 32767) - 16383
            row['pc'] = pc
            if row['family'] == 'promotion':
                key = ('promotion', pc, rc, row['tag'], row['flags'], row['c1'])
            else:
                key = ('range', pc, rc, row['tag'], row['flags'], cw >> 4 & 1,
                       bool(row['events']), row['c1'])
            buckets[key].append(row)
    else:
        for row in verify_capture(args.reference):
            exponent, pc, rc = (row[k] for k in ('exponent', 'pc', 'rc'))
            cw = int(row['control'], 16)
            x_sign = int(row['x'], 16) >> 79
            if cw & 32 and exponent in (-79, -128, -129, -1024, -16382):
                buckets[('frontier', exponent, pc, rc, x_sign)].append(row)
            elif not cw & 32 and exponent in (-79, -16382):
                buckets[('precision-exception', exponent, pc, rc, cw >> 7 & 1)].append(row)

    rng = Random(0x8087F360)
    selected, existing = [], []
    for key, candidates in sorted(buckets.items()):
        row = rng.choice(candidates)
        stack, cw = [row['x'], row['y']], row['control']
        recipe = dict(family=key[0], precision={0: 24, 2: 53, 3: 64}[row['pc']],
                      x_exponent=row['exponent'], opcode_le=row.get('opcode_le', 'D9F9'),
                      stack80=stack, cw=cw,
                      prior_c1=None, source_tags=None, diagnostic_only=False,
                      expected_software80=row['result'],
                      expected_software_status_defined=f"{int(row['sw'], 16) & 0x3a3f:04X}",
                      expected_software_tag=row['tag'], expected_software_events=row['events'])
        if args.offset or args.factors:
            recipe['offset_exponent'] = recipe.pop('x_exponent')
        reference = previous.get((recipe['opcode_le'], tuple(stack), cw))
        if reference:
            existing.append(dict(previous=reference, **recipe))
        else:
            selected.append(dict(id=f'{prefix}-{len(selected) + 1:03d}', **recipe, native_result=None))
    assert len(buckets) == len(selected) + len(existing)
    if not (args.boundary or args.offset or args.factors or args.normalization or args.overflow):
        assert len(buckets) == 168
    assert len({(r['opcode_le'], tuple(r['stack80']), r['cw']) for r in selected}) == len(selected)
    report = dict(schema=schema,
                  capture_pending=True, added_to_dos_package=False, existing_campaign_id=manifest['suite_id'],
                  existing_manifest_sha256=digest(manifest_path), software_reference='E8087 1.3',
                  reference_sha256=capture_sha, status_mask_hex='3A3F',
                  existing_recipes=existing, rows=selected)
    if args.overflow:
        report['wide_capture_sha256'] = archive['overflow-wide-v2/result.json']['sha256']
    if args.factors:
        report['cell_capture_sha256'] = prior['sha256']
    with args.output.open('x', encoding='ascii', newline='\n') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(f'{len(selected)} new recipes, {len(existing)} already scheduled, {digest(args.output)}')


if __name__ == '__main__':
    main()
