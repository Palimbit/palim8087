# SPDX-License-Identifier: GPL-3.0-or-later
"""Composed mathematical/specification oracle for memory numeric instructions."""
from itertools import product
from arithmetic_reference import evaluate as arithmetic,number
from compare_reference import evaluate as compare,tag,publish_condition
from load_reference import convert
from special_reference import special_result,INDEFINITE

FORMATS={0xd8:(3,4),0xda:(1,4),0xdc:(4,8),0xde:(0,2)}
OPERATIONS={0:0,1:2,4:1,5:1,6:3,7:3}
SOURCES={0:[0,1,0xffff,0x7fff,0x8000,3,7,0xfffd],
         1:[0,1,0xffffffff,0x7fffffff,0x80000000,3,7,0x12345678],
         3:[0,0x80000000,0x3f800000,0x40400000,0x3fc00000,0x7f800000,0xff800000,0x7fc00001,1,0x7f7fffff],
         4:[0,0x8000000000000000,0x3ff0000000000000,0x4008000000000000,0x3ff8000000000000,
            0x7ff0000000000000,0xfff0000000000000,0x7ff8000000000001,1,0x7fefffffffffffff]}


def evaluate(opcode,raw,source,cw,empty):
    group=(opcode>>3)&7
    fmt,_=FORMATS[opcode>>8]
    b,tb,load_flags,unsupported,_=convert(fmt,source)
    assert not unsupported
    ta=3 if empty else tag(raw)
    masks=cw&63;pc=(cw>>8)&3;rc=(cw>>10)&3;affine=(cw>>12)&1
    comparison=group in [2,3]
    oldcc,oldmask,_,_,_=compare(raw,0,ta,1,1,affine,masks&1,masks&2)
    if empty:
        if comparison:
            cc,mask,flags,_,_=compare(raw,b,3,tb,0,affine,masks&1,masks&2)
            cc,mask=publish_condition(oldcc,oldmask,cc,mask)
            code=0 if masks&1 else 2
            return raw,3,code,flags,group==3 and not code,cc,mask
        return (INDEFINITE,2,0,1,False,0,0) if masks&1 else (raw,3,2,1,False,0,0)
    if load_flags&2 and not masks&2:
        return raw,ta,2,2,False,oldcc if comparison else 0,oldmask if comparison else 0
    if comparison:
        cc,mask,flags,unsupported,_=compare(raw,b,ta,tb,0,affine,masks&1,masks&2)
        cc,mask=publish_condition(oldcc,oldmask,cc,mask)
        code=1 if unsupported else 2 if flags&~masks else 0
        return raw,ta,code,flags,group==3 and code==0,cc,mask
    a=raw
    if group in [5,7]:a,b=b,a
    special=special_result(OPERATIONS[group],a,b,affine,masks&2)
    if special is not None:
        result,result_tag,flags=special
        if load_flags&2 and flags==4:return raw,ta,1,0,False,0,0
        if not flags:flags |= load_flags & 2
        if flags&~masks:return raw,ta,2,flags,False,0,0
        return result,result_tag,0,flags,False,0,0
    result,result_tag,flags,unsupported,_=arithmetic(OPERATIONS[group],a,b,pc,rc,masks)
    if unsupported:return raw,ta,1,0,False,0,0
    flags |= load_flags & 2  # S-69: masked D survives successful ordinary arithmetic.
    return result,result_tag,2 if flags&~masks else 0,flags,False,0,0


def cases():
    one=1<<63
    values=[0,1<<79,number(0,0,one),number(1,0,one),number(0,16383,one),
            number(0,-16382,one),0x7fffc000000000000123,number(0,0,one>>1)]
    seven=number(0,2,7<<61)
    counter=0
    for opcode,(fmt,width) in FORMATS.items():
        for group in range(8):
            # A precision/rounding grid with a recurring finite quotient.
            finite=3 if fmt<3 else 0x40400000 if fmt==3 else 0x4008000000000000
            for pc,rc,masks in product([0,2,3],range(4),[63,31]):
                yield opcode,group,seven,finite,0,(pc<<8)|(rc<<10)|0x80|masks,counter
                counter+=1
            for raw,source,masks in product(values,SOURCES[fmt],[63,62,61,59,0]):
                yield opcode,group,raw,source,0,0x380|masks|((counter%4)<<10)|((counter%2)<<12),counter
                counter+=1
            for source,im in product([SOURCES[fmt][0],SOURCES[fmt][-2],SOURCES[fmt][-3]],range(2)):
                yield opcode,group,seven,source,1,0x3fe|im,counter
                counter+=1


def packed_vectors():
    for opcode,group,a,source,empty,cw,counter in cases():
        fmt,width=FORMATS[opcode]
        # Every shorter source has unrelated bits above the actual format.
        bits=16 if fmt==0 else 32 if fmt in [1,3] else 64
        source|=((0xa5c31e72d4098087 << bits)&((1<<80)-1))
        instruction=(opcode<<8)|((counter%3)<<6)|(group<<3)|(counter%8)
        result,ta,code,flags,pop,cc,mask=evaluate(instruction,a,source,cw,empty)
        packed=0
        for value,n in [(a,80),(instruction,16),(source,80),(cw,16),(empty,1),
                        (result,80),(ta,2),(code,2),(flags,6),(int(pop),1),(cc,4),(mask,4)]:
            assert 0<=value<(1<<n)
            packed=(packed<<n)|value
        yield packed
