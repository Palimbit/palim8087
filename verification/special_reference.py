# SPDX-License-Identifier: GPL-3.0-or-later
"""Specification-derived special-value expectations, NOT chip observations."""
from itertools import product

INDEFINITE = 0xffffc000000000000000
INFINITY = 0x7fff8000000000000000


def classify(raw):
    magnitude = raw & ((1 << 79)-1)
    exponent = magnitude >> 64
    fraction = magnitude & ((1 << 64)-1)
    if exponent == 32767:
        return 'infinity' if fraction == 1 << 63 else 'nan'
    if not magnitude:
        return 'zero'
    if not exponent:
        return 'denormal'
    if fraction < 1 << 63:
        return 'unnormal'
    return 'normal'


def special_result(op, a, b, affine, denormal_mask):
    ca, cb = classify(a), classify(b)
    sa, sb = a >> 79, b >> 79
    if not denormal_mask and 'denormal' in [ca, cb]:
        return 0, 3, 2
    if 'nan' in [ca, cb]:
        nans = [n for n, c in [(a, ca), (b, cb)] if c == 'nan']
        if len(nans) == 2 and (a ^ b) == 1 << 79:
            return None  # equal-magnitude/opposite-sign selection needs hardware
        return max(nans, key=lambda n: n & ((1 << 79)-1)), 2, 1
    if op == 3 and cb in ['denormal', 'unnormal']:
        return INDEFINITE, 2, 1
    nonzero_un = lambda c, v: c == 'unnormal' and bool(v & ((1 << 64)-1))
    ua, ub = nonzero_un(ca, a), nonzero_un(cb, b)
    if op == 2 and ((ua and cb == 'zero') or (ub and ca == 'zero')):
        return (sa ^ sb) << 79, 1, 0
    selected = (ua and (cb == 'infinity' or (op == 3 and cb == 'zero'))) or (ub and ca == 'infinity' and op != 3)
    if (ca in ['denormal', 'unnormal'] or cb in ['denormal', 'unnormal']) and not selected:
        return None
    count_inf = [ca, cb].count('infinity')
    if op in [0, 1] and count_inf == 2:
        if affine and sa == (sb ^ (op == 1)):
            return a, 2, 0
        return INDEFINITE, 2, 1
    if op == 2 and count_inf and 'zero' in [ca, cb]:
        return INDEFINITE, 2, 1
    if op == 3 and (count_inf == 2 or (ca == cb == 'zero')):
        return INDEFINITE, 2, 1
    if op in [0, 1] and count_inf:
        sign = sa if ca == 'infinity' else (sb ^ (op == 1))
        return (sign << 79) | INFINITY, 2, 0
    if (op == 2 and count_inf) or (op == 3 and ca == 'infinity'):
        return ((sa ^ sb) << 79) | INFINITY, 2, 0
    if op == 3 and cb == 'infinity':
        return (sa ^ sb) << 79, 1, 0
    if op == 3 and cb == 'zero':
        return ((sa ^ sb) << 79) | INFINITY, 2, 4
    return None


def packed_vectors():
    magnitudes = [0, 0x3fff8000000000000000, INFINITY, 0x7fff8000000000000001,
                  0x7fffc000000000000000, 1, 0x3fff4000000000000000, 0x40000000000000000000]
    values = [n | (sign << 79) for n, sign in product(magnitudes, range(2))]
    for op, a, b, affine, dm in product(range(4), values, values, range(2), range(2)):
        result = special_result(op, a, b, affine, dm)
        payload, tag, flags = result if result is not None else (0, 0, 0)
        packed = 0
        for value, width in [(op, 2), (a, 80), (b, 80), (affine, 1), (dm, 1),
                             (int(result is not None), 1), (payload, 80), (tag, 2), (flags, 6)]:
            packed = (packed << width) | value
        yield packed
