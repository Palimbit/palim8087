# SPDX-License-Identifier: GPL-3.0-or-later
"""Experimental Nave tangent arithmetic and independent analytic certificates.

This is NOT an original-chip bit oracle. The prototype uses Q128 arithmetic;
the 8087's 67-bit floating internal rounding/flags still need qualification.
"""
from fractions import Fraction
from functools import lru_cache
import random
from constant_reference import atan_interval, certificates
from load_reference import decode_extended, encode_normal

Q = 1 << 128
ONE = 0x3fff8000000000000000
LIMIT = 0x3ffec90fdaa22168c234
TINY_EXPONENT = 16351


@lru_cache(None)
def angle_constants():
    result = []
    for index in range(1, 17):
        lower, upper = atan_interval(Fraction(1, 1 << index), terms=96)
        low, high = lower*Q, upper*Q
        bits = low.numerator//low.denominator
        assert bits == high.numerator//high.denominator
        result.append(dict(index=index, value=bits, hex=f'{bits:032x}',
                           lower_numerator_hex=f'{lower.numerator:x}', lower_denominator_hex=f'{lower.denominator:x}',
                           upper_numerator_hex=f'{upper.numerator:x}', upper_denominator_hex=f'{upper.denominator:x}'))
    # A mathematical cutoff, not the selected historical FLDPI output oracle.
    pi=certificates()[0xeb]
    lower,upper=Fraction(pi['lower'])/4,Fraction(pi['upper'])/4
    low,high=lower*(1<<64),upper*(1<<64)
    last=low.numerator//low.denominator
    assert last==high.numerator//high.denominator
    assert (16382<<64)|last==LIMIT
    return result


def encode_nearest(value):
    """Mathematical nearest/even temporary real, independent of RTL packing."""
    assert value > 0
    exponent = value.numerator.bit_length()-value.denominator.bit_length()
    if value < Fraction(2)**exponent:
        exponent -= 1
    scaled = value / Fraction(2)**(exponent-63)
    whole, tail = divmod(scaled.numerator, scaled.denominator)
    whole += int(2*tail > scaled.denominator or (2*tail == scaled.denominator and whole & 1))
    if whole == 1 << 64:
        whole >>= 1
        exponent += 1
    return ((exponent+16383) << 64) | whole


def evaluate(raw):
    exponent, sig = (raw >> 64) & 32767, raw & ((1 << 64)-1)
    if raw >> 79 or not 0 < exponent < 32767 or not sig >> 63 or raw > LIMIT:
        return 0, 0, 0, 1
    if exponent < TINY_EXPONENT:
        return ONE, raw, 0, 0
    residual = int(decode_extended(raw)*Q)
    quotient = 0
    for entry in angle_constants():
        take = residual > entry['value']
        quotient = (quotient << 1) | int(take)
        if take:
            residual -= entry['value']
    square = residual*residual//Q
    x, y = Q, 3*residual*Q//(3*Q-square)
    for index in range(16, 0, -1):
        if quotient & (1 << (16-index)):
            x, y = x-y//(1 << index), y+x//(1 << index)
        assert 0 < x <= Q and 0 < y < Q
    return encode_nearest(Fraction(x, Q)), encode_nearest(Fraction(y, Q)), quotient, 0


def tangent_interval(angle):
    """Independent sin/cos Taylor bounds; no CORDIC constants or Q128 model."""
    assert 0 < angle < 1
    if angle < Fraction(1, 1 << 32):
        # tan(x)>=x, sin(x)<=x, cos(x)>=1-x*x/2.
        return angle, angle/(1-angle*angle/2)
    sin_term, cos_term = angle, Fraction(1)
    sine, cosine = sin_term, cos_term
    for index in range(1, 20):
        sin_term *= -angle*angle/((2*index)*(2*index+1))
        cos_term *= -angle*angle/((2*index-1)*(2*index))
        sine += sin_term
        cosine += cos_term
    sin_next = sin_term*(-angle*angle)/(40*41)
    cos_next = cos_term*(-angle*angle)/(39*40)
    sine_bounds = min(sine, sine+sin_next), max(sine, sine+sin_next)
    cosine_bounds = min(cosine, cosine+cos_next), max(cosine, cosine+cos_next)
    assert cosine_bounds[0] > 0
    return sine_bounds[0]/cosine_bounds[1], sine_bounds[1]/cosine_bounds[0]


def certify(raw, x, y):
    lower, upper = tangent_interval(decode_extended(raw))
    ratio = decode_extended(y)/decode_extended(x)
    error = max(abs(ratio-lower)/lower, abs(ratio-upper)/upper)
    assert error < Fraction(3, 1 << 64), (f'{raw:020x}', error)
    return error


def inputs():
    result = {0, 1 << 79, 1, 1 << 63, ONE, ONE | (1 << 79), 0x3fff4000000000000000,
              0x7fff8000000000000000, 0x7fffc000000000000000, LIMIT-1, LIMIT, LIMIT+1}
    for exponent in (1, 2, 64, 8192, 16349, 16350, 16351, 16352, 16366, 16367, 16382):
        result.update((exponent << 64) | sig for sig in ((1 << 63), (1 << 63)+1, (1 << 64)-1))
    for entry in angle_constants():
        center = encode_nearest(Fraction(entry['value'], Q))
        result.update(center+offset for offset in (-2, -1, 0, 1, 2))
    for point in range(1, 801):
        result.add(encode_nearest(Fraction(point, 1024)))
    rng = random.Random(0x8087f2)
    for _ in range(256):
        exponent = rng.randrange(16351, 16383)
        result.add((exponent << 64) | (1 << 63) | rng.getrandbits(63))
    return sorted(result)


def packing_inputs():
    result={0,1,(1<<129)-1}
    for position in range(63,129):
        shift=position-63
        for significand in (1<<63,(1<<63)+1,(1<<64)-1):
            for tail in ((0,) if shift==0 else ((1<<(shift-1))-1,1<<(shift-1),(1<<(shift-1))+1)):
                value=(significand<<shift)+tail
                if value<1<<129:result.add(value)
    return sorted(result)


def global_certificate():
    """Check rational constants in the error derivation in tangent-kernel.md.

    This is a mathematical profile certificate, not formal RTL equivalence or
    original-8087 bit qualification. All arithmetic below is exact rational.
    """
    constants=[row['value'] for row in angle_constants()]
    assert decode_extended(LIMIT)*Q<2*constants[0]
    assert all(constants[i-1]<2*constants[i] for i in range(1,16))
    assert constants[-1]<Q//(1<<16)
    pi_lower=Fraction(certificates()[0xeb]['lower'])
    assert decode_extended(LIMIT)+Fraction(16,Q)<pi_lower/4
    gain=Fraction(1)
    norm_squared=1+Fraction(1,1<<32)
    for index in range(1,17):gain*=1+Fraction(1,1<<index)
    for index in range(1,17):norm_squared*=1+Fraction(1,1<<(2*index))
    assert gain<4
    assert norm_squared<4  # exact reconstructed coordinates have norm <2
    # Taylor bounds give 0<tan(r)-3r/(3-r*r)<r**5/8 for r<2**-16.
    pade_coefficient=Fraction(1,15)/(Fraction(3,4)*2)
    assert pade_coefficient<Fraction(1,8)
    u=Fraction(1,1<<64)
    # 16 constant errors; <128/Q coordinate error; <4096/Q ratio error.
    prepack=Fraction(3,8)*u+Fraction(48+4096,1<<96)
    total=prepack+(1+prepack)*2*u/(1-u)
    tiny=Fraction(1,1<<64)/(2-Fraction(1,1<<64))
    assert total<3*u and tiny<3*u
    return dict(profile='experimental-q128-nearest-coordinates',original_chip_qualified=False,
                full_valid_normal_domain=True,constant_fraction_bits=128,iterations=16,
                coordinate_error_bound='128/2^128',prepack_relative_error_bound=str(prepack),
                packed_ratio_relative_error_bound=str(total),tiny_relative_error_bound=str(tiny),
                published_objective='3/2^64',constant_steps_strictly_less_than_twice_next=True,
                original_67_bit_floating_rounding=False,architectural_exceptions=False)


def physical_transition_angles():
    """Nearest 80-bit neighbors of mathematical atan(2^-i), not chip ROM data."""
    for entry in angle_constants():
        lower=Fraction(int(entry['lower_numerator_hex'],16),int(entry['lower_denominator_hex'],16))
        upper=Fraction(int(entry['upper_numerator_hex'],16),int(entry['upper_denominator_hex'],16))
        center=encode_nearest(lower)
        assert center==encode_nearest(upper)
        for offset in (-1,0,1):yield entry['index'],offset,center+offset
