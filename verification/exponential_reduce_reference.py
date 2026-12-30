# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact rational oracle for an experimental logarithmic word reducer.

Pure normalized-word contract, not 8087 instruction admission or native ROM.
Input V means V*2^(-67-first); output uses the fixed scale 2^-82.
"""
from fractions import Fraction
import random
from f2xm1_reconstruction_reference import constants


def table():
    lines=['    // BEGIN GENERATED MATHEMATICAL CONSTANTS',
        '    function automatic [66:0] log_word(input [3:0] address);','        case(address)']
    lines += [f"            4'd{r['index']-1}:log_word=67'h{r['word']+1:017x};" for r in constants()]
    lines+=['        endcase','    endfunction','    // END GENERATED MATHEMATICAL CONSTANTS']
    return '\n'.join(lines)


def evaluate(value,first):
    assert 0<=first<=15 and 0<=value<1<<68
    if value>>67:return 0,0,0,1
    initial=Fraction(value)*Fraction(2)**(-67-first);residual=initial;removed=Fraction();q=0
    for row in constants()[first:]:
        angle=Fraction(row['word']+1,1<<(66+row['index']))
        if residual>angle:residual-=angle;removed+=angle;q|=1<<(16-row['index'])
    result=residual*(1<<82)
    assert initial==residual+removed and result.denominator==1
    assert 0<=result<=constants()[-1]['word']+1<1<<67
    return int(result),q,16-first,0


def inputs():
    rng=random.Random(0xf2e016);rows=set()
    for first,row in enumerate(constants()):
        values={0,1,2,3,(1<<66)-1,1<<66,(1<<66)+1,(1<<67)-1,1<<67,(1<<68)-1}
        values.update(row['word']+delta for delta in [-2,-1,0,1,2,3])
        values.update(1<<bit for bit in range(67))
        values.update(rng.getrandbits(67) for _ in range(96))
        rows.update((v,first) for v in values)
    return sorted(rows,key=lambda p:(p[1],p[0]))


def cases():
    for value,first in inputs():
        residual,q,cycles,bad=evaluate(value,first)
        yield (value<<94)|(first<<90)|(residual<<22)|(q<<6)|(cycles<<1)|bad
