# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer investigation instrument, not an 8087 microprogram or chip oracle.

Original implementation of balanced radix four and separate G/R/S transport.
Architectural reference: Intel US4338675A, III.A table 1 and III.E.
No rounding increment occurs inside product_grs. Fixed-grid rounding below
requires an explicit caller choice; it is not wired to an original FPTAN CW.
"""


def compact(value, distance):
    """Signed arithmetic shift with a sticky OR; distance <= 0 is exact."""
    if distance <= 0:
        return value << -distance
    return (value >> distance) | int(bool(value & ((1 << distance) - 1)))


def product_grs(multiplicand, multiplier, quotient_bits=64, fault=None):
    if not (0 <= multiplicand < 1 << 64 and 4 <= quotient_bits <= 64
            and quotient_bits % 2 == 0 and 0 <= multiplier < 1 << quotient_bits):
        raise ValueError('unsigned multiplicand and even-width multiplier required')
    main = guard = round_bit = sticky = balance = 0
    trace = []
    for index in range(quotient_bits // 2):
        pair = (multiplier >> (2 * index)) & 3
        total = pair + balance
        new_balance = int(total >= 3)
        digit = total - 4 * new_balance
        addend = digit * multiplicand
        if fault == 'negative-complement-without-carry' and digit == -1:
            addend -= 1
        summed = main + addend
        if fault == 'sticky-as-integer-carry':
            summed += sticky
        new_sticky = int(bool(guard or round_bit or sticky))
        if fault == 'drop-sticky':
            new_sticky = 0
        if fault == 'sticky-xor':
            new_sticky = guard ^ round_bit ^ sticky
        next_main = summed >> 2
        if fault == 'logical-negative-shift':
            next_main = (summed & ((1 << 70) - 1)) >> 2
        new_guard, new_round = (summed >> 1) & 1, summed & 1
        if fault == 'premature-increment' and new_guard:
            next_main += 1
        main, guard, round_bit, sticky, balance = next_main, new_guard, new_round, new_sticky, new_balance
        word = (main << 3) | (guard << 2) | (round_bit << 1) | sticky
        trace.append(dict(index=index,pair=pair,digit=digit,balance=balance,
            summed=summed,main=main,grs=(guard << 2) | (round_bit << 1) | sticky,word=word))
    if fault != 'omit-terminal-balance':
        main += balance * multiplicand
    return (main << 3) | (guard << 2) | (round_bit << 1) | sticky, trace


def increment_decision(word, rc, sign=0):
    """Generic Intel RC decision on an explicit 64-fraction fixed grid."""
    if not 0 <= word < 1 << 67 or rc not in range(4) or sign not in [0,1]:
        raise ValueError('positive magnitude with GRS and explicit RC/sign required')
    main, grs = word >> 3, word & 7
    if rc == 0:
        return bool((grs & 4) and ((grs & 3) or (main & 1)))
    if rc == 1:
        return bool(grs and sign)
    if rc == 2:
        return bool(grs and not sign)
    return False
