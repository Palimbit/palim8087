# SPDX-License-Identifier: GPL-3.0-or-later
"""Experimental extension; the frozen software-fit candidate stays unchanged."""
from fptan_software_candidate_reference import evaluate as frozen


def tiny_normal(raw):
    return 0<=raw<1<<79 and 1<=(raw>>64)<=16300 and bool(raw&(1<<63))


def evaluate(raw,trace=False):
    if raw==1<<79:
        return dict(x='3FFF8000000000000000',y=f'{raw:020X}',route='zero')
    if tiny_normal(raw):
        return dict(x='3FFF8000000000000000',y=f'{raw:020X}',route='tiny')
    return frozen(raw,trace)
