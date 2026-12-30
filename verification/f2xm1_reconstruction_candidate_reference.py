# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen diagnostic hypothesis; ALREADY REJECTED by two training outputs.

Selected over 390 global profiles from 113 previously recorded PC3 inputs:
maximum exact matches, then fewer quantizers, coefficient nearest the old
upper endpoint, ascending offset-policy/width. This is not an ISA producer.
"""
from f2xm1_reconstruction_reference import evaluate as reconstruct
from f2xm1_tiny_interval_reference import UPPER

CONTROLS=dict(offsets=(1,)*16,product_bits=0,coefficient=UPPER-18)


def evaluate(raw,trace=False):return reconstruct(raw,trace=trace,**CONTROLS)
