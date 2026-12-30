# SPDX-License-Identifier: GPL-3.0-or-later
"""Normalized integer-word CORDIC profile; not the chip's GRS transfer policy."""
from fractions import Fraction
from functools import lru_cache
import random
from constant_reference import atan_interval,certificates

@lru_cache(None)
def constants():
    pi=certificates()[0xeb]
    rows=[]
    for index in range(16):
        lower,upper=(Fraction(pi['lower'])/4,Fraction(pi['upper'])/4) if index==0 else atan_interval(Fraction(1,1<<index))
        scale=1<<(67+index)
        a,b=lower*scale,upper*scale;word=a.numerator//a.denominator
        assert word==b.numerator//b.denominator and 1<<66<word<1<<67
        rows.append(dict(index=index,word=word,lower=str(lower),upper=str(upper)))
    assert all(rows[i]['word']<rows[i+1]['word'] for i in range(15))
    return rows

def table():
    lines=['    // BEGIN GENERATED MATHEMATICAL CONSTANTS',
           '    function automatic [66:0] angle_word(input [3:0] address);','        case(address)']
    lines += [f"            4'd{r['index']}:angle_word=67'h{r['word']:017x};" for r in constants()]
    lines += ['        endcase','    endfunction','    // END GENERATED MATHEMATICAL CONSTANTS']
    return '\n'.join(lines)

def evaluate(value,first):
    assert 0<=first<=15 and 0<=value<1<<68
    if value>>67:return 0,0,0,1
    initial=Fraction(value)*Fraction(2)**(-first-67)
    residual=initial;decisions=0;removed=Fraction(0)
    for row in constants()[first:]:
        angle=Fraction(row['word'])*Fraction(2)**(-row['index']-67)
        if residual>angle:
            residual-=angle;removed+=angle;decisions|=1<<(15-row['index'])
    assert initial==residual+removed
    encoded=residual*(1<<82)
    assert encoded.denominator==1 and 0<=encoded<1<<67
    assert residual<=Fraction(constants()[15]['word'],1<<82)
    assert decisions>>(16-first)==0 if first else True
    return int(encoded),decisions,16-first,0

def inputs():
    result=set();rng=random.Random(0x8087C016)
    for first,row in enumerate(constants()):
        values={0,1,2,3,(1<<66)-1,1<<66,(1<<66)+1,(1<<67)-1,1<<67,(1<<68)-1}
        values.update(row['word']+offset for offset in [-2,-1,0,1,2])
        values.update(1<<bit for bit in range(67))
        values.update(rng.getrandbits(67) for _ in range(96))
        result.update((v,first) for v in values)
    return sorted(result,key=lambda p:(p[1],p[0]))

def cases():
    for value,first in inputs():
        output,decisions,cycles,unsupported=evaluate(value,first)
        yield (value<<94)|(first<<90)|(output<<22)|(decisions<<6)|(cycles<<1)|unsupported
