# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact-rational rounding witnesses; sticky is a summary, not a numeric bit."""
from fractions import Fraction
import random

PRECISIONS = {0: 24, 2: 53, 3: 64}


def round_value(value, sign, pc, rc):
    precision = PRECISIONS[pc]
    scaled = value * (1 << (precision - 1))
    lower, remainder = divmod(scaled.numerator, scaled.denominator)
    if rc == 0:
        upper = 2 * remainder > scaled.denominator or (
            2 * remainder == scaled.denominator and lower % 2 == 1)
    elif rc == 1:
        upper = bool(sign and remainder)
    elif rc == 2:
        upper = bool(not sign and remainder)
    else:
        upper = False
    rounded = lower + upper
    carry = rounded == 1 << precision
    return (rounded << (64 - precision)) >> carry, int(carry), int(bool(remainder)), int(upper)


def expected(grs, sign, pc, rc):
    # Bits above sticky have exact weights. S=1 represents *any* nonzero
    # tail smaller than R's weight. Very remote tails must round identically.
    prefix = Fraction(grs >> 1, 1 << 65)
    tails = (Fraction(0),) if not grs & 1 else (
        Fraction(1, 1 << 66), Fraction(1, 1 << 512),
        Fraction(3, 1 << 67), Fraction((1 << 447) - 1, 1 << 512))
    answers = {round_value(prefix + tail, sign, pc, rc) for tail in tails}
    assert len(answers) == 1, (grs, sign, pc, rc, answers)
    return answers.pop(), len(tails)


def fixtures():
    random_source = random.Random(0x808767)
    significands = {1 << 63, (1 << 64) - 1, (1 << 63) + 1}
    for trailing in (0, 11, 40):
        for upper in ((1 << (63-trailing)), (1 << (63-trailing))+1,
                      (1 << (64-trailing))-2, (1 << (64-trailing))-1):
            for low in (0, 1, (1 << trailing)-1):
                significands.add((upper << trailing) | low)
            if trailing:
                for delta in (-1, 0, 1):
                    significands.add((upper << trailing) + (1 << (trailing-1)) + delta)
    for bit in range(63):
        significands.update(((1 << 63) | (1 << bit), ((1 << 64)-1) ^ (1 << bit)))
    significands.update((1 << 63) | random_source.getrandbits(63) for _ in range(256))
    for pc in (0, 2, 3, 1):
        for sign in range(2):
            for rc in range(4):
                for sig in sorted(significands):
                    for tail in range(8):
                        grs = (sig << 3) | tail
                        if pc == 1:
                            answer, count = (0, 0, 0, 0), 0
                        else:
                            answer, count = expected(grs, sign, pc, rc)
                        result, carry, inexact, increased = answer
                        packed = grs
                        for value, width in ((sign, 1), (pc, 2), (rc, 2), (result, 64),
                                             (carry, 1), (inexact, 1), (increased, 1), (int(pc == 1), 1)):
                            packed = (packed << width) | value
                        yield packed, count


def double_rounding_examples():
    result=[]
    for pc in (0, 2):
        precision=PRECISIONS[pc]
        grs=((1 << 63) | (1 << (63-precision))) << 3 | 1
        exact=Fraction(grs >> 1, 1 << 65)+Fraction(1, 1 << 512)
        direct=round_value(exact, 0, pc, 0)
        intermediate=round_value(exact, 0, 3, 0)
        twice=round_value(Fraction(intermediate[0], 1 << 63), 0, pc, 0)
        assert direct[0]!=twice[0]
        result.append(dict(pc=pc,grs_hex=f'{grs:017x}',direct_hex=f'{direct[0]:016x}',
                           erroneous_double_round_hex=f'{twice[0]:016x}'))
    return result
