# SPDX-License-Identifier: GPL-3.0-or-later
"""d14 qualified output; supersedes the exploratory post-normalization model."""
from fpatan_pc64_fixed_vector_corrected_reference import J,MASK,evaluate as corrected,vector as fixed_vector


def vector(a,b):
    q,path,_=fixed_vector(a,b,14)
    return q,path


def evaluate(x,y):
    if (x>>64)-(y>>64)!=14:return None
    return corrected(x,y)
