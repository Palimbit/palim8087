# SPDX-License-Identifier: GPL-3.0-or-later
"""Second PCS 86 campaign, 2026-12-17: FPTAN breadth and the logarithm rows
the first capture left unexplained. Observations only, no chip answers."""
from fractions import Fraction
import random

from probe_suite_cases import ANCHORS, Case, ext, raw  # noqa: F401  (raw/ANCHORS used by the builder)
from tangent_reference import LIMIT

ONE = 1 << 63
TOP = (1 << 64) - 1


def modes(masked=True):
    """PC24, PC53 and PC64 with the four RC, IEM set."""
    for pc in (0, 2, 3):
        for rc in range(4):
            yield pc, rc, (0xff if masked else 0xef) | pc << 8 | rc << 10


def number(exponent, significand, sign=0):
    return sign << 79 | (exponent + 16383) << 64 | significand


def campaign():
    rng = random.Random(20261217)
    out = []

    def add(group, name, code, stack, cw, note):
        assert cw & 63 == 63 or cw & 128
        out.append(Case(group, name, code, list(stack), b'', 0, cw, False, note))

    # FPTAN over the whole documented domain 0 <= X < pi/4.
    note = 'FPTAN, all PC/RC; compare word pair, tags, flags and C1'
    arguments = []
    for exponent in [-1, -2, -3, -4, -5, -6, -8, -10, -12, -15, -16, -17, -20, -24, -28, -31, -32, -33,
                     -40, -48, -52, -53, -54, -60, -62, -63, -64, -65, -66, -70, -100, -1000]:
        for _ in range(3 if exponent > -70 else 2):
            significand = rng.getrandbits(63) | ONE
            value = number(exponent, significand)
            if value >= LIMIT:
                value = LIMIT - 1 - rng.getrandbits(40)
            arguments.append(value)
    for value in arguments:
        for pc, rc, cw in modes():
            add('MTN', f'FPTAN-x{value:020X}-pc{pc}-rc{rc}', ['d9 f2'], [value], cw, note)
    # Edge of the domain and the tiny path, with U masked and unmasked.
    for value in [LIMIT - 2, LIMIT - 1, LIMIT, LIMIT + 1, number(-1, ONE), number(-2, TOP)]:
        for pc, rc, cw in modes():
            add('MTE', f'FPTAN-edge-x{value:020X}-pc{pc}-rc{rc}', ['d9 f2'], [value], cw, note)
    for value in [number(-16382, ONE), number(-16382, TOP), number(-16381, ONE | 1), number(-16300, ONE | 0x1234567),
                  number(-16000, TOP), number(-8000, ONE)]:
        for masked in (True, False):
            for pc, rc, cw in modes(masked):
                add('MTE', f'FPTAN-tiny-x{value:020X}-pc{pc}-rc{rc}-um{int(masked)}', ['d9 f2'], [value], cw,
                    note + '; tiny argument')
    for sign in (0, 1):
        for pc, rc, cw in modes():
            add('MTE', f'FPTAN-zero-s{sign}-pc{pc}-rc{rc}', ['d9 f2'], [sign << 79], cw, note)

    # FYL2X at and next to powers of two (issue 4).
    note = 'FYL2X, X near 2^k; compare word, tag, flags and C1'
    multipliers = [ONE, ext(Fraction(-3, 2)), number(0, rng.getrandbits(63) | ONE)]
    for k in [-16382, -1000, -64, -63, -4, -1, 0, 1, 3, 63, 64, 1000, 16383]:
        neighbours = [number(k, ONE), number(k, ONE | 1), number(k, ONE | 2)]
        if k > -16382:
            neighbours.append(number(k - 1, TOP))
        for x in neighbours:
            for y in (multipliers if k in (-1, 0, 1, 3) else multipliers[::2]):
                y = ext(1) if y == ONE else y
                for pc, rc, cw in modes():
                    add('MLG', f'FYL2X-x{x:020X}-y{y:020X}-pc{pc}-rc{rc}', ['d9 f1'], [x, y], cw, note)

    # FYL2XP1 with X of exponent -62 to -66 (rows D2C5, D2D7, D2CD).
    note = 'FYL2XP1, small X; compare word, tag, flags and C1'
    for exponent in (-62, -63, -64, -65, -66):
        for significand in (ONE, ONE | 1, rng.getrandbits(63) | ONE):
            for sign in (0, 1):
                x = number(exponent, significand, sign)
                for y in (ext(1), number(3, rng.getrandbits(63) | ONE)):
                    for pc, rc, cw in modes():
                        add('MLP', f'FYL2XP1-x{x:020X}-y{y:020X}-pc{pc}-rc{rc}', ['d9 f9'], [x, y], cw, note)
    return out


if __name__ == '__main__':
    from collections import Counter
    cases = campaign()
    print(len(cases), Counter(c.group for c in cases))
