# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact rational certificates for the Intel 1987 C-5 original constant profile.

No decimal literals, host floating point, external tables or later x87 oracle.
Positive constants use the chopped 64-bit value selected by C-5's comparison
against 80387 round-to-zero. Conflicting Intel prose is documented separately.
"""
from fractions import Fraction
from functools import lru_cache


def log_interval(x, terms=96):
    # ln(x)=2 sum y^(2k+1)/(2k+1), y=(x-1)/(x+1), x>1.
    y=(x-1)/(x+1)
    lower=2*sum((y**(2*k+1)/ (2*k+1) for k in range(terms)),Fraction())
    tail=2*y**(2*terms+1)/((2*terms+1)*(1-y*y))
    return lower,lower+tail


def atan_interval(x,terms=96):
    # Consecutive alternating partial sums strictly bracket atan(x).
    s=sum(((-1)**k*x**(2*k+1)/(2*k+1) for k in range(terms)),Fraction())
    next_s=s+(-1)**terms*x**(2*terms+1)/(2*terms+1)
    return min(s,next_s),max(s,next_s)


def quotient(a,b):return a[0]/b[1],a[1]/b[0]


@lru_cache(None)
def certificates():
    ln2=log_interval(Fraction(2));ln125=log_interval(Fraction(5,4))
    ln10=tuple(3*ln2[i]+ln125[i] for i in range(2))
    a,b=atan_interval(Fraction(1,5)),atan_interval(Fraction(1,239))
    pi=(16*a[0]-4*b[1],16*a[1]-4*b[0])
    intervals={0xe9:('FLDL2T',quotient(ln10,ln2)),0xea:('FLDL2E',quotient((Fraction(1),Fraction(1)),ln2)),
               0xeb:('FLDPI',pi),0xec:('FLDLG2',quotient(ln2,ln10)),0xed:('FLDLN2',ln2)}
    result={0xe8:dict(name='FLD1',payload=0x3fff8000000000000000),0xee:dict(name='FLDZ',payload=0)}
    for opcode,(name,(lower,upper)) in intervals.items():
        exponent=0
        while lower < Fraction(2)**exponent:exponent-=1
        while upper >= Fraction(2)**(exponent+1):exponent+=1
        scale=Fraction(2)**(63-exponent)
        low=lower*scale;high=upper*scale
        floor=low.numerator//low.denominator
        assert floor==high.numerator//high.denominator and 1<<63<=floor<1<<64
        nearest=(low+Fraction(1,2)).numerator//(low+Fraction(1,2)).denominator
        assert nearest==(high+Fraction(1,2)).numerator//(high+Fraction(1,2)).denominator
        result[opcode]=dict(name=name,payload=((exponent+16383)<<64)|floor,
            lower=str(lower),upper=str(upper),exponent=exponent,significand_floor=f'{floor:016x}',
            nearest_significand=f'{nearest:016x}',nearest_differs=nearest!=floor)
    assert [code for code,row in intervals.items() if not result[code]['nearest_differs']]==[0xe9]
    return result


def constant(opcode):return certificates()[opcode]['payload']
