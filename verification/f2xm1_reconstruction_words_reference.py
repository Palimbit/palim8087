# SPDX-License-Identifier: GPL-3.0-or-later
"""Own reciprocal reconstruction experiments, NOT qualified 8087 controls.

Keep N/D through reconstruction: dividing the seed first discards information.
The selected diagnostic still fails known observations and is not an ISA model.
RTL contracts below are independently evaluated with exact rational arithmetic.
"""
from fractions import Fraction as F
from functools import lru_cache
from f2xm1_reconstruction_reference import constants, decode, exponent_of
from f2xm1_reciprocal_seed_reference import constants as seed_constants
from f2xm1_seed_constraints import encode_ratio

A, B = seed_constants('nearest', 'floor')


def packet(value):
    return encode_ratio(value.numerator, value.denominator) if value else 0


def quantize(value, bits, mode='floor'):
    if not bits or not value:
        return value
    unit = F(2)**(exponent_of(value)-bits+1)
    n, d = (value/unit).as_integer_ratio()
    word, tail = divmod(n, d)
    if mode == 'nearest':
        word += 2*tail > d or (2*tail == d and word & 1)
    elif mode == 'ceil':
        word += bool(tail)
    elif mode != 'floor':
        raise ValueError('quantizer')
    return word*unit


@lru_cache(None)
def reduction(raw, table_offset=1):
    residual = decode(raw)
    decisions = []
    for row in constants():
        angle = F(row['word']+table_offset, 1 << (66+row['index']))
        if residual > angle:
            residual -= angle
            decisions.append(row['index'])
    return residual, tuple(decisions)


def evaluate(raw, transfer='nearest64', bits=68, mode='floor', seed_first=False,
             table_offset=1, add_bits=0, add_mode='floor', policy='combined', b=B):
    residual, decisions = reduction(raw, table_offset)
    r = residual if transfer == 'exact' else quantize(residual, 64, transfer[:-2])
    n = r
    d = quantize(F(A, 1 << 66)-r/2+F(b, 1 << 71)*r*r, 67, 'ceil')
    initial_d = int(d*(1 << 66))
    if seed_first:
        n = quantize(n/d, 64, 'nearest')
        d = F(1)
    states = []
    for index in reversed(decisions):
        term = (quantize(n+d, add_bits, add_mode) if policy == 'combined'
                else quantize(n, add_bits, add_mode)+quantize(d, add_bits, add_mode))
        n = quantize(n+term/(1 << index), bits, mode)
        states.append(dict(index=index, numerator=str(n)))
    return dict(result=f'{packet(n/d):020X}', residual=str(residual),
                transferred=f'{packet(r):020X}', denominator=initial_d,
                decisions=list(decisions), numerator=str(n), states=states)


def transfer(value):
    """Unsigned Q82, at most 67 bits -> RNE64 packet and exact Q83 numerator."""
    if not 0 <= value < 1 << 67:
        return dict(data=0, numerator=0, cycles=0, unsupported=1)
    if not value:
        return dict(data=0, numerator=0, cycles=0, unsupported=0)
    real = F(value, 1 << 82)
    rounded = quantize(real, 64, 'nearest')
    numerator = rounded*(1 << 83)
    assert numerator.denominator == 1
    return dict(data=packet(real), numerator=int(numerator),
                cycles=68-value.bit_length(), unsupported=0)


def reconstruct(numerator, denominator, decisions):
    """N unsigned Q83 <1, normalized D Q66; floor68 after each taken step."""
    assert 0 <= numerator < 1 << 83 and 0 <= denominator < 1 << 67
    assert 0 <= decisions < 1 << 16
    if denominator < 1 << 66:
        return dict(numerator=0, cycles=0, unsupported=1)
    n, d = F(numerator, 1 << 83), F(denominator, 1 << 66)
    for index in range(16, 0, -1):
        if decisions & (1 << (16-index)):
            n = quantize(n+(n+d)/(1 << index), 68)
    scaled = n*(1 << 83)
    assert scaled.denominator == 1 and 0 <= scaled < 1 << 87
    return dict(numerator=int(scaled), cycles=16, unsupported=0)
