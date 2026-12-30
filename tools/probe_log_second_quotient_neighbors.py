# SPDX-License-Identifier: GPL-3.0-or-later
"""Recover the exact rounding cells around the second logarithm quotient."""
import argparse
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes
from probe_log_exponent58 import operands
from probe_log_intermediate_coefficient import J
from probe_log_preproduct_neighbors import holdout, measure, scale_candidates, scale_constant

CENTERS = (
    0xBFC690DBFF499C11B2B7,
    0xBFC6CA4FF9CEEA57DD70,
    0xBFC6D0A2F665033E571B,
    0x3FC6EF78944C40325AD5,
    0xBFC58000000000000000,
    0xBFC78000000000000000,
    0xBFDB8000000000000000,
    0x3FC6FFFFFFFFFFFFFFFF,
    0x3FC8FFFFFFFFFFFFFFFF,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--boundaries', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    if not is_build_output(out, ROOT) or out.exists():
        parser.error('new output below build required')
    prior_bytes = args.boundaries.read_bytes()
    prior = json.loads(prior_bytes)
    assert not prior['native_capture']
    assert source_hashes(prior['sources_sha256']) == prior['sources_sha256']
    files = (*prior['sources_sha256'], 'tools/probe_log_second_quotient_neighbors.py')
    hashes = source_hashes(files)
    reference = load_reference(start=0x6f200, segment_gap=160)
    replay = load_reference(start=0x71400, segment_gap=192)
    rng = Random(0x8087_5968)
    constant = scale_constant()
    training, checked, subjects = [], [], []
    for raw in CENTERS:
        x = decode_extended(raw)
        exponent = exponent_of(abs(x))
        for step in (-48, -2, -1, 0, 1, 2, 48):
            sig = (raw & (2 * J - 1)) + step
            if not J <= sig < 2 * J:
                continue
            offset, arg, equivalent = operands(exponent, Fraction(sig, J), x < 0)
            coefficient = measure(reference, arg, offset, exponent, rng, training)
            matches, pairs = holdout(replay, arg, equivalent, exponent, coefficient, rng, checked)
            coarse, corrections = scale_candidates(coefficient, constant)
            subjects.append(dict(x=f'{arg:020X}', center=f'{raw:020X}', step=step,
                                 coefficient=str(coefficient), coarse_q60=coarse,
                                 corrections_q69=corrections, holdout=matches, equivalent_pairs=pairs))
        print(f'{raw:020X}', len(subjects), len(checked), flush=True)
    assert source_hashes(hashes) == hashes
    report = dict(schema='palim8087-log-second-quotient-neighbors-v1', native_capture=False,
                  sources_sha256=hashes, prior_sha256=sha256(prior_bytes).hexdigest(),
                  linked_images_sha256=[r[1]['derived_image_sha256'] for r in (reference, replay)],
                  subjects=subjects, training=training, holdout=checked)
    out.mkdir(parents=True)
    (out / 'result.json').write_bytes(canonical_json(report) + b'\n')


if __name__ == '__main__':
    main()
