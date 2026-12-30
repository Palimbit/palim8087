# SPDX-License-Identifier: GPL-3.0-or-later
"""Reserve minimum-exponent F2XM1 comparisons for the next PCS 86 collection."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT/'evidence'
GROUPS = {'new-word': 3, 'new-c1': 3, 'diagnostic': 1}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def campaign_cases(manifest):
    for module in manifest['modules']:
        for row in module.get('cases', []):
            if (row.get('capture') != 2 or len(row.get('stack80', [])) != 1
                    or row['code'] != ['d926', '@mem_in+0', '9b', 'dd3e', '@mem_out+0', '9b', 'd9 f0']):
                continue
            env = bytes.fromhex(row['memory_le'])
            if len(env) != 14:
                continue
            cw, sw, tags = (int.from_bytes(env[i:i+2], 'little') for i in (0, 2, 4))
            if cw != int(row['cw'], 16) or sw & ~0x200 != 0x3800 or tags != 0x3fff:
                continue
            key = row['stack80'][0], row['cw'], sw >> 9 & 1
            yield key, [module['tag'], row['id']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--capture', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    report = read(args.capture)
    assert report['schema']=='palim8087-f2xm1-endpoint-v1' and report['passed'] and not report['native_capture']
    package = read(EVIDENCE/'pcs86-transcendental-precision-dos-20261119.json')
    manifest_path = Path(package['export'])/'manifest.json'
    assert digest(manifest_path)==package['archives']['manifest.json']
    manifest = read(manifest_path)
    prepared = dict(campaign_cases(manifest))
    buckets = defaultdict(list)
    for row in report['results']:
        if row['group'] in GROUPS:
            buckets[row['pc'], row['rc'], row['group']].append(row)
    new, existing = [], []
    counts = Counter()
    for (pc, rc, group), rows in sorted(buckets.items()):
        for row in sorted(rows, key=lambda row: row['raw'])[:GROUPS[group]]:
            for initial_c1 in range(2):
                key = row['raw'], row['cw'], initial_c1
                recipe = dict(family=group, precision={0:24,2:53,3:64}[pc], rc=rc,
                              stack80=[row['raw']], opcode_le='D9F0', cw=row['cw'], prior_c1=initial_c1,
                              setup='Load the normal operand, seed C1 with FLDENV and capture before and after',
                              diagnostic_only=group=='diagnostic', software=row['observed'],
                              both_divisors_word=row['candidate'], both_divisors_c1=row['candidate_c1'])
                if key in prepared:
                    existing.append(dict(recipe, existing_recipe=prepared[key]))
                else:
                    new.append(dict(recipe, id=f'FBE-{len(new)+1:03d}', native_result=None))
                    counts[group] += 1
    assert len({(row['stack80'][0], row['cw'], row['prior_c1']) for row in new})==len(new)
    result = dict(schema='palim8087-f2xm1-endpoint-physical-plan-v1', capture_pending=True,
                  added_to_dos_package=False, existing_campaign_id=manifest['suite_id'],
                  existing_manifest_sha256=digest(manifest_path), software_reference='E8087 1.3',
                  capture_sha256=digest(args.capture), existing_recipes=existing, rows=new, counts=counts)
    with args.output.open('x',encoding='ascii',newline='\n') as stream:
        json.dump(result,stream,indent=2)
        stream.write('\n')
    print(f'{len(new)} new, {len(existing)} existing, {dict(counts)}', flush=True)


if __name__ == '__main__':
    main()
