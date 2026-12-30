# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent E8087 observations at the first FPATAN vectoring rotation."""
import argparse
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

J = 1 << 63
SEED = 0x8087F315


def plan(seed=SEED):
    rng = Random(seed)
    pairs = {}
    for _ in range(512):
        a = rng.randrange(J, 2*J)
        b = rng.randrange(a, 2*J)
        pairs[a, b] = 'random'
    for a in (J, J+1, 5*J//4, 3*J//2, 7*J//4, 2*J-1):
        for distance in (0, 1, 2, 3, 4, 7, 8, 15, 16, 31, 32, 63, 64, 127, 255, 1023):
            if a+distance < 2*J:
                pairs[a, a+distance] = 'equality-neighbor'
        for e in range(10, 63):
            for distance in ((1<<e)-1, 1<<e, (1<<e)+1):
                if a+distance < 2*J:
                    pairs[a, a+distance] = 'residual-scale'
    # X + Y/2^15 crosses the significand normalization boundary.
    for b in (2*J-1, 2*J-2, 2*J-(1<<26)):
        a0 = 2*J-(b>>30)
        for distance in range(-8, 9):
            a = a0+distance
            if J <= a <= b:
                pairs[a, b] = 'x-normalization'
    # Probe final angle normalization and the rotations' carry near b=a.
    for a in (J, 5*J//4, 3*J//2, 7*J//4):
        b0 = a+(a//(3*(1<<30)))
        for distance in range(-24, 25):
            b = b0+distance
            if a <= b < 2*J:
                pairs[a,b] = 'angle-normalization'
    for i, ((a,b), family) in enumerate(sorted(pairs.items())):
        anchor = rng.choice((15-16382, 16383, 0, rng.randrange(-15000, 15001)))
        x,y = normal(anchor,a-J), normal(anchor-15,b-J)
        for rc in (range(4) if i%37==0 else (i%4,)):
            yield dict(operation='fpatan',x=f'{x:020X}',y=f'{y:020X}',gap=15,
                       pc=3,rc=rc,control=f'{0x3ff|rc<<10:04X}',family=family)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seed',type=lambda s:int(s,0),default=SEED)
    args = p.parse_args()
    out = args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new output below build required')
    sources = (*SOURCE_FILES, 'tools/probe_fpatan_pc64_first_rotation.py')
    hashes = source_hashes(sources)
    rows = list(plan(args.seed))
    out.mkdir(parents=True)
    frozen = canonical_json(rows)
    (out/'plan.json').write_bytes(frozen)
    ref = load_reference(start=0x71400,segment_gap=256)
    counts, results = Counter(), []
    for i,row in enumerate(rows,1):
        obs = observe(ref,row)
        assert obs['tag']=='3FFF' and int(obs['sw'],16)&0x3a3f==0x3820, (row,obs)
        counts[row['family']]+=1
        results.append(dict(row,**obs))
        if i%512==0: print(f'{i}/{len(rows)}',flush=True)
    assert source_hashes(sources)==hashes and (out/'plan.json').read_bytes()==frozen
    report = dict(schema='palim8087-fpatan-pc64-first-rotation-observations-v1',native_capture=False,
                  sources_sha256=hashes,seed=args.seed,plan_sha256=sha256(frozen).hexdigest(),
                  linked_image_sha256=ref[1]['derived_image_sha256'],counts=counts,results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),dict(counts),flush=True)


if __name__=='__main__':
    main()
