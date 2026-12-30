# SPDX-License-Identifier: GPL-3.0-or-later
"""Candidate FPATAN signed-zero Y endpoint from E8087 1.3."""
from fpatan_reduced_short_reference import J,MASK

def evaluate(x,y,threshold=16):
    xb=x>>64
    if not (0<xb<0x7fff and x&J and (y&((1<<79)-1))==0):return None
    if xb<threshold:return 0x3fee<<64,32,'3FFF',0
    e=max(0,16382-xb)
    return (y|(e<<64)),32,'3FFF' if e else '7FFF',0
