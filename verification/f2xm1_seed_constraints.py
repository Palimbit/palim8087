# SPDX-License-Identifier: GPL-3.0-or-later
"""Integer research instrument for seed hypotheses, not original NDP controls.

Coefficient uses a 128-bit analysis grid. Outer inverse bounds enclose every
real coefficient admitted by each RNE64 output cell; an empty intersection
rejects the model family, rather than just one sampled constant.
"""
from f2xm1_reference import ln2_words

SCALE=128
CENTER=ln2_words()[0]>>(192-SCALE)
FAMILIES=[(0,'exact')]+[(bits,mode) for bits in [64,67,68] for mode in ['floor','nearest','ceil','odd']]+[(67,'fixed-floor'),(67,'fixed-low-jam')]


def encode_ratio(numerator,denominator):
    assert numerator>0 and denominator>0
    exponent=numerator.bit_length()-denominator.bit_length()
    if exponent>=0:
        if numerator<denominator<<exponent:exponent-=1
    elif numerator<<(-exponent)<denominator:exponent-=1
    shift=63-exponent
    assert shift>=0
    sig,remainder=divmod(numerator<<shift,denominator)
    sig+=int(2*remainder>denominator or (2*remainder==denominator and sig&1))
    if sig>=1<<64:sig>>=1;exponent+=1
    assert 0<exponent+16383<32767 and 1<<63<=sig<1<<64
    return ((exponent+16383)<<64)|sig


def seed(raw,coefficient=CENTER,bits=0,mode='exact',numerator_bits=0,denominator_bits=0,denominator_mode='floor',coordinate_scale=1):
    biased=raw>>64;sig=raw&((1<<64)-1)
    if not 16320<=biased<=16366 or not sig>>63:raise ValueError('positive normal -63..-17 research interval')
    if not (1<<127)<=coefficient<=1<<128:raise ValueError('analysis coefficient must be in [1/2,1]')
    product=sig*coefficient;exponent=biased-16383
    if bits:
        drop=(192 if mode.startswith('fixed-') else product.bit_length())-bits
        whole,remainder=divmod(product,1<<drop)
        if mode=='nearest':whole+=int(remainder>(1<<(drop-1)) or (remainder==(1<<(drop-1)) and whole&1))
        elif mode=='ceil':whole+=bool(remainder)
        elif mode=='odd':whole|=int(bool(remainder))
        elif mode not in ['floor','fixed-floor','fixed-low-jam']:raise ValueError('unknown analysis quantizer')
        product=whole<<drop
        if mode=='fixed-low-jam':product|=int(bool(remainder))
    # v=x*c/2, with x=sig*2^(exponent-63), c=coefficient*2^-128.
    power=192-exponent;one=1<<power
    numerator=6*product*one;denominator=3*one*one-3*product*one+product*product
    def quantized_coordinate(integer,bits,mode):
        exponent=integer.bit_length()-coordinate_scale.bit_length()
        if integer<coordinate_scale<<exponent:exponent-=1
        step=coordinate_scale<<(exponent-bits+1);whole,remainder=divmod(integer,step)
        if mode=='nearest':whole+=int(2*remainder>step or (2*remainder==step and whole&1))
        elif mode=='ceil':whole+=bool(remainder)
        elif mode=='odd':whole|=int(bool(remainder))
        elif mode!='floor':raise ValueError('unknown coordinate quantizer')
        return whole*step
    if numerator_bits:numerator=quantized_coordinate(numerator,numerator_bits,'floor')
    if denominator_bits:denominator=quantized_coordinate(denominator,denominator_bits,denominator_mode)
    return encode_ratio(numerator,denominator)


def inverse_outer(raw,result,bits=0,mode='exact',**controls):
    # F(v)=6v/(3-3v+v^2) is increasing for v<sqrt(3).
    # All our quantizers and RNE64 are monotone. v<2^-17 here.
    low=CENTER-(1<<72);high=CENTER+(1<<72);cache={}
    def value(c):
        if c not in cache:cache[c]=seed(raw,c,bits,mode,**controls)
        return cache[c]
    assert value(low)<result<value(high),'narrow inverse bracket must enclose the output cell'
    def boundary(strict):
        lo,hi=low,high
        while hi-lo>1:
            middle=(lo+hi)//2;v=value(middle)
            if v>result or (not strict and v==result):hi=middle
            else:lo=middle
        assert value(lo)<result if not strict else value(lo)<=result
        assert value(hi)>=result if not strict else value(hi)>result
        return lo,hi
    lower_lo,lower_hi=boundary(False);upper_lo,upper_hi=boundary(True)
    # Open/closed ties are deliberately relaxed OUTWARD. No false rejection
    # can be inferred merely from a gap between points on the analysis grid.
    return dict(lower=lower_lo,upper=upper_hi,lower_bracket=[lower_lo,lower_hi],
        upper_bracket=[upper_lo,upper_hi],grid_bits=SCALE,evaluations=len(cache))
