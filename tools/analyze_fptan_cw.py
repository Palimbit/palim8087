# SPDX-License-Identifier: GPL-3.0-or-later
"""Plan or compare prepared FPTAN PC/RC observations without a numeric oracle."""
import argparse
from collections import defaultdict
import hashlib
from itertools import combinations
import json
from pathlib import Path

from analyze_8087_suite import analyze_directory


PC_RC_MASK = 0x0F00
PI4_LOWER80 = 0x3FFEC90FDAA22168C234


def groups(manifest):
    if manifest.get('schema') != 'palim8087-suite-v1':
        raise ValueError('wrong manifest schema')
    result = defaultdict(lambda: defaultdict(list))
    seen = set()
    for module in manifest['modules']:
        for case in module.get('cases', []):
            identity = module['tag'], case['id']
            if identity in seen:
                raise ValueError('duplicate manifest identity')
            seen.add(identity)
            cw = int(case['cw'], 16)
            if (case.get('compiled_code_le') != 'D9F2' or case['code'] != ['d9 f2']
                    or len(case['stack80']) != 1 or case['timing']
                    or cw & 63 != 63 or (cw >> 8) & 3 == 1):
                continue
            raw = int(case['stack80'][0], 16)
            # Normal positive inputs strictly below mathematical pi/4. This
            # admits tiny inputs too; it does not depend on our RTL frontend.
            if not (0 < raw <= PI4_LOWER80 and (raw >> 64) & 0x7FFF
                    and (raw >> 63) & 1):
                continue
            key = raw, cw & ~PC_RC_MASK, case['memory_le'], case['capture']
            result[key][cw].append(dict(module=module['tag'], id=case['id'],
                crc16=case['crc16'], name=case['name'], cw=case['cw']))
    return result


def snapshot(row, cw):
    """Only consume successful, coherent snapshots with both results present."""
    if row['status'] != '00':
        return None, 'runner-timeout-or-recovery-failure'
    if int(row['cw'], 16) != cw:
        raise ValueError('row CW differs from selected case')
    env, save = bytes.fromhex(row['env_le']), bytes.fromhex(row['save_le'])
    if len(env) != 14 or len(save) != 94:
        raise ValueError('invalid environment/save length')
    word = lambda data, offset: int.from_bytes(data[offset:offset + 2], 'little')
    if any((word(data, 0) ^ cw) & PC_RC_MASK for data in [env, save]):
        return None, 'captured-PC-RC-differs-from-request'
    sw, tags = word(env, 2), word(env, 4)
    # Ignore undefined condition codes, busy/interrupt state and pointer bytes.
    if (sw ^ word(save, 2)) & 0x383F or tags != word(save, 4):
        return None, 'environment-save-disagreement'
    top = (sw >> 11) & 7
    if top != 6:  # FINIT, one input push, then the FPTAN output push.
        return None, 'unexpected-stack-top'
    logical_tags = tuple((tags >> (2 * ((top + i) & 7))) & 3 for i in range(2))
    if 3 in logical_tags:
        return None, 'missing-result-tag'
    values = tuple(f'{int.from_bytes(save[14+10*i:24+10*i], "little"):020X}'
                   for i in range(2))
    return (values, sw & 63, logical_tags), None


def study(manifest, collection=None):
    inventory = groups(manifest)
    rows = {}
    if collection is not None:
        if collection['suite_id'] != manifest['suite_id']:
            raise ValueError('collection suite differs from manifest')
        for module in collection['modules']:
            for row in module.get('raw_results', []):
                identity = module['tag'], row['case']
                if identity in rows:
                    raise ValueError('duplicate observation')
                rows[identity] = row
    reports = []
    counts = defaultdict(int)
    for (raw, base, memory, capture), cells in sorted(inventory.items()):
        observations = {}
        for cw, cases in sorted(cells.items()):
            values, issues = [], []
            for case in cases:
                row = rows.get((case['module'], case['id']))
                if row is None:
                    issues.append('no-observation')
                    continue
                if row['crc16'] != case['crc16']:
                    raise ValueError('observation input CRC differs from manifest')
                value, issue = snapshot(row, cw)
                if issue:
                    issues.append(issue)
                else:
                    values.append(value)
            unstable = len(set(values)) > 1
            state = ('unstable' if unstable else 'unavailable' if issues else 'available')
            observations[cw] = dict(state=state, value=values[0] if values and not unstable and not issues else None,
                issues=sorted(set(issues)), cases=cases)
            counts['same_CW_repeat_groups'] += len(cases) > 1
        comparisons = []
        for left, right in combinations(sorted(cells), 2):
            pc_same = (left & 0x300) == (right & 0x300)
            rc_same = (left & 0xC00) == (right & 0xC00)
            if not pc_same and not rc_same:
                continue  # Change exactly one control field at a time.
            axis = 'RC' if pc_same else 'PC'
            a, b = observations[left], observations[right]
            counts[axis + '_comparisons'] += 1
            item = dict(axis=axis, left_cw=f'{left:04X}', right_cw=f'{right:04X}', state='unavailable')
            if a['state'] == b['state'] == 'available':
                item.update(state='compared', coordinates_equal=a['value'][0] == b['value'][0],
                    exception_flags_equal=a['value'][1] == b['value'][1],
                    result_tags_equal=a['value'][2] == b['value'][2])
                counts['compared_pairs'] += 1
                counts['coordinate_differences'] += not item['coordinates_equal']
                counts['exception_differences'] += not item['exception_flags_equal']
            comparisons.append(item)
        complete_grid = {(cw >> 8 & 3, cw >> 10 & 3) for cw in cells} == {
            (pc, rc) for pc in [0, 2, 3] for rc in range(4)}
        counts['full_3PC_4RC_groups'] += complete_grid
        reports.append(dict(angle80=f'{raw:020X}',other_CW_bits=f'{base:04X}',
            memory_le=memory,capture=capture,full_3PC_4RC=complete_grid,
            cells={f'{cw:04X}': value for cw, value in observations.items()}, comparisons=comparisons))
    for name in ['PC_comparisons','RC_comparisons','same_CW_repeat_groups',
                 'full_3PC_4RC_groups','compared_pairs','coordinate_differences','exception_differences']:
        counts[name] += 0
    return dict(schema='palim8087-fptan-cw-study-v1',suite_id=manifest['suite_id'],
        mode='observation-comparison' if collection is not None else 'prepared-plan',
        eligible_cases=sum(len(cases) for cells in inventory.values() for cases in cells.values()),
        input_groups=len(inventory),counts=dict(counts),groups=reports,
        hardware_origin_verified=False,original_chip_expected_values=False,numerical_pass=None,
        DOS_campaign_modified=False,
        interpretation='Differences concern this input and control field only. Equality on these cases does not prove PC/RC independence. No RC hypothesis is selected and no silicon fidelity is certified.',
        declared_origin=None if collection is None else collection['declared_origin'],
        raw_log_sha256={} if collection is None else collection['log_sha256'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,required=True)
    parser.add_argument('--collection',type=Path)
    parser.add_argument('--origin')
    parser.add_argument('--allow-incomplete',action='store_true')
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if args.collection and not args.origin:
        parser.error('--origin is required with --collection')
    if args.output.resolve() == args.manifest.resolve() or (args.collection and
            args.output.resolve().is_relative_to(args.collection.resolve())):
        parser.error('output must be outside the raw collection and must not replace the manifest')
    manifest = json.loads(args.manifest.read_text(encoding='utf-8'))
    collection = None if args.collection is None else analyze_directory(
        args.collection, manifest, args.origin, args.allow_incomplete)
    result = study(manifest,collection)
    result['manifest_sha256'] = hashlib.sha256(args.manifest.read_bytes()).hexdigest()
    result['analyzer_git_lf_sha256'] = hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    with args.output.open('x',encoding='utf-8',newline='\n') as out:
        out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k: result[k] for k in ['mode','eligible_cases','input_groups','counts']}))


if __name__ == '__main__':
    main()
