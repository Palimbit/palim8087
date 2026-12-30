# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture masked F2XM1 PC24/PC53 nearest around ties and format transitions."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from f2xm1_reference import PRECISIONS
from f2xm1_masked_underflow_reference import INTEGER_BIT, software_bounds
from f2xm1_nearest_underflow_reference import MATH_SPAN, NORMAL_PRODUCT, limits, mathematical_bounds
from f2xm1_tiny_interval_reference import LOWER, UPPER


def ceiling(numerator, denominator):
    return -(-numerator // denominator)


def plan(previous):
    rng = Random(0x8087_F2D7)
    first, last = INTEGER_BIT, ceiling(NORMAL_PRODUCT, UPPER) - 1
    for pc in (0, 2):
        quantum = 1 << (136 - PRECISIONS[pc])
        grid = range(ceiling((first+8) * UPPER, quantum), (last-8) * LOWER // quantum)
        samples = {}
        while len(samples) < 384:
            word = rng.randrange(first, last)
            if word not in previous:
                samples[word] = 'interior'
        for unit in rng.sample(grid, 160):
            edge = unit * quantum
            # Include the exact half, the end of the double-rounding
            # interval, and the wrap to the next integer significand.
            for threshold, family in ((edge+quantum//2,'midpoint'),
                                      (edge+5*quantum//8,'eighth-grid'),
                                      (edge+quantum,'grid-wrap')):
                for coefficient in (LOWER, UPPER, UPPER+1):
                    center = ceiling(threshold, coefficient)
                    for word in range(center-2, center+3):
                        if first <= word <= last and word not in previous:
                            samples[word] = family
        for threshold in (NORMAL_PRODUCT-quantum//2, NORMAL_PRODUCT):
            for coefficient in (LOWER, UPPER, UPPER+1):
                center = ceiling(threshold, coefficient)
                for word in range(center-16, center+17):
                    if first <= word <= last and word not in previous:
                        samples[word] = 'minimum-normal'
        for index,(fraction,family) in enumerate(sorted(samples.items())):
            pm,iem = index&1,(index>>1)&1
            cw = 0x5f | (pc << 8) | (pm << 5) | (iem << 7)
            raw = (1 << 64) | fraction
            lower,upper = limits(raw,pc)
            klass = ('normal-boundary' if upper>=INTEGER_BIT else
                     'rounding-order-or-interval' if lower!=upper else 'agreement')
            yield dict(raw=f'{raw:020X}',cw=f'{cw:04X}',pc=pc,rc=0,pm=pm,iem=iem,
                       kind=family,classification=klass,repeat=index%83==0)


def verify(reference,row):
    raw,pc = int(row['raw'],16),row['pc']
    observed = capture(reference,row)
    word = int(observed['result'],16)
    assert observed['tag']=='BFFF' and (int(observed['sw'],16)&0x383f)==0x3830
    assert observed['events']==([] if row['pm'] or row['iem'] else ['f2xm1'])
    software_low,software_high = software_bounds(raw,pc,0)
    assert software_low <= word <= software_high
    earliest,latest = limits(raw,pc)
    exact_low,exact_high = mathematical_bounds(raw,pc)
    assert earliest <= exact_low <= exact_high <= latest
    admitted = row['classification']=='agreement'
    if admitted:
        assert 0 < earliest == word == exact_low == exact_high == latest < INTEGER_BIT
    if row['repeat']:
        assert capture(reference,row,True)==observed
    return dict(row,**observed, flags=48, admitted=admitted,
        earliest=f'{earliest:020X}', latest=f'{latest:020X}',
        mathematical_lower=f'{exact_low:020X}', mathematical_upper=f'{exact_high:020X}',
        software_lower=f'{software_low:020X}', software_upper=f'{software_high:020X}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--previous',type=Path,nargs='+',required=True)
    cli.add_argument('--output',type=Path,required=True)
    args = cli.parse_args()
    target = args.output.resolve()
    if not is_build_output(target,ROOT) or target.exists():
        cli.error('new output below build required')
    sources = {'tools/probe_f2xm1_nearest_underflow.py','verification/f2xm1_nearest_underflow_reference.py'}
    previous = set()
    digests = {}
    for path in args.previous:
        blob=path.read_bytes()
        data=json.loads(blob)
        assert data['passed'] and not data['native_capture']
        assert source_hashes(data['sources_sha256'])==data['sources_sha256']
        sources.update(data['sources_sha256'])
        previous.update(int(r['raw'],16)&(MATH_SPAN-1) for r in data['results'])
        digests[path.name if len(args.previous)==1 else str(path)]=sha256(blob).hexdigest()
    hashes = source_hashes(sources)
    frozen = canonical_json(list(plan(previous)))
    target.mkdir(parents=True)
    (target/'plan.json').write_bytes(frozen)
    reference = load_reference()
    results = [verify(reference,row) for row in json.loads(frozen)]
    counts = {}
    for pc in (0,2):
        rows = [r for r in results if r['pc']==pc]
        classified = Counter(r['classification'] for r in rows)
        assert set(classified)=={'agreement','normal-boundary','rounding-order-or-interval'}
        counts[str(pc)] = dict(observed=len(rows),by_class=dict(classified),
            repeats=sum(r['repeat'] for r in rows),by_input_family=dict(Counter(r['kind'] for r in rows)))
    assert source_hashes(sources)==hashes and (target/'plan.json').read_bytes()==frozen
    out = dict(schema='palim8087-f2xm1-nearest-underflow-v1',passed=True,native_capture=False,
        plan_sha256=sha256(frozen).hexdigest(),sources_sha256=hashes,previous_sha256=digests,
        linked_image_sha256=reference[1]['derived_image_sha256'],counts=counts,results=results)
    (target/'result.json').write_text(json.dumps(out,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(counts))


if __name__=='__main__':
    main()
