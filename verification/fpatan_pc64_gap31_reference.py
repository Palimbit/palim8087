# SPDX-License-Identifier: GPL-3.0-or-later
"""Software-only candidate for PC64 d31, B>=A, E8087 1.3."""
from fpatan_reduced_short_reference import J,MASK

# For each raw Q67 octant, the Q64 cells where the result steps down.
CUTS=(
    (0xa953fd4eaf8e9b79,0xca1af286bca1af2b,0xe000000000000004,0xf3b469cd00000000),
    (0xadb6db6db6db6db9,0xca62c1d6e5b52921,0xe246300100000000,0xf3b469cd00000000),
    (0x87c3b66700000000,0xb333333333333335,0xcf623a5140000000,0xe66666666666666a,0xf7def58a80000000),
    (0x8e38e38e38e38e3a,0xb504f33400000000,0xcf623a5140000000,0xe6c15a23159f3610,0xf7def58a80000000),
    (0x9617e2cac0000000,0xba97286dba3a1b1b,0xd44394a000000000,0xeb26a8f080000000,0xfbf7df5c80000000),
    (0x9745d1745d1745d2,0xbc3c3c3c3c3c3c3e,0xd745d1745d1745d4,0xeb26a8f080000000,0xfbf7df5c80000000),
    (0xa000000000000001,0xc000000000000002,0xd90b21642c8590b5,0xef77508b43f49205),
    (0xa32b2af8a2ff6618,0xc542e127c0000000,0xddb3d742c4caa73b,0xef77508b43f49205),
)

def evaluate(x,y):
    xb,yb=x>>64,y>>64;a,b=x&MASK,y&MASK
    if not (0<yb<xb<0x7fff and xb-yb==31 and x&y&J and b>=a):return None
    if a==b:return ((16382-31)<<64)|(2*J-1),False
    q,t=divmod((b<<66)//a,8)
    result=q-int(t<2)-sum(q>=c for c in CUTS[t])
    assert J<=result<2*J
    return ((16383-31)<<64)|result,False
