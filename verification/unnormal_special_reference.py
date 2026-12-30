# SPDX-License-Identifier: GPL-3.0-or-later
"""Intel S-25/26/27 bounded unnormal special cases; no physical chip answers."""
from itertools import product
import json
from pathlib import Path
from arithmetic_reference import evaluate as arithmetic
from special_reference import special_result, packed_vectors as legacy_vectors
from load_reference import convert
from memory_reference import evaluate as memory, FORMATS, OPERATIONS
from unnormal_add_reference import pack

INFINITY=0x7fff8000000000000000
INDEFINITE=0xffffc000000000000000
SIGN=1<<79
SIGMASK=(1<<64)-1


def table_result(operation, unnormal, partner, reverse, infinity):
    """Direct S-26/S-27 rows, with S-25 invalid-divisor priority.

    Inputs are known nonzero unnormal and true zero or infinity. Unlike the
    DUT, this table does not classify raw payloads or relax a general guard.
    None denotes no pre-handler response, not an instruction verdict.
    """
    signs=(unnormal ^ partner)>>79
    if infinity:
        if operation==0:return partner,2,0
        if operation==1:return partner ^ (0 if reverse else SIGN),2,0
        if operation==2:return (signs<<79)|INFINITY,2,0
        return (INDEFINITE,2,1) if reverse else (signs<<79,1,0)
    if operation==2:return signs<<79,1,0
    if operation==3:return (INDEFINITE,2,1) if reverse else ((signs<<79)|INFINITY,2,4)
    return None


def unit_vectors():
    for leading,exponent,high,signs,reverse,infinity,op,affine,dm in product(
            range(1,64),[1,16383,32766],range(2),range(4),range(2),range(2),range(4),range(2),range(2)):
        sig=(((1<<64)-1)>>leading) if high else (1<<(63-leading))
        x=((signs&1)<<79)|(exponent<<64)|sig
        y=((signs>>1)<<79)|(INFINITY if infinity else 0)
        a,b=(y,x) if reverse else (x,y)
        expected=table_result(op,x,y,reverse,infinity)
        assert special_result(op,a,b,affine,dm)==expected
        data,tag,flags=expected if expected is not None else (0,0,0)
        yield pack([(op,2),(a,80),(b,80),(affine,1),(dm,1),(int(expected is not None),1),(data,80),(tag,2),(flags,6)])
    # Preserve the complete existing class/NaN/D/pseudo-zero boundary matrix.
    yield from legacy_vectors()


def slice_vectors():
    rows=json.loads((Path(__file__).parent/'arithmetic-encodings.json').read_text())['rows']
    counter=0
    for leading,exponent,signs,reverse,infinity,row,affine,masks in product(
            [1,32,63],[1,16383],range(4),range(2),range(2),rows,range(2),[63,58]):
        x=((signs&1)<<79)|(exponent<<64)|(((1<<64)-1)>>leading)
        y=((signs>>1)<<79)|(INFINITY if infinity else 0)
        a,b=(y,x) if reverse else (x,y)
        left,right=(b,a) if row['reverse'] else (a,b)
        pc=[0,2,3][counter%3];rc=(counter//3)%4
        cw=0xc0|masks|(pc<<8)|(rc<<10)|(affine<<12)
        expected=table_result(row['operation'],x,y,reverse ^ row['reverse'],infinity)
        assert special_result(row['operation'],left,right,affine,masks&2)==expected
        if expected is None:data,tag,flags,unsupported,_=arithmetic(row['operation'],left,right,pc,rc,masks)
        else:data,tag,flags=expected;unsupported=0
        opcode=(int(row['opcode'],16)<<8)|0xc0|(row['reg']<<3)|1
        yield pack([(a,80),(b,80),(opcode,16),(cw,16),(data,80),(tag,2),(flags,6),
                    (unsupported,1),(row['destination_indexed'],1),(row['pop'],1)])
        counter+=1


def memory_vectors():
    values=[((sign<<79)|(exponent<<64)|(((1<<64)-1)>>leading))
            for leading,exponent,sign in product([1,32,63],[1,16383],range(2))]
    values += [sign<<79|value for sign,value in product(range(2),[0,INFINITY])]
    counter=0
    for opcode,(fmt,_) in FORMATS.items():
        sources=([0,0x80000000,0x7f800000,0xff800000,1,0x80000001] if fmt==3 else
                 [0,0x8000000000000000,0x7ff0000000000000,0xfff0000000000000,1,0x8000000000000001] if fmt==4 else
                 [0,1,(1<<(16 if fmt==0 else 32))-1])
        for a,source,group,masks in product(values,sources,OPERATIONS,[63,62,61,59,0]):
            pc=[0,2,3][counter%3];rc=(counter//3)%4;affine=(counter//12)%2
            cw=0xc0|masks|(pc<<8)|(rc<<10)|(affine<<12)
            instruction=(opcode<<8)|((counter%3)<<6)|(group<<3)|(counter%8)
            result=memory(instruction,a,source,cw,False)
            # Independent checks for all newly enabled memory special rows.
            b,_,load_flags,_,_=convert(fmt,source)
            left,right=(b,a) if group in [5,7] else (a,b)
            a_un=0<(a>>64&32767)<32767 and 0<(a&SIGMASK)<1<<63
            b_is_inf=b&~SIGN==INFINITY;b_is_zero=b&~SIGN==0
            if a_un and (b_is_inf or b_is_zero):
                expected=table_result(OPERATIONS[group],a,b,group in [5,7],b_is_inf)
                if expected is not None:
                    data,tag,flags=expected
                    if flags&~masks:assert result[:5]==(a,0,2,flags,False)
                    else:assert result[:5]==(data,tag,0,flags,False)
            if load_flags&2:
                if not masks&2:assert result[:5]==(a,1 if a&~SIGN==0 else 2 if a&~SIGN==INFINITY else 0,2,2,False)
                elif ((a&~SIGN==INFINITY and group in [0,1,4,5]) or (a&~SIGN==0 and group==1)):
                    assert result[3]==2 and result[2]==0
            data,tag,code,flags,popped,cc,mask=result
            bits=16 if fmt==0 else 32 if fmt in [1,3] else 64
            source|=(0xa5c31e72d4098087<<bits)&((1<<80)-1)
            yield pack([(a,80),(instruction,16),(source,80),(cw,16),(0,1),(data,80),
                        (tag,2),(code,2),(flags,6),(int(popped),1),(cc,4),(mask,4)])
            counter+=1


def memory_decoder():
    values=[0]*65536
    for opcode,(fmt,width) in FORMATS.items():
        for group,mode,rm in product(range(8),range(3),range(8)):
            values[opcode<<8|mode<<6|group<<3|rm]=(32768|(int(group in [2,3])<<11)|(int(group==3)<<10)|
                (int(group in [5,7])<<9)|(OPERATIONS.get(group,1)<<7)|(fmt<<4)|width)
    return values
