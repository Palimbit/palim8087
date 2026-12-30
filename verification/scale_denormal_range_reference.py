# SPDX-License-Identifier: GPL-3.0-or-later
"""Result and retirement for the bounded FSCALE denormal range paths."""
from load_reference import decode_extended, power_two
from scale_denormal_finite_reference import J, SIGN, denormal, normal


def evaluate_range(a, b, ta, tb, cw):
    """Return payload, tag, exception bits and disposition, or None outside the profile."""
    if (ta, tb) != (2, 0) or not cw & 2 or not denormal(a) or not normal(b):
        return None
    factor = decode_extended(b)
    if not -32768 <= factor < 32768 or abs(factor) < 1:
        return None
    n = int(factor)
    if 1 <= n <= 32765:
        return None

    sign = a & SIGN
    magnitude = a & (SIGN - 1)
    rc = (cw >> 10) & 3
    directed = rc in (1, 2)
    away = rc == (1 if sign else 2)
    if n < 0 and not cw & 16:
        adjusted_word = (n + 24577) % (1 << 16)
        return a | (adjusted_word << 64), 0, 18, 2

    if n < 0:
        pc = (cw >> 8) & 3
        if pc == 1:
            return None
        quantum = 1 << {0: 40, 2: 11, 3: 0}[pc]
        units = magnitude * power_two(n) / quantum
        count = int(units)
        tail = units - count
        bump = round(units) - count if rc == 0 else bool(tail) and away
        bits = (count + bump) * quantum
        flags = 2 | (0 if directed else 16) | (32 if tail else 0)
        return sign | bits, 2 if bits else 1, flags, 2 if flags & ~cw else 0

    if not cw & 8:
        return a | ((n - 24575) << 64), 0, 10, 2
    flags = 34 if directed else 42
    if away or not directed:
        return sign | (0x7fff << 64) | J, 2, flags, 2 if flags & ~cw else 0
    return a | (0x7ffe << 64), 0, flags, 2 if flags & ~cw else 0
