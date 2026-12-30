# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare internal log rounding for exactly equivalent FYL2X and FYL2XP1 inputs."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from random import Random

from binary_transcendental_reference import log2_bounds
from build_storage import is_build_output
from check_e8087_revision_controls import hybrid_reference
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_binary_transcendentals import SOURCE_FILES, normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_fyl2xp1_unit_factor import magnitude_rc, possible_coefficient
from tangent_seed_reference import encode

J = 1 << 63


def argument_pairs():
    # The offset is obtained by exact subtraction from the full 80-bit word.
    for binade, sizes in ((0,(1,2,3,17,2049,1<<42,1<<50,J//19,J//7,J//4)),
                          (-1,(1,2,3,17,2049,1<<42,1<<50,J//19,J//4,J//2))):
        for size in sizes:
            x = normal(0, size) if binade == 0 else normal(-1, J-size)
            offset = decode_extended(x) - 1
            magnitude = abs(offset)
            exponent = exponent_of(magnitude)
            mantissa = magnitude * 2**(63-exponent)
            assert mantissa.denominator == 1
            x1 = normal(exponent, int(mantissa)-J, int(offset < 0))
            assert decode_extended(x1) == offset and (1-magnitude)**2 > Fraction(1,2)
            yield x,x1


def plan():
    rng = Random(0x8087_10B1)
    for x,x1 in argument_pairs():
        v = decode_extended(x)
        lower, upper = log2_bounds(v)
        c,d = sorted((abs(lower),abs(upper)))
        nominal = (c+d)/2
        for pc,rc in product((0,2,3),range(4)):
            bits = {0:24,2:53,3:64}[pc]
            seed = rng.randrange(J+J//8,2*J-J//8)
            quantum = Fraction(2) ** (exponent_of(nominal*seed) - (bits-1))
            cell = (nominal*seed // quantum + (Fraction(1,2) if rc==0 else 0))*quantum
            edge = int(cell/nominal)
            assert J <= edge < 2 * J
            choices = [(J, 0, 0), (edge, 0, 1), (edge+1,-19,0)]
            for family, (sig, ey, sy) in enumerate(choices):
                y=normal(ey,sig-J,sy)
                direction=magnitude_rc(int((v<1) != bool(sy)),rc)
                scale=abs(decode_extended(y))
                word=encode(c*scale,pc,direction)
                assert word==encode(d*scale,pc,direction)
                word |= int((v<1) != bool(sy)) << 79
                yield dict(x=f'{x:020X}', offset_x=f'{x1:020X}', y=f'{y:020X}', pc=pc, rc=rc,
                           y_family=family, control=f'{0xff | pc << 8 | rc << 10:04X}',
                           mathematical=f'{word:020X}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    files=(*SOURCE_FILES, 'tools/probe_log_equivalent_inputs.py', 'tools/check_e8087_revision_controls.py',
           'tools/probe_fyl2xp1_unit_factor.py')
    hashes=source_hashes(files)
    frozen=canonical_json(list(plan()))
    out.mkdir(parents=True)
    (out/'plan.json').write_bytes(frozen)
    intake=json.loads((ROOT/'private/e8087/intake.json').read_bytes())
    refs={'1.3':load_reference(start=0x60280,segment_gap=112),
          '1.1':hybrid_reference(intake,0x60300,64)}
    results=[]
    groups={}
    cells={}
    for index,row in enumerate(json.loads(frozen),1):
        for version,ref in refs.items():
            # Alternate runtime on every third position to keep the older
            # revision as an independent check without duplicating the matrix.
            if version=='1.1' and row['y_family']!=0:
                continue
            observations={}
            for operation,x in (('fyl2x',row['x']),('fyl2xp1',row['offset_x'])):
                obs=observe(ref,dict(row,operation=operation,x=x))
                observations[operation]=obs
                word=int(obs['result'],16)
                assert int(obs['sw'],16)&0x383f==0x3820 and obs['tag']=='3FFF'
                # The 1.1 hybrid can return a word outside the requested
                # precision lattice. Compare its two operations directly.
                if version=='1.3':
                    key=version,operation,x,row['pc']
                    lo,hi=possible_coefficient(word,abs(decode_extended(int(row['y'],16))),
                                               row['pc'],magnitude_rc(word>>79,row['rc']))
                    if key in cells:
                        prev_a,prev_b=cells[key]
                        lo,hi=max(lo,prev_a),min(hi,prev_b)
                    cells[key]=lo,hi
            stats=groups.setdefault(f"{version}/pc{row['pc']}",Counter())
            stats['pairs']+=1
            stats['same_word']+=observations['fyl2x']['result']==observations['fyl2xp1']['result']
            stats['same_status']+=observations['fyl2x']['sw']==observations['fyl2xp1']['sw']
            for operation,obs in observations.items():
                stats[operation+'_matches_math']+=obs['result']==row['mathematical']
            results.append(dict(row, revision=version, observations=observations))
        if index%192==0:
            print(index,flush=True)
    for (version,operation,x,pc),(lo,hi) in cells.items():
        stats=groups[f'{version}/pc{pc}']
        stats[operation+'_arg_coefficients']+=1
        stats[operation+'_incompatible_coefficients']+=lo>hi
    assert source_hashes(files)==hashes and (out/'plan.json').read_bytes()==frozen
    report=dict(schema='palim8087-log-equivalent-inputs-v1',native_capture=False,groups=groups,
                sources_sha256=hashes, plan_sha256=sha256(frozen).hexdigest(),
                linked_image_sha256={v:r[1]['derived_image_sha256'] for v,r in refs.items()},
                intervals=[dict(revision=v,operation=o,x=x,pc=pc,low=str(a),high=str(b))
                           for (v,o,x,pc),(a,b) in sorted(cells.items())],
                results=results)
    (out/'result.json').write_bytes(canonical_json(report)+b'\n')
    print(len(results),groups,flush=True)


if __name__=='__main__':
    main()
