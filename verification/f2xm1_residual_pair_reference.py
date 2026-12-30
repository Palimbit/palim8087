# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen paired-residual diagnostic; external outputs do not expose native state."""
from fractions import Fraction as F
import f2xm1_reconstruction_words_reference as m
from f2xm1_short_product_reference import denominator,evaluate

def decode_normal(raw):
    exponent=(raw>>64)-16383
    assert 0<raw>>64<32767 and raw&(1<<63) and not raw>>79
    return F(raw&((1<<64)-1))*F(2)**(exponent-63)

def seed_prediction(raw):
    value=decode_normal(raw)
    return f'{m.packet(value/denominator(value)):020X}'

def prepare(raw,previous):
    r,q=m.reduction(raw);assert q
    transferred=m.packet(m.quantize(r,64,'nearest'))
    return dict(angle=f'{raw:020X}',previous_result=previous,residual_exact=str(r),
        residual_input=f'{transferred:020X}',decisions=list(q),
        predicted_original=evaluate(raw)['result'],predicted_residual=seed_prediction(transferred))
