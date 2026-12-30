# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare Intel's masked-underflow format and the E8087 rounding profile."""
from f2xm1_reference import PRECISIONS, ideal
from f2xm1_tiny_interval_reference import LOWER, UPPER

INTEGER_BIT = 1 << 63


def software_bounds(raw, pc, rc):
    """Round both software coefficient endpoints on the denormal grid."""
    if raw >> 64 != 1 or not raw & INTEGER_BIT:
        raise ValueError('positive minimum-exponent normal required')
    if pc not in PRECISIONS or rc not in range(4):
        raise ValueError('defined precision and rounding required')
    significand = raw & ((1 << 64) - 1)
    if significand * UPPER >= 1 << 135:
        raise ValueError('both endpoints must underflow before rounding')
    cut = 64 - PRECISIONS[pc]
    shift = 72 + cut
    half = 1 << (shift - 1)

    def endpoint(coefficient):
        units, tail = divmod(significand * coefficient, 1 << shift)
        increment = (rc == 2 and tail != 0) or (
            rc == 0 and (tail > half or (tail == half and units & 1)))
        return (units + increment) << cut

    return endpoint(LOWER), endpoint(UPPER)


def admission(raw, pc, rc):
    """Return the bounded PC64 nearest/chop denormal, or None."""
    if pc != 3 or rc not in (0, 3):
        return None
    lower, upper = software_bounds(raw, pc, rc)
    return lower if 0 < lower == upper < INTEGER_BIT else None


def documented_candidate(raw, rc):
    """Use the mathematical result and the 64-bit register format in Intel S-32."""
    result = ideal(raw, rc)
    tag = 0 if result >> 64 else 2 if result else 1
    return result, tag
