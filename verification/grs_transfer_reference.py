# SPDX-License-Identifier: GPL-3.0-or-later
"""Shift then pack, with compensating anchors: same mathematical real value."""
from fractions import Fraction
from grs_shift_reference import evaluate as shift,witnesses
from transcendental_pack_reference import evaluate as pack,service_edges
from rounding_reference import round_value,PRECISIONS

def direct(value,sign,pc,rc):
    if not value:return sign<<79,1,0,0,False
    exponent=value.numerator.bit_length()-value.denominator.bit_length()
    if value<Fraction(2)**exponent:exponent-=1
    sig,carry,inexact,increased=round_value(value/Fraction(2)**exponent,sign,pc,rc)
    return (sign<<79)|((exponent+carry+16383)<<64)|sig,0,inexact,increased,False

def cases_and_certificate():
    words={0,1,2,3,(1<<68)-1}
    for leading in [1,2,24,53,63,64,65,66,67]:
        for tail in range(8):
            words.add((1<<leading)|tail);words.add(((1<<(leading+1))-1)^tail)
    for precision in PRECISIONS.values():
        for odd in [0,1]:
            middle=(1<<66)+(odd<<(67-precision))+(1<<(66-precision))
            words.update(middle+d for d in [-2,-1,0,1,2])
    rows=[];quantized=0;unsupported_shift=0;unsupported_pack=0;witness_checks=0
    for word in sorted(words):
        source_exponent=66-max(1,(word&~1).bit_length()-1)
        for left,distance in [(0,d) for d in [0,1,2,3,11,12,40,41,66,67,68,127,128,255]]+[(1,d) for d in [0,1,2,3,66,67,68,255]]:
            shifted,cycles,bad=shift(word,left,distance)
            anchor=source_exponent+(-distance if left else distance)
            for pc in [0,2,3,1]:
                for rc in range(4):
                    for sign in [0,1]:
                        answer=(0,2,0,0,True) if bad else pack(shifted,anchor,sign,pc,rc)
                        pack_cycles=0 if bad else service_edges(shifted,pc,rc)
                        if bad:unsupported_shift+=1
                        elif answer[-1]:unsupported_pack+=1
                        else:
                            quantized+=1
                            for value in witnesses(word):
                                assert direct(value*Fraction(2)**(source_exponent-66),sign,pc,rc)==answer
                                witness_checks+=1
                        # 100 request bits, then 76 shift and 92 pack answer bits.
                        row=word
                        for val,width in [(left,1),(distance,8),(anchor&((1<<18)-1),18),(sign,1),(pc,2),(rc,2),
                            (shifted,68),(cycles,7),(bad,1),(answer[0],80),(answer[1],2),(answer[2],1),(answer[3],1),(answer[4],1),(pack_cycles,7)]:
                            row=(row<<width)|int(val)
                        rows.append(row)
    return rows,dict(vectors=len(rows),accepted_transfers=quantized,unsupported_shift=unsupported_shift,
        unsupported_pack=unsupported_pack,exact_rational_quantization_witnesses=witness_checks,
        source_value_preserved_by_anchor_compensation=True,original_chip_profile=False,
        original_instruction_timing=False,architectural_FPTAN=False)
