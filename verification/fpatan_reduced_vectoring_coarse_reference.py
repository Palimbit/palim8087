# SPDX-License-Identifier: GPL-3.0-or-later
"""Revised PC53 candidate uses an independently truncated square operand."""
from fpatan_reduced_vectoring_reference import J,MASK,vector,pack_residue,ceil,pc64
from fpatan_reduced_vectoring_qualified_reference import PC24_CUT_CELL


def square(q,low=0,high=36):
    return (((q>>low)<<low)*((q>>high)<<high))>>103


def aligned_residue(q,pc,low=0,high=36,full_den=False):
    if pc==0:
        cell=q>>40
        return (cell-int(cell>=PC24_CUT_CELL))<<41
    assert pc==2
    n=square(q,low,high);q55=q>>11
    c=ceil(n*q55,12*J+(n<<6 if full_den else n))
    return max(0,(q55-c)>>3)<<9


def evaluate(x,y,pc):
    if pc64(x,y) is None or pc not in (0,2):return None
    q,path,_=vector(x&MASK,y&MASK,(x>>64)-(y>>64))
    return pack_residue(aligned_residue(q,pc),path),False
