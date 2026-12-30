# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve raw FSCALE and FPREM context witnesses for one PCS 86 collection."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from scale_denormal_finite_reference import evaluate
from scale_nan_remainder_c2_reference import image

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def campaign_cases(manifest):
    for module in manifest['modules']:
        for row in module.get('cases', []):
            code = row.get('compiled_code_le', '').upper()
            memory = row.get('memory_le', '').upper()
            if code.startswith('DD26') and len(memory) == 188 and row.get('capture', 0) >= 94:
                for op in ('D9FD', 'D9F8'):
                    if code[8:].startswith(('9B'+op, op)):
                        yield (op, memory), [module['tag'], row['id']]


def select(results):
    groups = {}
    for row in results:
        if row['family'] != 'D-ST0-finite':
            yield row
            continue
        a, cw = int(row['a'], 16), int(row['cw'], 16)
        key = (a >> 79, row['b'], (cw >> 1) & 1)
        groups.setdefault(key, []).append(row)
    for i, rows in enumerate(groups.values()):
        # Pick across both PC/RC and denormal magnitudes while keeping
        # a masked and unmasked witness for every factor/sign group.
        yield rows[i % len(rows)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    capture = read(args.capture)
    assert capture['schema']=='palim8087-fscale-denormal-finite-software-v1'
    assert capture['passed'] and not capture['native_capture']
    package = read(ROOT/'evidence/pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest = read(manifest_path)
    prepared = dict(campaign_cases(manifest))
    counts = Counter()
    seen, new, existing = set(), [], []
    for row in select(capture['results']):
        a, b, cw = (int(row[k], 16) for k in ('a', 'b', 'cw'))
        memory = image(a, b, *row['tags'], row['top'], cw, row['cc'], 0).hex().upper()
        opcode = f'D9{row["operation"]:02X}'
        key = opcode, memory
        if key in seen:
            continue
        seen.add(key)
        diagnostic = opcode != 'D9FD' or evaluate(a, b, *row['tags'], cw)[3] == 1
        recipe = dict(family=row['family'], opcode_le=opcode, memory_le=memory,
                      cw=row['cw'], top=row['top'], tags=row['tags'], prior_cc=row['cc'],
                      stack80=[row['a'], row['b']], capture_bytes=94,
                      diagnostic_only=diagnostic, software=row['observed'])
        if key in prepared:
            existing.append(dict(recipe, existing_recipe=prepared[key]))
        else:
            new.append(dict(recipe, id=f'SDF-{len(new)+1:03d}', native_result=None))
            counts[row['family']] += 1
    result = dict(schema='palim8087-fscale-denormal-finite-physical-plan-v1',
                  capture_pending=True, added_to_dos_package=False, existing_campaign_id=manifest['suite_id'],
                  existing_manifest_sha256=digest(manifest_path), software_reference='E8087 1.3',
                  capture_sha256=digest(args.capture), existing_recipes=existing, counts=counts, rows=new,
                  sequence='Load the full image with FRSTOR, WAIT for that quiet context, issue target, '
                           'then FNSAVE to a separate buffer without WAIT between target and FNSAVE. '
                           'Before capturing the target, qualify a matched FRSTOR/FNSAVE control. '
                           'A native harness must synchronize command acceptance with isolated numeric interrupts; '
                           'these recipes reserve the raw inputs and do not qualify a DOS runner.',
                  status_for_comparison='FSCALE exception bits 5:0, TOS and full tag/data. CC raw snapshot only. '
                                        'FPREM captures raw status, including C2, for diagnosis.')
    with args.output.open('x', encoding='ascii', newline='\n') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')
    print(len(new), 'new;', len(existing), 'existing;', dict(counts), flush=True)


if __name__ == '__main__':
    main()
