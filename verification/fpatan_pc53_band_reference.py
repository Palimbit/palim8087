# SPDX-License-Identifier: GPL-3.0-or-later
"""Measured E8087 1.3 cubic transitions for fixed-scale PC53 FPATAN."""
from fpatan_pc53_residue_reference import J, SCALE

# For each transition, this is the first 53-bit quotient cell with the
# higher correction in its affected eighth. Observations, not ROM constants.
WORD_CUTS = {
    24: (0x9288848F9D283800, 0xB89BC36CE3E04800, 0xD354A92350421000,
         0xE89A484A00000000, 0xFA8D42FA18566800),
    25: (0xE89EAF4000000000,),
}
QUOTIENT_CUTS = {gap: tuple(word >> 11 for word in words) for gap,words in WORD_CUTS.items()}


def expected(a,b,gap):
    octants=8*b*SCALE//a
    cell=octants//8
    correction=1+sum(cell>=threshold for threshold in QUOTIENT_CUTS[gap])
    return ((16381-gap)<<64)|(((octants-correction)//8)<<7), correction


def qualified(x,y):
    sx,sy=((w>>64)&0x7fff for w in (x,y))
    if not (0<sy<sx<0x7fff and sx-sy in WORD_CUTS) or (x|y)>>79 or not x&y&J:
        return None
    return expected(x&(2*J-1),y&(2*J-1),sx-sy)[0]
