# SPDX-License-Identifier: GPL-3.0-or-later
"""Capture reduced-precision F2XM1 with masked U and truncation."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from probe_f2xm1_minimum_exponent import capture
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from f2xm1_masked_underflow_reference import INTEGER_BIT, software_bounds
from f2xm1_reduced_underflow_reference import admission
from f2xm1_reference import PRECISIONS, ideal, relative_bounds
from f2xm1_tiny_interval_reference import LOWER, UPPER
from f2xm1_tiny_precision_reference import evaluate_minimum

NORMAL_BOUNDARY = -(-(1 << 135) // UPPER)


def plan(previous):
    rng = Random(0x8087_F2D6)
    first = INTEGER_BIT + 1
    last = NORMAL_BOUNDARY - 1
    for pc in (0, 2):
        quantum = 1 << (136 - PRECISIONS[pc])
        shelf = range(-(-(first * UPPER) // quantum), (last * LOWER) // quantum)
        samples = {}
        while len(samples) < 384:
            sig = rng.randrange(first, last)
            if sig not in previous:
                samples[sig] = 'interior'
        bands = set(rng.sample(shelf, 384))
        disagreements = 0
        overlaps = 0
        for _ in range(16384):
            if disagreements >= 8 and overlaps >= 8:
                break
            band = rng.randrange(shelf.start, shelf.stop)
            step = -(-(band * quantum) // UPPER)
            high = (step - 1) * UPPER
            if high % quantum >= quantum - (1 << 64):
                overlaps += 1
                bands.add(band)
            if step * LOWER < band * quantum:
                disagreements += 1
                bands.add(band)
        assert disagreements >= 8 and overlaps >= 8
        for band in bands:
            step = -(-(band * quantum) // UPPER)
            for sig in range(step - 2, step + 3):
                assert first <= sig <= last
                if sig not in previous:
                    samples[sig] = 'quantum-boundary'
        normal_edge = range(NORMAL_BOUNDARY - 128, NORMAL_BOUNDARY)
        samples.update((sig,'normal-boundary') for sig in normal_edge if sig not in previous)
        for index, (sig, kind) in enumerate(sorted(samples.items())):
            raw = (1 << 64) | sig
            pm, iem = index & 1, (index >> 1) & 1
            cw = 0xc5f | (pc << 8) | (pm << 5) | (iem << 7)
            yield dict(raw=f'{raw:020X}', cw=f'{cw:04X}', pc=pc, rc=3, pm=pm, iem=iem,
                       kind=kind, repeat=index%71==0)


def verify(reference, row):
    raw, cw, pc = int(row['raw'],16), int(row['cw'],16), row['pc']
    observed = capture(reference, row)
    word = int(observed['result'],16)
    assert observed['tag']=='BFFF' and (int(observed['sw'],16)&0x383f)==0x3830
    assert observed['events']==([] if row['pm'] or row['iem'] else ['f2xm1'])
    lower, upper = software_bounds(raw, pc, 3)
    assert lower <= word <= upper
    arithmetic_lower, arithmetic_upper, width, _ = relative_bounds(raw)
    # The true ratio (2**x-1)/x lies below the next coefficient unit.
    assert (LOWER << (width-72)) <= arithmetic_lower < arithmetic_upper <= ((UPPER+1) << (width-72))
    mathematical = ideal(raw,3) & (-1 << (64-PRECISIONS[pc]))
    admitted = admission(raw,pc,3)
    if admitted is not None:
        assert word == mathematical == admitted
    if row['repeat']:
        assert capture(reference,row,True) == observed
        companion = dict(row, cw=f'{cw&~16:04X}')
        unmasked = capture(reference,companion)
        predicted,flags,outcome = evaluate_minimum(raw,cw&~16)
        assert outcome=='supported' and flags==48
        assert int(unmasked['result'],16)==predicted and unmasked['tag']=='3FFF'
        from_stored = ((predicted & ((1<<64)-1)) >> 1) & (-1 << (64-PRECISIONS[pc]))
        if admitted is not None:
            assert from_stored == admitted
    return dict(row,**observed, admitted=admitted is not None, flags=48,
                mathematical=f'{mathematical:020X}', software_lower=f'{lower:020X}',
                software_upper=f'{upper:020X}')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--previous',type=Path,nargs='+',required=True)
    cli.add_argument('--output',type=Path,required=True)
    args = cli.parse_args()
    output = args.output.resolve()
    if not is_build_output(output,ROOT) or output.exists():
        cli.error('new output below build required')
    sources = {'tools/probe_f2xm1_reduced_underflow.py','verification/f2xm1_reduced_underflow_reference.py'}
    previous = set()
    digests = {}
    for path in args.previous:
        blob = path.read_bytes()
        data = json.loads(blob)
        assert data['passed'] and not data['native_capture']
        assert source_hashes(data['sources_sha256']) == data['sources_sha256']
        sources.update(data['sources_sha256'])
        previous.update(int(row['raw'],16) & ((1 << 64) - 1) for row in data['results'])
        digests[str(path)]=sha256(blob).hexdigest()
    hashes = source_hashes(sources)
    frozen = canonical_json(list(plan(previous)))
    output.mkdir(parents=True)
    (output/'plan.json').write_bytes(frozen)
    reference = load_reference()
    results = [verify(reference, row) for row in json.loads(frozen)]
    counts = {}
    for pc in (0, 2):
        rows = [row for row in results if row['pc']==pc]
        assert any(row['admitted'] for row in rows) and any(not row['admitted'] for row in rows)
        counts[str(pc)] = dict(observed=len(rows), admitted=sum(row['admitted'] for row in rows),
            outside_guard=sum(not row['admitted'] for row in rows),
            double_observations=sum(row['repeat'] for row in rows),
            by_input_family=dict(Counter(row['kind'] for row in rows)))
    assert source_hashes(sources)==hashes and (output/'plan.json').read_bytes()==frozen
    receipt = dict(schema='palim8087-f2xm1-reduced-underflow-v1',passed=True,native_capture=False,
                   linked_image_sha256=reference[1]['derived_image_sha256'],
                   plan_sha256=sha256(frozen).hexdigest(),previous_sha256=digests,
                   sources_sha256=hashes,counts=counts,results=results)
    (output/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(counts))


if __name__=='__main__':
    main()
