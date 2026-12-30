# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate sign wrapper for normal FPATAN, inferred from E8087 1.3 scout."""
MASK79=(1<<79)-1

def partner(gap,sx,sy,rc):
    """Return the positive-observation RC and candidate output sign."""
    sign=int(gap>=64 and (sx^sy))
    return ((3-rc if sign and rc in (1,2) else rc),sign)

def transform_positive(positive,gap,sx,sy,rc):
    _,sign=partner(gap,sx,sy,rc)
    return dict(result=f'{(int(positive["result"],16)&MASK79)|sign<<79:020X}',sw=positive['sw'],tag=positive['tag'])
