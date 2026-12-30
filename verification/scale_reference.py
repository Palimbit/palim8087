# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact-rational FSCALE expectations for an explicitly bounded 8087 domain."""
from fractions import Fraction
from load_reference import encode_normal,decode_extended,power_two,convert
from scale_denormal_finite_reference import evaluate as finite_denormal
from scale_denormal_range_reference import evaluate_range


def normal_or_zero(v):
    return not v&((1<<79)-1) or (0<((v>>64)&32767)<32767 and bool(v&(1<<63)))


def gradual_underflow(exact,pc,rc):
    trailing={0:40,2:11,3:0}[pc]
    units=abs(exact)/power_two(-16445+trailing)
    integer=int(units)
    inexact=units!=integer
    bump=round(units)!=integer if rc==0 else inexact and rc==(1 if exact<0 else 2)
    return (integer+bump)<<trailing,inexact,bump


def scale(a,b,masks,rc=0,pc=3):
    if not normal_or_zero(a) or not normal_or_zero(b):return 0,3,0,True
    factor=decode_extended(b)
    if not -32768<=factor<32768 or (factor and abs(factor)<1):return 0,3,0,True
    integer=(abs(factor.numerator)//factor.denominator)*(-1 if factor<0 else 1)
    value=decode_extended(a)
    if not value:return a,1,0,False
    exact=value*power_two(integer)
    absolute=abs(exact)
    true_exponent=absolute.numerator.bit_length()-absolute.denominator.bit_length()
    if absolute<power_two(true_exponent):true_exponent-=1
    flags=0
    if true_exponent>16383:
        if masks&1:
            infinity=rc in [0,3] or (rc==1 and value<0) or (rc==2 and value>0)
            data=(int(value<0)<<79)|((32767 if infinity else 32766)<<64)|((1<<63) if infinity else (1<<64)-1)
            return data,2 if infinity else 0,32 if rc in [1,2] else 40,False
        exact/=power_two(24576);flags=8
    elif true_exponent < -16382:
        if masks&2:
            if pc==1:return 0,3,0,True
            sig,inexact,_=gradual_underflow(exact,pc,rc)
            assert 0<=sig<=1<<63
            data=(int(value<0)<<79)|sig
            flags=(16 if rc in (0,3) else 0)|(32 if inexact else 0)
            return data,2 if sig else 1,flags,False
        exact*=power_two(24576);flags=16
    if not power_two(-16382)<=abs(exact)<power_two(16384):
        assert flags in (8,16)
        corrected=true_exponent+16383+(24576 if flags==16 else -24576)
        word=(corrected % (1<<16)) | (a>>64 & 0x8000)
        return (word<<64)|(a&((1<<64)-1)),0,flags,False
    return encode_normal(exact),0,flags,False


def encode(v):return encode_normal(Fraction(v)) if v else 0


def edge_inputs():
    for exponent in [1,2,0x3fff,0x7ffd,0x7ffe]:
        for sig in [1<<63,(1<<63)+1,(1<<64)-1]:
            for sign in range(2):
                a=(sign<<79)|(exponent<<64)|sig
                for n in [-32768,-32767,-24577,-24576,-16384,-16383,-16382,-65,-64,-1,0,1,63,64,16383,16384,24575,24576,32767]:
                    for masks in range(4):yield a,encode(n),masks
    specials=[0,1<<79,1,1<<63,0x3fff4000000000000000,0x40000000000000000000,
              0x7fff8000000000000000,0x7fffc000000000000123]
    factors=[encode(v) for v in [0,1,-1,Fraction(3,2),Fraction(-3,2),Fraction(1,2),Fraction(-1,2),
                                   Fraction(65535,2),Fraction(-65535,2),-32768,32768,Fraction(-65537,2)]]+specials
    for a in specials+[encode(3),encode(-7)]:
        for b in factors:
            for masks in range(4):yield a,b,masks


def pack(a,b,masks,rc=0,pc=3):
    result,tag,flags,unsupported=scale(a,b,masks,rc,pc)
    out=a
    for v,width in [(b,80),(masks,2),(rc,2),(result,80),(tag,2),(flags,6),(int(unsupported),1)]:out=(out<<width)|v
    return out


def packed_vectors():
    # Exercise every signed-word scale, choosing source exponents to reach
    # representable normal results wherever possible, plus all boundary modes.
    for n in range(-32768,32768):
        exponent=max(1,min(32766,16383-n))
        a=((n&1)<<79)|(exponent<<64)|((1<<63)|((n*0x9e3779b97f4a7c15)&((1<<63)-1)))
        yield pack(a,encode(n),3)
    for args in edge_inputs():
        for rc in range(4):yield pack(*args,rc)
    # Cover every extreme adjusted exponent. Alternate source sign and use
    # edge_inputs for the crossed modes at both signs.
    for total in (*range(-32767,-24575),*range(57343,65534)):
        exponent=min(32766,total+32768) if total<1 else max(1,total-32767)
        sig=(1<<63)|((total*0x9e3779b97f4a7c15)&((1<<63)-1))
        a=((total&1)<<79)|(exponent<<64)|sig
        yield pack(a,encode(total-exponent),1 if total<1 else 2,total&3)


def canonical_nan_result(a,b):
    def category(v):
        e=(v>>64)&32767;fraction=v&((1<<63)-1);integer=(v>>63)&1
        return 'nan' if e==32767 and integer and fraction else 'infinity' if e==32767 and integer and not fraction else 'normal' if 0<e<32767 and integer else 'other'
    ca,cb=category(a),category(b)
    if ca==cb=='nan':
        if a^b==1<<79:return None
        return max([a,b],key=lambda v:v&((1<<79)-1))
    if ca in ['normal','infinity'] and cb=='nan':return b
    if ca=='nan' and cb=='infinity':return a
    if ca=='nan' and cb=='normal':
        factor=decode_extended(b)
        if -32768<=factor<32768 and abs(factor)>=1:return a
    return None


def canonical_denormal_nan_result(a,b):
    denormal=lambda v:((v>>63)&65535)==0 and bool(v&((1<<63)-1))
    nan=lambda v:((v>>64)&32767)==32767 and bool(v&(1<<63)) and bool(v&((1<<63)-1))
    if denormal(a) and nan(b):return b,3
    if nan(a) and denormal(b):return a,3
    return None


def canonical_infinity_result(a,b):
    inf=lambda v:(v&((1<<79)-1))==0x7fff8000000000000000
    normal=lambda v:0<((v>>64)&32767)<32767 and bool(v&(1<<63))
    if inf(b) and (inf(a) or normal(a)):return 0xffffc000000000000000,1
    if inf(a) and normal(b):
        factor=decode_extended(b)
        if -32768<=factor<32768 and abs(factor)>=1:return a,0
    return None


def packed_slice_vectors():
    # Retain all range-mask boundaries. Mirror the CW precision from scale_slice_tb.
    for index,args in enumerate(edge_inputs()):
        for rc in range(4):
            a,b,masks=args
            if not a&((1<<79)-1) or not b&((1<<79)-1):
                # Coherent tags from FLD80. The independent tag/image matrix
                # additionally exercises contradictory FRSTOR tag payloads.
                result,tag,flags,unsupported=a,convert(5,a)[1],0,False
                out=a
                for value,width in [(b,80),(masks,2),(rc,2),(result,80),(tag,2),(flags,6),(int(unsupported),1)]:
                    out=(out<<width)|value
                yield out
            elif (finite := finite_denormal(a,b,convert(5,a)[1],convert(5,b)[1],2))[3]==0:
                result,tag,flags,_=finite
                out=a
                for value,width in [(b,80),(masks,2),(rc,2),(result,80),(tag,2),(flags,6),(0,1)]:out=(out<<width)|value
                yield out
            elif (ranged := evaluate_range(a,b,convert(5,a)[1],convert(5,b)[1],
                                            0xe7 | masks<<3 | (index&3)<<8 | rc<<10)) is not None:
                result,tag,flags,_=ranged
                out=a
                for value,width in [(b,80),(masks,2),(rc,2),(result,80),(tag,2),(flags,6),(0,1)]:out=(out<<width)|value
                yield out
            elif canonical_denormal_nan_result(a,b) is not None:
                result,flags=canonical_denormal_nan_result(a,b);out=a
                for value,width in [(b,80),(masks,2),(rc,2),(result,80),(2,2),(flags,6),(0,1)]:out=(out<<width)|value
                yield out
            elif canonical_nan_result(a,b) is not None:
                out=a
                for value,width in [(b,80),(masks,2),(rc,2),(canonical_nan_result(a,b),80),(2,2),(1,6),(0,1)]:out=(out<<width)|value
                yield out
            elif canonical_infinity_result(a,b) is not None:
                result,flags=canonical_infinity_result(a,b);out=a
                for value,width in [(b,80),(masks,2),(rc,2),(result,80),(2,2),(flags,6),(0,1)]:out=(out<<width)|value
                yield out
            else:yield pack(*args,rc,index&3)
