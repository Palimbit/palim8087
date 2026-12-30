# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen endpoint models for selected FPATAN out-of-range raw formats."""
MASK79=(1<<79)-1
J=1<<63

def zero_y(x,y):
    e=x>>64&32767
    if not (0<e<32767 and x&J and (y&MASK79)==0):return None
    if e<64:return (16381-max(15,e))<<64,32,'3FFF',0
    e=max(0,16382-e);return (e<<64)|(((x^y)>>79)<<79),32,'3FFF' if e else '7FFF',0

def equal_raw(x,y,ta,tb):
    # Nonzero raw significands, equal exponent/magnitude, either sign.
    if (x&MASK79)!=(y&MASK79) or not x&((1<<64)-1) or ta!=tb or ta not in (0,2):return None
    e=x>>64&32767
    if e in (0,32767) and ta!=2:return None
    if 0<e<32767 and x&J and ta!=0:return None
    return 0x3ffec90fdaa22168c235,32,'3FFF',0
