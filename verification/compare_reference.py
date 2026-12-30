# SPDX-License-Identifier: GPL-3.0-or-later
"""Original-8087 comparison/FXAM expectations, with explicit CC validity."""
from itertools import product
import random
from load_reference import decode_extended
from special_reference import classify
from arithmetic_reference import number


def evaluate(a,b,ta,tb,examine,affine,im,dm):
    ca,cb=classify(a),classify(b)
    if examine:
        if ta==3:
            return 9,9,0,0,0
        types={'zero':8,'normal':4,'infinity':5,'nan':1,'denormal':12,'unnormal':0}
        return (8 if ta==1 else types[ca])|((a>>79)<<1),15,0,0,0
    if ta==3 or tb==3:
        return 9,9 if im else 0,1,0,0
    reduced=lambda raw,c:c in ['denormal','unnormal'] and (raw&((1<<64)-1))!=0
    has_reduced=reduced(a,ca) or reduced(b,cb)
    if has_reduced and not dm:
        return 0,0,2,0,0
    if 'nan' in [ca,cb] or (not affine and ([ca,cb].count('infinity')==1)):
        return 9,9 if im else 0,1,0,0
    if ca==cb=='infinity' and not affine:
        return 8,9,0,0,0
    if any(((raw>>64)&32767)==0 and raw&(1<<63) for raw in [a,b]):
        return 0,0,0,1,0
    if ca==cb=='infinity':
        relation=0 if a>>79==b>>79 else -1 if a>>79 else 1
    elif ca=='infinity':
        relation=-1 if a>>79 else 1
    elif cb=='infinity':
        relation=1 if b>>79 else -1
    else:
        av,bv=decode_extended(a),decode_extended(b)
        relation=(av>bv)-(av<bv)
    shifts=[]
    for raw in [a,b]:
        sig=raw&((1<<64)-1);exp=((raw>>64)&32767) or 1
        shifts.append(min(64-sig.bit_length(),exp-1) if sig else 0)
    return 8 if relation==0 else 1 if relation<0 else 0,9,2 if has_reduced else 0,0,max(shifts)+1


def tag(raw):
    c=classify(raw)
    return 1 if c=='zero' else 2 if c in ['denormal','infinity','nan'] else 0


def publish_condition(previous,previous_valid,value,written,examine=False):
    """1981 S-98 X means unaffected; empty FXAM has unqualified fields."""
    if not written:return previous,previous_valid
    result=(previous&~written)|(value&written)
    return result,written if examine else previous_valid|written


def encodings():
    groups=[(0xd8d0,0),(0xd8d8,1),(0xdcd0,0),(0xdcd8,1),(0xded0,1)]
    rows=[(base+i,False,False,pops,i) for base,pops in groups for i in range(8)]
    return rows+[(0xded9,False,False,2,1),(0xd9e4,False,True,0,4),(0xd9e5,True,False,0,5)]


def primitive_vectors():
    one=1<<63
    values=[n|(s<<79) for n,s in product([0,0x3fff8000000000000000,0x7fff8000000000000000,
                                         0x7fffc000000000000123,1,0x3fff4000000000000000,
                                         0x40000000000000000000,0x3fff0000000000000001],range(2))]
    for a,b,affine,im,dm in product(values,values,range(2),range(2),range(2)):
        yield a,b,tag(a),tag(b),0,affine,im,dm
    for a,empty in product(values,range(2)):
        yield a,0,3 if empty else tag(a),1,1,0,1,1
    for a,b,im in product([values[0],values[2]],[values[1],values[3]],range(2)):
        yield a,b,3,tag(b),0,0,im,1
        yield a,b,tag(a),3,0,0,im,1
    rng=random.Random(0x8087c0)
    for _ in range(2048):
        a=number(rng.randrange(2),rng.randrange(-16382,16384),rng.getrandbits(64))
        b=number(rng.randrange(2),rng.randrange(-16382,16384),rng.getrandbits(64))
        yield a,b,0,0,0,rng.randrange(2),rng.randrange(2),rng.randrange(2)


def packed_vectors():
    for a,b,ta,tb,exam,affine,im,dm in primitive_vectors():
        cc,mask,flags,unsupported,cycles=evaluate(a,b,ta,tb,exam,affine,im,dm)
        packed=0
        for value,width in [(a,80),(b,80),(ta,2),(tb,2),(exam,1),(affine,1),(im,1),(dm,1),
                            (cc,4),(mask,4),(flags,6),(unsupported,1),(cycles,7)]:
            assert 0<=value<(1<<width)
            packed=(packed<<width)|value
        yield packed


def sequence_vectors(initial):
    for opcode,exam,test,pops,index in encodings():
        for top in range(8):
            slot=(top+index)%8
            for empty,im,affine in product(sorted({0,1<<top,1<<slot}),range(2),range(2)):
                tags=[3 if empty&(1<<i) else 0 for i in range(8)]
                oldcc,oldmask,_,_,_=evaluate(initial[top],0,tags[top],1,1,affine,im,1)
                cc,mask,flags,unsupported,_=evaluate(initial[top],0 if test or exam else initial[slot],
                                                     tags[top],1 if test or exam else tags[slot],exam,affine,im,1)
                assert not unsupported
                code=2 if flags&~(62|im) else 0
                new_top=top
                if not code:
                    for _ in range(pops):tags[new_top]=3;new_top=(new_top+1)%8
                cc,mask=publish_condition(oldcc,oldmask,cc,mask,exam)
                packed=0
                for value,width in [(opcode,16),(top,3),(empty,8),(0x3fe|im|(affine<<12),16),
                                    (new_top,3),(sum(t<<(2*i) for i,t in enumerate(tags)),16),
                                    (flags,6),(code,2),(cc,4),(mask,4)]:packed=(packed<<width)|value
                yield packed
