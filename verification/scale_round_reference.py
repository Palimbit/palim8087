# SPDX-License-Identifier: GPL-3.0-or-later
"""FSCALE and FRNDINT as measured on an Intel D8087-2 (PCS 86, 2026-12-16).

Fitted to every FSCALE and FRNDINT row of the capture: 7,867 FSCALE rows
(FRSTOR images and FLD stacks) and 388 FRNDINT rows. Factors the capture
never reached are refused, as palim8087_scale_round does.

Each function returns (data, tag, flags, write, c1, unsupported). flags are
the exceptions this instruction raises; write says whether ST(0) and its tag
are replaced. C1 is written on every supported reply.
"""
M64 = (1 << 64) - 1
INDEFINITE = 0xffffc000000000000000


def _fields(v):
    return v >> 79 & 1, v >> 64 & 0x7fff, v & M64


def _classes(v, tag):
    s, e, f = _fields(v)
    special = tag == 2
    return dict(denormal=special and e == 0 and f != 0, infinity=special and e == 0x7fff and f & (M64 >> 1) == 0,
                nan=special and e == 0x7fff and f & (M64 >> 1) != 0, maximum=special and e == 0x7fff)


def _round(sign, grs, precision, rounding):
    """Round a 67-bit significand with guard, round and sticky as palim8087_round."""
    keep = {0: 24, 2: 53}.get(precision, 64)
    drop = 67 - keep
    retained, rest = grs >> drop, grs & ((1 << drop) - 1)
    half = 1 << (drop - 1)
    inexact = rest != 0
    if rounding == 0:
        up = rest > half or (rest == half and retained & 1)
    elif rounding == 1:
        up = inexact and sign
    elif rounding == 2:
        up = inexact and not sign
    else:
        up = False
    retained = (retained + up) << (64 - keep)
    if retained >> 64:
        retained >>= 1
    return retained, inexact, bool(up)


def _shift_jam(value, count):
    return (value >> count) | (1 if value & ((1 << count) - 1) else 0)


def scale(a, b, tag_a, tag_b, control):
    masks, precision, rounding = control & 63, control >> 8 & 3, control >> 10 & 3
    if tag_a == 1 or tag_b == 1:
        return a, tag_a, 0, False, 0, False
    x, y = _classes(a, tag_a), _classes(b, tag_b)
    denormal = 2 if x['denormal'] or y['denormal'] else 0
    if denormal and not masks & 2:
        return a, tag_a, 2, False, 0, False
    empty = tag_a == 3 or tag_b == 3
    infinite_factor = y['infinity'] and not x['nan']
    if empty or x['nan'] or y['nan'] or infinite_factor:
        if empty or infinite_factor:
            data = INDEFINITE
        elif y['nan'] and (not x['nan'] or b & (M64 >> 1) > a & (M64 >> 1)):
            data = b
        else:
            data = a
        return data, 2, denormal | 1, bool(masks & 1), 0, False
    if x['maximum']:
        return a, tag_a, denormal, False, 0, False
    s, ea, fa = _fields(a)
    sb, eb, fb = _fields(b)
    if not y['denormal'] and (eb > 0x400e or eb < 16319):
        return 0, 0, 0, False, 0, True
    shift = (16446 - max(eb, 1)) & 127
    factor = fb >> shift if shift < 64 else 0
    e = max(ea, 1) + (-factor if sb else factor)
    if 1 <= e <= 32766:
        return s << 79 | e << 64 | fa, 0, denormal, True, 0, False
    if e > 32766:
        if not masks & 8:
            return s << 79 | (e - 24576 & 0x7fff) << 64 | fa, 0, denormal | 8, True, 0, False
        infinity = not (rounding == 1 and not s) and not (rounding == 2 and s)
        data = s << 79 | (0x7fff << 64 | 1 << 63 if infinity else 0x7ffe << 64 | (fa if x['denormal'] else M64))
        return data, 2 if infinity else 0, denormal | (0x20 if rounding in (1, 2) else 0x28), True, 0, False
    if not masks & 16:
        return s << 79 | (e + 24576 & 0x7fff) << 64 | fa, 0, denormal | 16, True, 0, False
    count = 1 - e & 0xffff
    count = 0 if count >= 0x8000 else min(count, 67)
    q, inexact, up = _round(s, _shift_jam(fa << 3, count), precision, rounding)
    flags = denormal | (0 if rounding in (1, 2) else 0x10) | (0x20 if inexact else 0)
    return s << 79 | q, 1 if q == 0 else 2, flags, True, int(up), False


def rndint(a, tag_a, control):
    masks, rounding = control & 63, control >> 10 & 3
    if tag_a == 1:
        return a, tag_a, 0, False, 0, False
    x = _classes(a, tag_a)
    denormal = 2 if x['denormal'] else 0
    if denormal and not masks & 2:
        return a, tag_a, 2, False, 0, False
    if tag_a == 3 or x['nan']:
        return (INDEFINITE if tag_a == 3 else a), 2, denormal | 1, bool(masks & 1), 0, False
    if x['maximum']:
        return a, tag_a, denormal, False, 0, False
    s, e, f = _fields(a)
    count = 16446 - max(e, 1)
    if count <= 0:
        return a, tag_a, denormal, False, 0, False
    q, inexact, up = _round(s, _shift_jam(f << 3, min(count, 67)), 3, rounding)
    flags = denormal | (0x20 if inexact else 0)
    if q == 0:
        return s << 79, 1, flags, True, int(up), False
    n = q.bit_length()
    return s << 79 | (16446 - 64 + n) << 64 | q << (64 - n), 0, flags, True, int(up), False
