# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate reduced-PC reconstruction after positive-normal vectoring.

These rules are inferred from E8087 1.3 numeric observations. They are not
yet native-chip validation or synthesizable RTL. The raw square denominator
and a truncated numerator are distinguishable from the two reduced grids.
"""
from fpatan_reduced_vectoring_reference import J,MASK,vector,pack_residue,residue,ceil,pc64

PC24_CUT_CELL=363


def aligned_residue(q,pc):
    if pc==0:
        cell=q>>40
        return (cell-int(cell>=PC24_CUT_CELL))<<41
    assert pc==2
    n,_,_=residue(q);q55=q>>11
    correction=ceil((n>>6)*q55,12*J+n)
    return max(0,(q55-correction)>>3)<<9


def evaluate(x,y,pc):
    if pc64(x,y) is None or pc not in (0,2):return None
    q,path,_=vector(x&MASK,y&MASK,(x>>64)-(y>>64))
    return pack_residue(aligned_residue(q,pc),path),False
