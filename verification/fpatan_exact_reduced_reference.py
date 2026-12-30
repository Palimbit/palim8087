# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact selected-PC quotients in the normal short FPATAN domain."""
from load_reference import decode_extended
from tangent_seed_reference import encode

J = 1 << 63
MINIMUM = 1 << 64 | J


def evaluate(x, y, pc, rc):
    if pc not in (0, 2):
        return None
    e_x, e_y = x >> 64, y >> 64
    if not (0 < e_y <= e_x < 0x7fff and x & J and y & J):
        return None
    gap = e_x - e_y
    if gap < 64 or gap > 16382 or gap == 16382 and (y & ((J << 1) - 1)) < (x & ((J << 1) - 1)):
        return None
    ratio = decode_extended(y) / decode_extended(x)
    word = encode(ratio, pc, rc)
    return word if word >= MINIMUM and decode_extended(word) == ratio else None
