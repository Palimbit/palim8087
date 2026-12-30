# SPDX-License-Identifier: GPL-3.0-or-later
"""Own certified mathematical intervals, not an 8087 implementation profile.

Bound (2**x-1)/x to avoid cancellation and underflow in the reference itself.
All operations are integer/Fraction; no host float, libm or native x87 oracle.
"""
from fractions import Fraction
from functools import lru_cache

LIMIT=0x3ffe8000000000000000
MIN_EXP=-16382
PRECISIONS={0:24,2:53,3:64}


def ceil_div(n,d):return -(-n//d)


@lru_cache(None)
def ln2_words(bits=192):
    if bits<128:raise ValueError('at least 128 certificate bits')
    count=bits//3+16
    lower=2*sum((Fraction(1,(2*k+1)*3**(2*k+1)) for k in range(count)),Fraction())
    tail=Fraction(9,4*(2*count+1)*3**(2*count+1))
    scale=1<<bits;lo=lower*scale;hi=(lower+tail)*scale
    floor=lo.numerator//lo.denominator
    assert floor==hi.numerator//hi.denominator
    return floor,floor+1


def canonical(raw):
    return raw in [0,1<<79] or (0<raw<=LIMIT and (raw>>64)>0 and bool(raw&(1<<63)))


@lru_cache(None)
def relative_bounds(raw,bits=192):
    if not canonical(raw):raise ValueError('original normalized positive domain plus signed zero only')
    a,b=ln2_words(bits);scale=1<<bits
    if raw in [0,1<<79]:return a,b,bits,1
    exponent=(raw>>64)-16383;sig=raw&((1<<64)-1)
    denominator=1<<(bits+63-exponent)
    low_term,high_term=a,b;low_sum,high_sum=a,b
    assert b<scale and exponent<=-1
    for n in range(1,129):
        divisor=denominator*(n+1)
        low_next=low_term*a*sig//divisor
        high_next=ceil_div(high_term*b*sig,divisor)
        # ln(2)*x/(n+2) < 1/2. Entire omitted tail <= 2*next term.
        if 2*high_next <= low_sum>>(bits-64):
            return low_sum,high_sum+2*high_next,bits,n
        low_term,high_term=low_next,high_next
        low_sum+=low_term;high_sum+=high_term
    raise ArithmeticError('interval convergence watchdog')


def pack_positive(integer,power,rc=0):
    """Exact mathematical full64 format rounding, including gradual underflow."""
    if integer==0:return 0
    exponent=integer.bit_length()-1+power
    target=max(exponent,MIN_EXP);distance=target-63-power
    if distance<=0:rounded=integer<<(-distance)
    else:
        rounded=integer>>distance;remainder=integer-(rounded<<distance)
        if rc==0:
            half=1<<(distance-1)
            rounded+=int(remainder>half or (remainder==half and rounded&1))
        elif rc==2:rounded+=int(bool(remainder))
        elif rc not in [1,3]:raise ValueError('rounding selector')
    if rounded>=1<<64:rounded>>=1;target+=1
    biased=target+16383 if rounded>=1<<63 else 0
    if biased>=32767:raise OverflowError('outside reference finite output')
    return (biased<<64)|rounded


def ideal(raw,rc=0,bits=192):
    if raw in [0,1<<79]:return raw
    lo,hi,width,_=relative_bounds(raw,bits);sig=raw&((1<<64)-1)
    power=(raw>>64)-16383-63-width
    lower=pack_positive(sig*lo,power,rc);upper=pack_positive(sig*hi,power,rc)
    if lower!=upper:
        if bits>=384:raise ArithmeticError('rounding not certified by interval')
        return ideal(raw,rc,bits+64)
    return lower


def rank(raw):
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw>>79 or exponent==32767:raise ValueError('positive finite output required')
    if exponent and not sig>>63:raise ValueError('canonical neighbor rank requires normalized fraction')
    if not exponent and sig>>63:raise ValueError('canonical neighbor rank excludes pseudo-denormals')
    return (exponent-1)*(1<<63)+sig if exponent else sig


def encoding(raw):
    exponent=(raw>>64)&32767;sig=raw&((1<<64)-1)
    if raw&((1<<79)-1)==0:return 'zero'
    if exponent==32767:return 'special'
    if exponent==0:return 'pseudo-denormal' if sig>>63 else 'denormal'
    return 'normal' if sig>>63 else 'unnormal' if sig else 'pseudo-zero'


def compare(raw,output):
    nearest=ideal(raw)
    if raw in [0,1<<79]:
        return dict(ideal_rne64=f'{nearest:020X}',output_encoding=encoding(output),zero_sign_matches=raw==output,numeric_zero=output&((1<<79)-1)==0)
    lo,hi,bits,terms=relative_bounds(raw)
    if output>>79 or ((output>>64)&32767)==32767:raise ValueError('unexpected nonfinite/negative output')
    ei=(raw>>64)-16383;eo=max((output>>64)-16383,MIN_EXP)
    ratio=Fraction(output&((1<<64)-1),raw&((1<<64)-1))*Fraction(2)**(eo-ei)
    lower,upper=Fraction(lo,1<<bits),Fraction(hi,1<<bits)
    distance=max(abs(ratio-lower),abs(ratio-upper))
    error_upper=distance/lower*(1<<64)
    error_lower=Fraction(0) if lower<=ratio<=upper else min(abs(ratio-lower),abs(ratio-upper))/upper*(1<<64)
    kind=encoding(output)
    return dict(ideal_rne64=f'{nearest:020X}',output_encoding=kind,rne_neighbor_distance=rank(output)-rank(nearest) if kind in ['normal','denormal','zero'] else None,
        relative_error_units64_lower=str(error_lower),relative_error_units64_upper=str(error_upper),
        relative_error_less_than_three=error_upper<3,series_terms=terms)
