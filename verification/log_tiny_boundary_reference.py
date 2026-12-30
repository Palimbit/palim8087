# SPDX-License-Identifier: GPL-3.0-or-later
"""Tiny FYL2XP1 including the two rounds at the underflow boundary."""
from log_tiny_normal_reference import DIVISION, MASK, coefficient


def rounded_cell(product, shift, mode):
    cell, tail = divmod(product, 1 << shift)
    # The observed residual makes an apparent half-way case round up.
    increment = int(mode == 2 or (mode == 0 and tail >= 1 << (shift - 1)))
    return cell + increment, increment


def evaluate_boundary(x, y, cw):
    pc, rc = cw >> 8 & 3, cw >> 10 & 3
    y_bias = y >> 64 & 32767
    source = coefficient(x, pc)
    if source is None or not (0 < y_bias < 32767 and y & (1 << 63)):
        return None
    exponent, factor = source
    sign = (x ^ y) >> 79
    mode = 3 - rc if sign and rc in (1, 2) else rc
    precision = DIVISION[pc][2]
    product = factor * (y & MASK)
    length = product.bit_length()
    exponent += y_bias + length - 129
    shift = length - precision
    normal, c1 = rounded_cell(product, shift, mode)
    carry = int(normal == 1 << precision)
    flags, tag = 32, '3FFF'
    if exponent + carry > 0:
        cell = normal >> carry
        exponent += carry
    elif not cw & 16:
        cell = normal >> carry
        exponent += carry + 0x6000
        flags |= 16
    else:
        distance = 1 - exponent
        cell, _ = rounded_cell(product, shift + distance, mode)
        c1 = int(cell > (normal >> distance))
        exponent = 0
        tag = 'BFFF' if cell else '7FFF'
        if mode in (0, 3):
            flags |= 16
    word = sign << 79 | exponent << 64 | cell << (64 - precision)
    return word, flags, tag, c1

