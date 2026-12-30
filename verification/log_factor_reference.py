# SPDX-License-Identifier: GPL-3.0-or-later
"""Original factor-and-residual logarithm model, with generated constants."""
from fractions import Fraction as F
from functools import lru_cache

from binary_transcendental_reference import log2_bounds
from f2xm1_reconstruction_reference import exponent_of
from f2xm1_reference import ln2_words


def fixed(value, width, nearest):
    scaled = value * (1 << width)
    q, r = divmod(scaled.numerator, scaled.denominator)
    if nearest:
        q += int(2*r > scaled.denominator or (2*r == scaled.denominator and q & 1))
    return F(q, 1 << width)


@lru_cache(None)
def factors():
    return tuple((index, sum(log2_bounds(F(1) + F(1,1 << index))) / 2)
                 for index in range(2,16))


@lru_cache(None)
def inverse_ln2():
    lower,upper=ln2_words()
    return F(1 << 193,lower+upper)


def reduce(value, width=None, nearest=False):
    """Return integer exponent, correction sign, remaining deficit and factors."""
    assert value > 0
    power = exponent_of(value)
    normalized = value / F(2)**power
    if normalized**2 > 2:
        power += 1
        normalized /= 2
    inverted = normalized > 1
    deficit = 1 - (1/normalized if inverted else normalized)
    selected = 0
    for index,_ in factors():
        # Apply a factor only while the transformed fraction stays <= 1.
        candidate = deficit - (1-deficit)/(1 << index)
        if candidate >= 0:
            deficit = candidate if width is None else fixed(candidate,width,nearest)
            selected |= 1 << index
    return power, inverted, deficit, selected


def evaluate(value, width=None, nearest=False):
    power,inverted,residue,selected=reduce(value,width,nearest)
    # The [2,2] approximation matches the first four Taylor coefficients
    # of -ln(1-r). Constants come from rational atanh intervals.
    residual = inverse_ln2()*residue*(6-3*residue)/(6-6*residue+residue*residue)
    correction = residual
    for index, logarithm in reversed(factors()):
        if selected & (1 << index):
            correction += logarithm
            if width is not None:
                correction = fixed(correction,width,nearest)
    return power + (correction if inverted else -correction)
