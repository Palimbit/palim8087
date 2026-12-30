# SPDX-License-Identifier: GPL-3.0-or-later
"""Ordinary finite arithmetic oracle: exact rationals, never host floating point.

This verifies mathematical rounding, not original-chip exceptional encodings,
instruction schedules, or unsupported 8087 unnormal domains. S-70's
normal-dominant and exact PC24/53/64 unnormal/zero copies use rational values.
"""
from fractions import Fraction
import random
from load_reference import decode_extended, power_two


def evaluate(operation, a, b, pc, rc, masks=63):
    def accepted(bits):
        exp, sig = (bits >> 64) & 0x7fff, bits & ((1 << 64)-1)
        return (exp == 0 and sig == 0) or (0 < exp < 32767 and sig >> 63 == 1)
    rejected = (0, 3, 0, 1, 0)
    def unnormal(bits):
        exp, sig = (bits >> 64) & 32767, bits & ((1 << 64)-1)
        return 0 < exp < 32767 and 0 < sig < 1 << 63
    # Exact S-17/S-18 and S-70/S-71 subdomain: retain the dominant
    # normalization only if the value lies on the selected raw fraction grid.
    # Inexact reduced-PC and below-minimum-normal rules remain excluded.
    if operation < 2 and pc in [0,2,3] and (
            (unnormal(a) and (b & ((1 << 79)-1)) == 0) or
            (unnormal(b) and (a & ((1 << 79)-1)) == 0)):
        source = a if unnormal(a) else b
        value = decode_extended(a) + (-decode_extended(b) if operation == 1 else decode_extended(b))
        exponent = (source >> 64) & 32767
        precision = {0:24,2:53,3:64}[pc]
        precision_grid = abs(value) / power_two(exponent-16383-precision+1)
        if abs(value) >= power_two(-16382) and precision_grid.denominator == 1:
            scaled = abs(value) / power_two(exponent-16383-63)
            assert scaled.denominator == 1 and 0 < scaled < 1 << 63
            payload = (int(value < 0) << 79) | (exponent << 64) | int(scaled)
            assert decode_extended(payload) == value
            return payload, 0, 0, 0, 0
    if operation<2 and pc in [0,2,3] and (unnormal(a) or unnormal(b)) and \
            all(0<(v>>64&32767)<32767 and v&((1<<64)-1) for v in [a,b]):
        av,bv=decode_extended(a),decode_extended(b)
        if abs(av)!=abs(bv):
            source=a if abs(av)>abs(bv) else b
            if unnormal(source):
                value=av+(-bv if operation==1 else bv);exponent=source>>64&32767
                precision={0:24,2:53,3:64}[pc]
                grid=abs(value)/power_two(exponent-16383-precision+1)
                raw=abs(value)/power_two(exponent-16383-63)
                if abs(value)>=power_two(-16382) and grid.denominator==1 and 0<raw<1<<63:
                    assert raw.denominator==1
                    result=(int(value<0)<<79)|(exponent<<64)|int(raw)
                    assert decode_extended(result)==value
                    return result,0,0,0,0
    # Canonical temporary denormal plus a safely separated normal.
    # Its value equals that of a nonzero unnormal at biased exponent one.
    def raw_denormal(bits):
        return ((bits >> 63) & 0xffff) == 0 and bool(bits & ((1 << 63)-1))
    def separated_normal(bits):
        return accepted(bits) and 70 <= ((bits >> 64) & 32767) <= 32765
    if operation < 2 and pc in (0,2,3) and (
            (raw_denormal(a) and separated_normal(b)) or
            (raw_denormal(b) and separated_normal(a))):
        aa = a | (1 << 64) if raw_denormal(a) else a
        bb = b | (1 << 64) if raw_denormal(b) else b
        payload, tag, flags, unsupported, increased = evaluate(operation, aa, bb, pc, rc, masks)
        assert not unsupported
        return payload, tag, flags | 2, unsupported, increased
    normal_dominates = operation < 2 and (
        (accepted(a) and bool(a & ((1 << 79)-1)) and unnormal(b) and abs(decode_extended(a)) > abs(decode_extended(b))) or
        (accepted(b) and bool(b & ((1 << 79)-1)) and unnormal(a) and abs(decode_extended(b)) > abs(decode_extended(a))))
    if ((not accepted(a) or not accepted(b)) and not normal_dominates) or pc == 1:
        return rejected
    av, bv = decode_extended(a), decode_extended(b)
    if operation == 3 and not bv:
        return rejected
    value = [lambda: av+bv, lambda: av-bv, lambda: av*bv, lambda: av/bv][operation]()
    if not value:
        sa, sb = a >> 79, (b >> 79) ^ (operation == 1)
        sign = (sa if sa == sb else int(rc == 1)) if operation < 2 else (a ^ b) >> 79
        return sign << 79, 1, 0, 0, 0
    sign, value = int(value < 0), abs(value)
    exponent = value.numerator.bit_length()-value.denominator.bit_length()
    if value < power_two(exponent):
        exponent -= 1
    tiny = exponent < -16382
    precision = {0: 24, 2: 53, 3: 64}[pc]
    quantize_exponent = exponent
    if tiny and masks & 16:
        precision, quantize_exponent = 64, -16382
    scaled = value / power_two(quantize_exponent - precision + 1)
    retained, remainder = divmod(scaled.numerator, scaled.denominator)
    increment = ((2*remainder > scaled.denominator or
                  (2*remainder == scaled.denominator and retained & 1)) if rc == 0 else
                 (bool(remainder) and (sign if rc == 1 else not sign)) if rc in [1, 2] else False)
    rounded = retained + int(increment)
    if rounded == 1 << precision:
        quantize_exponent += 1
        rounded >>= 1
    flags = 0
    if tiny:
        flags = 16
        if not masks & 16:
            quantize_exponent += 24576
    elif quantize_exponent > 16383:
        flags = 8
        if masks & 8:
            infinity = rc in [0, 3] or (rc == 1 and sign) or (rc == 2 and not sign)
            payload = ((sign << 79) | ((32767 if infinity else 32766) << 64) |
                       ((1 << 63) if infinity else ((1 << 64)-1)))
            return payload, 2 if infinity else 0, (32 if rc in [1, 2] else 40), 0, int(infinity)
        quantize_exponent -= 24576
    if not flags or (flags == 16 and masks & 16):
        flags |= 32 if remainder else 0
    significand = rounded << (64-precision)
    denormal = tiny and masks & 16 and significand < (1 << 63)
    payload = (sign << 79) | ((0 if denormal else quantize_exponent+16383) << 64) | significand
    tag = (1 if significand == 0 else 2) if denormal else 0
    # Independent error bound and direction invariants.
    if not flags & 24 or (tiny and masks & 16):
        result = abs(decode_extended(payload))
        unit = power_two(quantize_exponent-precision+1)
        assert abs(result-value) <= unit
        if rc == 0:
            assert abs(result-value) <= unit/2
        elif rc == 3 or (rc == 1 and not sign) or (rc == 2 and sign):
            assert result <= value
        else:
            assert result >= value
    return payload, tag, flags, 0, int(increment)


def number(sign, exponent, significand):
    return (sign << 79) | ((exponent+16383) << 64) | significand


def vectors():
    rng = random.Random(0x8087a11)
    one = 1 << 63
    # Exact cancellation, signed zeros, halfway ties, sticky gaps, carry,
    # multiplication low limbs and recurring quotients at every PC/RC.
    cases = [(number(0, 0, one), number(0, 0, one)),
             (0, 0), (0, 1 << 79), (1 << 79, 0), (1 << 79, 1 << 79),
             (number(0, 0, one), 0), (0, number(1, 0, one)),
             (number(0, 0, one), number(1, 0, one)),
             (number(0, 0, one+1), number(0, 0, one-1+(1 << 63)))]
    for gap in [0, 1, 2, 22, 23, 24, 25, 26, 51, 52, 53, 54, 62, 63, 64, 65, 66, 67, 68, 200, 32760]:
        for sig in [one, one+1, (1 << 64)-1]:
            for sign_a in range(2):
                for sign_b in range(2):
                    cases.append((number(sign_a, min(gap, 16380), sig),
                                  number(sign_b, min(gap, 16380)-gap, one)))
    for precision in [24, 53, 64]:
        for low in [0, 1, 2, 3]:
            cases.append((number(0, 0, one+(low << (64-precision))),
                          number(0, -precision, one)))
    for a, b in cases:
        for op in range(4):
            for pc in [0, 2, 3]:
                for rc in range(4):
                    yield op, a, b, pc, rc
    # Exponent boundaries, range exit and malformed values stay explicit.
    for exp_a, exp_b in [(-16382, -1), (-16382, 1), (16383, 1), (16383, -1),
                         (-16382, -16382), (16383, 16383), (0, -16382)]:
        for op in range(4):
            for pc in [0, 2, 3]:
                for rc in range(4):
                    yield op, number(0, exp_a, one), number(0, exp_b, one), pc, rc
    for malformed in [1, one, (16383 << 64) | 1, (32767 << 64) | one,
                      (32767 << 64) | one | (one >> 1)]:
        for op in range(4):
            yield op, malformed, number(0, 0, one), 3, 0
            yield op, number(0, 0, one), malformed, 3, 0
    for op in range(4):
        yield op, number(0, 0, one), number(0, 0, one), 1, 0
    for _ in range(4096):
        ea = rng.randrange(-16000, 16000)
        eb = max(-16382, min(16383, ea+rng.randrange(-100, 101)))
        a = number(rng.randrange(2), ea, one | rng.getrandbits(63))
        b = number(rng.randrange(2), eb, one | rng.getrandbits(63))
        yield rng.randrange(4), a, b, rng.choice([0, 2, 3]), rng.randrange(4)


def packed_vectors():
    for op, a, b, pc, rc in vectors():
        # Include unmasked range paths at boundary cases and widely varying
        # exponent products/quotients; this is not a host x87 comparison.
        range_possible = abs(((a >> 64) & 32767)-16383) > 16000 or abs(((b >> 64) & 32767)-16383) > 16000
        for masks in ([0, 8, 16, 63] if range_possible else [63]):
            payload, tag, flags, unsupported, increased = evaluate(op, a, b, pc, rc, masks)
            packed = 0
            for value, width in [(op, 2), (a, 80), (b, 80), (pc, 2), (rc, 2), (masks, 6),
                                 (payload, 80), (tag, 2), (flags, 6), (unsupported, 1), (increased, 1)]:
                assert 0 <= value < 1 << width
                packed = (packed << width) | value
            yield packed
