# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve native logarithm and FPTAN comparisons for the next PCS 86 run."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from check_fptan_software_profile_rtl import load_boundary_capture

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / 'evidence'
OPCODES = {'fyl2x': 'D9F1', 'fyl2xp1': 'D9F9'}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def recipe_key(row):
    return (row['opcode_le'], tuple(row['stack80']), row['cw'],
            row.get('initial_sw'), tuple(row.get('source_tags') or ()))


def log_witnesses(path):
    report = read(path)
    if report['schema'] != 'palim8087-log-special-matrix-v1' or report['native_capture']:
        raise ValueError('expected a logarithm scout capture from E8087')
    requests = report['results']
    if not requests or report['failures'] or not all(row['precondition_exact'] for row in requests):
        raise ValueError('incomplete logarithm scout capture')
    for row in requests:
        cw = int(row['control'], 16)
        x, y = row['x'], row['y']
        if (cw & 0x3f) != 0x3f and (int(x[0], 16) | int(y[0], 16)) & 8 and not row['events']:
            continue
        yield dict(family=row['operation']+'/'+row['x_format']+'/'+row['y_format'],
                   opcode_le=OPCODES[row['operation']], stack80=[x, y], cw=row['control'],
                   setup='FRSTOR raw context', initial_sw='3200', prior_c1=1,
                   source_tags=[row['x_tag'], row['y_tag']], diagnostic_only=True,
                   software=dict(st0=row['result'], st1=row['st1'], sw=row['sw'], tag=row['tag'],
                                 handler_events=row['events']))


def tangent_witnesses(path):
    rows = load_boundary_capture(path)
    for row in rows:
        exponent = 16383 - (int(row['angle'][:4], 16) & 0x7fff)
        if row['cw'] != '03FF':
            continue
        if row['family'] == 'scale' and exponent not in (16, 17, 62, 63, 64, 65):
            continue
        yield dict(family='fptan/'+row['family'], opcode_le='D9F2',
                   stack80=[row['angle']], cw=row['cw'], diagnostic_only=False,
                   software=dict(st0=row['x'], st1=row['y'], sw=row['sw'], tag=row['tag'],
                                 handler_events=row['handler_events']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ('log', 'fptan', 'output'):
        parser.add_argument('--'+argument, type=Path, required=True)
    args = parser.parse_args()
    prior = read(EVIDENCE / 'fyl2x-overflow-20261213.json')['evidence']['special-scout/result.json']
    if digest(args.log) != prior['sha256']:
        raise ValueError('logarithm scout differs from the archived capture')
    package = read(EVIDENCE / 'pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export']) / 'manifest.json'
    if digest(manifest_path) != package['archives']['manifest.json']:
        raise ValueError('current DOS campaign differs from its receipt')
    manifest = read(manifest_path)
    prepared = {}
    for module in manifest['modules']:
        for row in module.get('cases', []):
            if row.get('compiled_code_le') in (*OPCODES.values(), 'D9F2'):
                key = recipe_key(dict(row, opcode_le=row['compiled_code_le']))
                prepared[key] = [module['tag'], row['id']]
    known, new, seen = [], [], set()
    for prefix, witnesses in (('LSP', log_witnesses(args.log)), ('FTB', tangent_witnesses(args.fptan))):
        index = 0
        for row in witnesses:
            key = recipe_key(row)
            if key in seen:
                raise ValueError(f'duplicate recipe {key}')
            seen.add(key)
            if key in prepared:
                known.append(dict(row, existing_recipe=prepared[key]))
            else:
                index += 1
                new.append(dict(row, id=f'{prefix}-{index:03d}', native_result=None))
    counts = dict(Counter(row['opcode_le'] for row in new))
    report = dict(schema='palim8087-transcendental-boundaries-physical-plan-v1',
                  capture_pending=True, added_to_dos_package=False,
                  existing_campaign_id=manifest['suite_id'], existing_manifest_sha256=digest(manifest_path),
                  software_reference='E8087 1.3', counts=counts, existing_recipes=known, rows=new,
                  source_sha256={'log': digest(args.log), 'fptan': digest(args.fptan),
                                 'planner_git_lf': sha256(Path(__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest()})
    with args.output.open('x', encoding='ascii', newline='\n') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')
    print(f'{len(new)} new / {len(known)} already in DOS, {counts}', flush=True)


if __name__ == '__main__':
    main()
