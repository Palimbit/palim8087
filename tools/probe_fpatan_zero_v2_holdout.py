# SPDX-License-Identifier: GPL-3.0-or-later
"""Freeze a second independent zero-operand holdout; replay both earlier captures."""
import argparse, json
from collections import Counter
from itertools import product
from random import Random
from pathlib import Path
from hashlib import sha256
from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from fpatan_zero_v2_reference import J, evaluate


def plan():
    rng = Random(0x8087F354)
    for b, pc, rc, sign in product((4, 9, 14, 15, 16, 21, 30, 45, 62, 63, 64, 65, 66, 128, 16380, 16381, 16382, 32764), (0, 2, 3), range(4), range(2)):
        x = normal(b-16383, rng.randrange(J))
        y = sign << 79
        v, flags, tag, c1 = evaluate(x, y)
        yield dict(operation='fpatan', x=f'{x:020X}', y=f'{y:020X}', pc=pc, rc=rc, sign_zero=sign, x_bias=b, control=f'{0xff|pc<<8|rc<<10:04X}', predicted=f'{v:020X}', flags=flags, tag_expected=tag, c1=c1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scout', type=Path, required=True)
    p.add_argument('--holdout', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    out = a.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        p.error('new build output required')
    hashes = source_hashes((*SOURCE_FILES, 'tools/probe_fpatan_zero_v2_holdout.py', 'verification/fpatan_zero_v2_reference.py', 'verification/fpatan_reduced_short_reference.py'))
    rows = list(plan())
    frozen = canonical_json(rows)
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x73e00, segment_gap=256)
    counts, results, failures = Counter(), [], []

    def check(r, obs, scope):
        v, flags, tag, c1 = evaluate(int(r['x'],16), int(r['y'],16))
        good = obs['result'] == f'{v:020X}' and obs['tag'] == tag and int(obs['sw'],16)&0x3a3f == 0x3800|flags|c1<<9
        counts[scope] += 1
        counts[scope+'-match'] += good
        if not good:
            failures.append(dict(r, **obs, model=f'{v:020X}'))

    captures = {}
    for name, src in [('scout', a.scout), ('holdout', a.holdout)]:
        raw = src.read_bytes()
        captures[name] = sha256(raw).hexdigest()
        for r in json.loads(raw)['results']:
            check(r, r, name)
    for r in rows:
        obs = observe(ref, r)
        check(r, obs, 'fresh')
        results.append(dict(r, **obs))
    assert source_hashes(tuple(hashes)) == hashes and (out/'plan.json').read_bytes() == frozen
    report = dict(schema='palim8087-fpatan-zero-v2-holdout-v1', passed=not failures, native_capture=False, rtl_enabled=False, source_sha256=hashes, captures=captures, plan_sha256=sha256(frozen).hexdigest(), linked_image_sha256=ref[1]['derived_image_sha256'], counts=counts, results=results, failures=failures)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(counts, 'failures', len(failures), flush=True)
    if failures:
        raise SystemExit(1)

if __name__ == '__main__':
    main()
