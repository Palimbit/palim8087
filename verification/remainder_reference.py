# SPDX-License-Identifier: GPL-3.0-or-later
"""Rational complete FPREM oracle, aligned with an Intel D8087-2 (docs/fprem-physical-20261217.md)."""
from fractions import Fraction
import random
from load_reference import encode_normal,decode_extended,power_two
from rounding_reference import PRECISIONS,round_value


def tag(value):
    if value&((1<<79)-1)==0:return 1
    return 2 if (value>>64)&32767 in [0,32767] else 0


def normal(value):return 0<((value>>64)&32767)<32767 and bool(value&(1<<63))


def condition(quotient,previous,valid):
    # The chip writes C3=Q1, C1=Q0 and C0=Q2 for every complete reduction,
    # also below quotient 4: Intel table 4b's carried history is not seen.
    del previous,valid
    return ((quotient>>1)&1)<<3 | (quotient&1)<<1 | ((quotient>>2)&1),15


def evaluate(a,b,ta,tb,previous,valid,um,dm=1,im=1,*,precision=3,rounding=0):
    zero=a&((1<<79)-1)==0
    def category(value):
        exp=(value>>64)&32767;sig=value&((1<<64)-1)
        if value&((1<<79)-1)==0:return 'zero'
        if exp==32767:return 'inf' if sig==1<<63 else 'nan'
        if exp==0:return 'denormal'
        return 'normal' if sig>>63 else 'unnormal'
    ca,cb=category(a),category(b)
    expected_tag=lambda c:1 if c=='zero' else 2 if c in ['inf','nan','denormal'] else 0
    invalid=(0xffffc000000000000000,2,1,0,0,0,0)
    # A denormal ST(0) with D unmasked traps before an empty ST(1) is seen.
    if ta==2 and not dm and ca=='denormal':return 0,3,2,0,0,0,0
    if 3 in [ta,tb]:return invalid
    if ta!=expected_tag(ca) or tb!=expected_tag(cb):return 0,3,0,1,0,0,0
    if not dm and 'denormal' in [ca,cb]:return 0,3,2,0,0,0,0
    if 'nan' in [ca,cb]:
        values=[v for v,c in [(a,ca),(b,cb)] if c=='nan']
        if len(values)==2 and (a^b)==1<<79:return 0,3,0,1,0,0,0
        return max(values,key=lambda v:v&((1<<79)-1)),2,1,0,0,0,0
    if ca=='inf' or cb in ['zero','denormal','unnormal']:
        if ca=='inf' or cb in ['denormal','unnormal']:return invalid[0],2,3 if cb=='denormal' else 1,0,0,4,0
        return invalid
    denormal_flags=0
    if ca=='denormal' and not a&(1<<63) and cb in ('normal','inf'):
        a|=1<<64
        ca='unnormal'
        denormal_flags=2
    if ca=='unnormal':
        av=decode_extended(a)
        if not av:
            if cb not in ('normal','inf'):
                return 0,3,0,1,0,0,0
            gap=(a>>64&0x7fff)-(b>>64&0x7fff)
            return a & (1<<79),1,0,0,4 if gap>=64 else 0,4,0
        if abs(av)<power_two(-16382):
            # The chip rounds a tiny dividend at the PC width (issue #2).
            if cb not in ('normal','inf'):return 0,3,0,1,0,0,0
            if um:
                if precision not in PRECISIONS:
                    return 0,3,0,1,0,0,0
                scaled=abs(av)/power_two(-16382)
                rounded,carry,inexact,_=round_value(scaled,a>>79,precision,rounding)
                assert not carry and rounded<=1<<63
                flags=denormal_flags|(16 if rounding in (0,3) else 0)|(inexact<<5)
                return ((a>>79)<<79)|rounded,2 if rounded else 1,flags,0,0,4,0
            return encode_normal(av*power_two(24576)),0,16|denormal_flags,0,0,4,0
        a=encode_normal(av);ca='normal'
        assert decode_extended(a)==av
    if cb=='inf' and ca in ['normal','zero']:
        cc,cm=condition(0,previous,valid);return a,1 if zero else 0,0,0,cc,cm,0
    if ca not in ['normal','zero'] or cb!='normal':return 0,3,0,1,0,0,0
    av,bv=decode_extended(a),decode_extended(b)
    if abs(av)<abs(bv):
        cc,cm=condition(0,previous,valid)
        # Equal exponents go through one reduction step with quotient 0.
        same=not zero and (a>>64&32767)==(b>>64&32767)
        return a,1 if zero else 0,0,0,cc,cm,2 if same else 0
    gap=((a>>64)&32767)-((b>>64)&32767)
    partial=gap>=64
    if partial:bv*=power_two(gap-63)
    ratio=av/bv;quotient=abs(ratio.numerator)//ratio.denominator
    signed_q=-quotient if ratio<0 else quotient
    remainder=av-signed_q*bv
    assert abs(remainder)<abs(bv) and (not remainder or (remainder<0)==(av<0))
    cc,cm=condition(quotient,previous,valid);flags=0;settle=0
    if partial:cc|=4;cm=4
    if not remainder:data=(a>>79)<<79;result_tag=1;leading=0
    else:
        raw=abs(remainder)/power_two((((a>>64)&32767)-63 if partial else ((b>>64)&32767))-16383-63)
        assert raw.denominator==1 and 0<raw<1<<64
        leading=64-int(raw).bit_length()
        if abs(remainder)<power_two(-16382):
            flags=16
            if um:
                denormal=abs(remainder)/power_two(-16445)
                assert denormal.denominator==1 and 0<denormal<1<<63
                data=((a>>79)<<79)|int(denormal);result_tag=2
                # One step per place down to the denormal grid.
                settle=1-((((a>>64)&32767)-63 if partial else (b>>64)&32767)-leading)
            else:data=encode_normal(remainder*power_two(24576));result_tag=0
        else:data=encode_normal(remainder);result_tag=0
    return data,result_tag,flags,0,cc,cm,(63 if partial else gap)+leading+2+settle


def preparation_steps(a,um):
    """Steps PREPARE and ALIGN take beyond the first, one place per step."""
    exp=(a>>64)&32767;sig=a&((1<<64)-1)
    if not sig:return 0
    lz=64-sig.bit_length()
    canonical_denormal=exp==0 and not sig>>63
    working=exp|canonical_denormal
    normal=working-lz
    gradual=((0<exp<32767) or canonical_denormal) and normal<1 and um
    return lz+(2-normal if gradual else 0)


def encode(v):return encode_normal(Fraction(v)) if v else 0


def inputs():
    # Every prior CC pattern and validity pattern, including unknown inherited
    # bits, across small quotient categories and all operand sign combinations.
    for q in [0,1,2,3,4,7,8,15]:
        for signs in range(4):
            a=encode(Fraction(4*q+3,4))|((signs&1)<<79);b=encode(1)|((signs>>1)<<79)
            for previous in range(16):
                for valid in range(16):yield a,b,0,0,previous,valid,1
    # C-5 documents incorrect quotient flags here on some silicon; the
    # measured D8087-2 reports them correctly, as these vectors require.
    for q in [65,66,4097,4098,262145,262146]:
        for signs in range(4):
            for previous in range(16):
                for valid in [0,15]:
                    yield encode(Fraction(4*q+3,4))|((signs&1)<<79),encode(1)|((signs>>1)<<79),0,0,previous,valid,1
    # Every possible nonzero unnormal leading-zero count, representation
    # boundaries, signs, normal moduli and U modes. Exact values drive the
    # oracle, independently of the RTL normalization circuit.
    for leading in range(1,64):
        for exponent in [leading+1,16383,32766]:
            for tail in [0,1]:
                for modulus in [encode(1),encode(3),(1<<64)|(1<<63)]:
                    for signs in range(4):
                        for um in range(2):
                            sig=(1<<(63-leading))|tail
                            yield (exponent<<64)|sig|((signs&1)<<79),modulus|((signs>>1)<<79),0,0,signs*3,15,um
    # Valid unnormals below minimum normal still have exact, representable
    # denormal values. Every leading-zero count, critical exponent region,
    # both U masks, both D masks, signs and two normal moduli are exercised.
    for leading in range(1,64):
        for exponent in sorted({1,max(1,leading//2),leading}):
            for tail in [0,1]:
                for modulus in [encode(1),(1<<64)|(1<<63)]:
                    for signs in range(4):
                        for um in range(2):
                            for dm in range(2):
                                yield (exponent<<64)|(1<<(63-leading))|tail|((signs&1)<<79),modulus|((signs>>1)<<79),0,0,signs*3,15,um,dm,1
    # Infinity selects the raw register word for an unnormal or pseudo-zero.
    for exponent,sig in [(1,0),(32766,0),*((e,1) for e in (1,63,64,32766)),
                         (1,(1<<63)-1),(2,1<<62)]:
        for signs in range(4):
            a=exponent<<64|sig|((signs&1)<<79)
            b=0x7fff8000000000000000|((signs>>1)<<79)
            for previous in range(16):
                for um in range(2):
                    yield a,b,0,2,previous,15,um
    for exponent in (1,64,65,66,128,129,130,32766):
        for signs in range(4):
            a=exponent<<64|((signs&1)<<79)
            b=65<<64|1<<63|((signs>>1)<<79)
            for previous in range(16):
                for um in range(2):
                    yield a,b,0,0,previous,15,um
    rng=random.Random(0x8087f8)
    for gap in [-32765,-65,-1,0,1,2,3,31,62,63,64,65,1000,32765]:
        base=16383 if abs(gap)<16000 else 1 if gap>=0 else 32766
        for _ in range(36):
            ea=base+gap;eb=base
            if not 1<=ea<=32766:ea=1 if gap<0 else 32766;eb=ea-gap
            a=(rng.randrange(2)<<79)|(ea<<64)|rng.randrange(1<<63,1<<64)
            b=(rng.randrange(2)<<79)|(eb<<64)|rng.randrange(1<<63,1<<64)
            yield a,b,0,0,rng.randrange(16),rng.randrange(16),rng.randrange(2)
    for exponent in [1,2,3,63,64,0x3fff,0x7ffe]:
        for tail in [0,1,2,3,0x12345,(1<<62)-1]:
            for signs in range(4):
                a=(exponent<<64)|(1<<63)|tail|((signs&1)<<79)
                b=(exponent<<64)|(1<<63)|((signs>>1)<<79)
                for um in range(2):yield a,b,0,0,signs*3,15,um
    values=[0,1<<79,1,1<<63,0x3fff4000000000000000,0x40000000000000000000,
            encode(1),encode(-3),0x7fff8000000000000000,0xffff8000000000000000,
            0x7fffc000000000000123,0xffffc000000000000123,
            0x7fff8000000000000001,0xffff8000000000000001]
    for a in values:
        for b in values:
            for ta,tb in [(tag(a),tag(b)),(3,tag(b)),(tag(a),3)]:
                for dm in range(2):
                    for im in range(2):yield a,b,ta,tb,13,15,1,dm,im


def pack(args,*,precision=3,rounding=0):
    a,b,ta,tb,previous,valid,um,dm,im=(*args,1,1) if len(args)==7 else args
    result=list(evaluate(a,b,ta,tb,previous,valid,um,dm,im,precision=precision,rounding=rounding))
    result[6]+=preparation_steps(a,um)
    out=(precision<<2)|rounding
    for value,width in [(a,80),(b,80),(ta,2),(tb,2),(previous,4),(valid,4),(um,1),(dm,1),(im,1),
                        (result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],4),(result[5],4),(result[6],8)]:
        out=(out<<width)|value
    return out


def packed_vectors():return [pack(args) for args in inputs()]


def packed_slice_vectors():
    result=[]
    for i,args in enumerate(inputs()):
        if i%7==0 or args[0]>>64&32767 in [1,2,3,63,64] or args[2]==3 or args[3]==3:
            result.append(pack(args,precision=i&3,rounding=i>>2&3))
    return result
