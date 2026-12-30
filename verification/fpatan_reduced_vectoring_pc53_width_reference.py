# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate reduced-PC square uses the 55-bit dividend and 30-bit coarse factor."""
from fpatan_reduced_vectoring_coarse_reference import J,MASK,vector,pack_residue,pc64
from fpatan_reduced_vectoring_coarse_reference import aligned_residue as coarse_residue


def aligned_residue(q,pc):
    return coarse_residue(q,pc,low=11,high=36)


def evaluate(x,y,pc):
    if pc64(x,y) is None or pc not in (0,2):return None
    q,path,_=vector(x&MASK,y&MASK,(x>>64)-(y>>64))
    return pack_residue(aligned_residue(q,pc),path),False
