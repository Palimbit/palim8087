# SPDX-License-Identifier: GPL-3.0-or-later
"""Observed E8087 1.3 narrow-PC short FPATAN, normal positive quotient.

The division is cut on the raw operand-exponent scale before normalization.
Directed magnitude-up appends a single full temporary LSB on residue, not
one unit in the selected precision. This is an empirical software contract.
"""
J = 1 << 63
MASK = (1 << 64) - 1
BITS = {0: 26, 2: 55}


def evaluate(x, y, pc, rc):
    x_bias, y_bias = x >> 64, y >> 64
    if pc not in BITS or not (0 < y_bias < x_bias < 0x7fff and x & y & J):
        return None
    gap = x_bias - y_bias
    a, b = x & MASK, y & MASK
    normalize = b < a
    exp = 16383 - gap - normalize
    if gap < 64 or exp <= 0:
        return None
    bits = BITS[pc]
    quotient, residue = divmod(b << bits, a)
    increment = bool(residue and rc == 2)
    result = (exp << 64) | (quotient << (63 - bits + normalize)) | int(increment)
    assert result & J and result >> 64 == exp
    return result, increment
