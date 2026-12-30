# SPDX-License-Identifier: GPL-3.0-or-later
"""Own D/NaN behavioral cases: Intel S69/S73/S80 plus qualified die-research ordering."""
from scale_nan_remainder_c2_reference import image,pack,NAN,ONE
SIGN=1<<79

def inputs():
 for n in [0x7fff8000000000000001,NAN,0x7fffffffffffffffffff]:
  for d in [1,0x4000000080000001,0x7fffffffffffffff]:
   for sign in range(4):
    a=n|((sign&1)<<79);b=d|((sign>>1)<<79)
    yield a,b,2,2,a,'DN'
    yield b,a,2,2,a,'DN'
 # Boundaries: J1/exp0, pseudo-NaN, unnormal, zero/EMPTY/inconsistent tags.
 for a,b,ta,tb,kind in [(NAN,(1<<63)|1,2,2,'excluded'),((1<<63)|1,NAN,2,2,'excluded'),
   (0x7fff0000000000000001,1,2,2,'excluded'),(NAN,0x3fff4000000000000000,2,0,'excluded'),
   (1,NAN,0,2,'excluded'),(NAN,1,2,0,'excluded'),(NAN,1,3,2,'excluded'),
   (1,NAN,2,3,'excluded'),(0,NAN,1,2,'zero'),(NAN,SIGN,2,1,'zero')]:
  yield a,b,ta,tb,a,kind

def vectors():
 for config in range(256):
  im=config&1;dm=config>>1&1
  cw=0x7c|im|(dm<<1)|((config>>2&3)<<8)|((config>>4&3)<<10)|((config>>6&1)<<7)|((config>>7&1)<<12)
  for i,(a,b,ta,tb,result,kind) in enumerate(inputs()):
   flags=(3 if dm else 2) if kind=='DN' else 0
   code=(0 if im and dm else 2) if kind=='DN' else 0 if kind=='zero' else 1
   write=int(kind=='DN' and im and dm)
   yield pack(image(a,b,ta,tb,(config+i)%8,cw,(config^i)%16,32 if config&2 else 0),0xd9fd,result if write else a,code,flags,write,0 if kind=='zero' or 3 in [ta,tb] else 10)
