# SPDX-License-Identifier: GPL-3.0-or-later
"""Certified mathematical intervals for three original 8087 transcendental operations."""
from fractions import Fraction as F
from functools import lru_cache

from constant_reference import certificates
from f2xm1_reference import ln2_words
from f2xm1_reconstruction_reference import exponent_of
from load_reference import decode_extended
from tangent_seed_reference import encode


def atanh2_bounds(value, bits=192):
    """Bound 2*atanh(value) using the first omitted term and a geometric tail."""
    if value < 0:
        lower, upper = atanh2_bounds(-value, bits)
        return -upper, -lower
    if not value:
        return F(0), F(0)
    assert value <= F(1,3)
    square = value*value
    term = value
    total = value
    for step in range(1, 129):
        term *= square
        next_term = term/(2*step+1)
        tail = next_term/(1-square)
        if tail <= value/(1<<bits):
            return 2*total, 2*(total+tail)
        total += next_term
    raise ArithmeticError('logarithm interval did not converge')


@lru_cache(None)
def pi_over_four():
    entry = certificates()[0xeb]
    return F(entry['lower'])/4, F(entry['upper'])/4


def atan_bounds(value, bits=192):
    assert 0 <= value <= 1
    if value > F(1, 2):
        p, q = pi_over_four()
        a, b = atan_bounds((1-value)/(1+value), bits)
        return p-b, q-a
    if not value:
        return F(0), F(0)
    square = value*value
    term = value
    total = value
    for step in range(1, 129):
        term *= -square
        next_term = term/(2*step+1)
        if abs(next_term) <= value/(1<<bits):
            return min(total,total+next_term), max(total,total+next_term)
        total += next_term
    raise ArithmeticError('arctangent interval did not converge')


def log2_bounds(value, offset=False):
    ln_a, ln_b = (F(word,1<<192) for word in ln2_words())
    if offset:
        assert value*value < F(1, 10)
        power = 0
        z = value/(2+value)
    else:
        power = exponent_of(value)
        normalized = value / F(2)**power
        z = (normalized-1)/(normalized+1)
    lower, upper = atanh2_bounds(z)
    lo = lower/(ln_b if lower >= 0 else ln_a)
    hi = upper/(ln_a if upper >= 0 else ln_b)
    return power+lo, power+hi


def bounds(operation, raw_x, raw_y):
    x, y = decode_extended(raw_x), decode_extended(raw_y)
    if operation == 'fpatan':
        if not 0 < y < x:
            raise ValueError('operands outside documented partial-arctangent domain')
        return atan_bounds(y/x)
    if operation == 'fyl2x':
        if x <= 0:
            raise ValueError('nonpositive logarithm argument')
        l,h = log2_bounds(x)
    elif operation == 'fyl2xp1':
        # Compare |x| < 1-sqrt(1/2) exactly, without a rounded constant.
        if not x or abs(x) >= 1 or (1-abs(x))**2 <= F(1,2):
            raise ValueError('offset logarithm input outside the documented domain')
        l,h = log2_bounds(x, offset=True)
    else:
        raise ValueError(operation)
    return min(y*l,y*h), max(y*l,y*h)


def rounded(value):
    if not value:
        return 0
    if not -16382 <= exponent_of(abs(value)) <= 16382:
        raise ValueError('bounded normal-output comparison only')
    return (int(value < 0) << 79) | encode(abs(value),3,0)


def prediction(operation, raw_x, raw_y):
    low, high = bounds(operation,raw_x,raw_y)
    result = rounded(low)
    assert result == rounded(high), (operation,raw_x,raw_y)
    return result, low == high
