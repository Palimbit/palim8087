# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact dyadic inputs for the two candidate short F2XM1 divisors."""
from f2xm1_reference import ln2_words

FRACTION_BITS = 64
INTEGER_BIT = 1 << (FRACTION_BITS - 1)
FRACTION_MASK = (1 << FRACTION_BITS) - 1
TINY_MAX_EXPONENT = 16319

_LO, _HI = ln2_words()
_DIVISOR_SCALE = 1 << (192 + FRACTION_BITS - 1)
_DIVISOR_FLOOR = _DIVISOR_SCALE // _HI
assert _DIVISOR_FLOOR == _DIVISOR_SCALE // _LO
DIVISORS = (_DIVISOR_FLOOR, _DIVISOR_FLOOR + 1)


def divisor_multiples(divisor):
    """Normalized input fractions whose quotient by divisor is dyadic."""
    odd = divisor // (divisor & -divisor)
    return range((INTEGER_BIT + odd - 1) // odd * odd, FRACTION_MASK + 1, odd)


EXACT_FRACTIONS = frozenset(frac for divisor in DIVISORS for frac in divisor_multiples(divisor))


def potentially_exact(raw):
    # The exponent changes the dyadic scale. It cannot cancel an odd
    # denominator when computing the exact quotient.
    return (1 <= raw >> FRACTION_BITS <= TINY_MAX_EXPONENT
            and (raw & FRACTION_MASK) in EXACT_FRACTIONS)
