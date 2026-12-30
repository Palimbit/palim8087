# SPDX-License-Identifier: GPL-3.0-or-later
"""Rational FBSTP software profile derived from guarded E8087 observations."""
from fractions import Fraction as F

from load_reference import decode_extended

DECIMAL_MODULUS=10**18
BINARY_MODULUS=1<<79
UNIT=F(DECIMAL_MODULUS,BINARY_MODULUS)


def magnitude(raw):
    x=abs(decode_extended(raw))
    biased=x+F(1,2)
    if biased>=DECIMAL_MODULUS:
        return None
    q=biased//UNIT
    first_digit_word=8*(q+q//4)
    return first_digit_word*10**17//BINARY_MODULUS


def boundary(integer):
    """Real argument crossing to a new magnitude, before encoding as binary80."""
    if not 1<=integer<=DECIMAL_MODULUS:
        raise ValueError('decimal boundary outside range')
    if integer==DECIMAL_MODULUS:
        return F(integer)-F(1,2)
    q=-(-integer//UNIT)
    if 8*(q+q//4)*10**17<integer*BINARY_MODULUS:
        q+=1
    assert 8*(q+q//4)*10**17>=integer*BINARY_MODULUS
    return q*UNIT-F(1,2)


def packed_bcd(raw):
    result=magnitude(raw)
    if result is None:
        return None
    return (raw&(1<<79))|int(f'{result:018d}',16)
