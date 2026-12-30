# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal Intel S-73/S-79 rows; no host x87 or RTL-derived answers."""
from scale_nan_remainder_c2_reference import image,pack,ONE,NAN,INDEFINITE
INF=0x7fff8000000000000000
SIGN=1<<79

def inputs():
 return [
 (INF,ONE,2,0,INF,'return'),(INF|SIGN,ONE|SIGN,2,0,INF|SIGN,'return'),
 (INF,0xc00e8000000000000000,2,0,INF,'return'),(INF|SIGN,0x400dfffe000000000000,2,0,INF|SIGN,'return'),
 (ONE,INF,0,2,INDEFINITE,'I'),(ONE|SIGN,INF|SIGN,0,2,INDEFINITE,'I'),
 (INF,INF,2,2,INDEFINITE,'I'),(INF,INF|SIGN,2,2,INDEFINITE,'I'),
 (INF|SIGN,INF,2,2,INDEFINITE,'I'),(INF|SIGN,INF|SIGN,2,2,INDEFINITE,'I'),
 (0x7fff8000000000000001,INF,2,2,0x7fff8000000000000001,'I'),
 (NAN|SIGN,INF|SIGN,2,2,NAN|SIGN,'I'),(INF,NAN,2,2,NAN,'I'),
 (INF|SIGN,0xffff8000000000000001,2,2,0xffff8000000000000001,'I'),
 (SIGN,INF,1,2,SIGN,'zero'),(INF|SIGN,0,2,1,INF|SIGN,'zero'),
 (1,INF,2,2,1,'excluded'),(INF,1,2,2,INF,'excluded'),
 (0x3fff4000000000000000,INF,0,2,0x3fff4000000000000000,'excluded'),
 (0x7fff0000000000000000,INF,2,2,0x7fff0000000000000000,'excluded'),
 (INF,0x3fff4000000000000000,2,0,INF,'excluded'),
 (NAN,0x400e8000000000000000,2,0,NAN,'excluded'),
 (INF,ONE,0,0,INF,'excluded'),(INF,INF,2,3,INF,'excluded')]

def vectors():
 for config in range(256):
  im=config&1;dm=config>>1&1;cw=0x7c|im|(dm<<1)|((config>>2&3)<<8)|((config>>4&3)<<10)|((config>>6&1)<<7)|((config>>7&1)<<12)
  for index,(a,b,ta,tb,result,kind) in enumerate(inputs()):
   flags=int(kind=='I');code=1 if kind=='excluded' else 2 if flags and not im else 0
   write=int(kind=='return' or (flags and im));reads=0 if kind=='zero' or 3 in [ta,tb] else 10
   yield pack(image(a,b,ta,tb,(config+index)%8,cw,(config^index)%16,32 if config&2 else 0),0xd9fd,result if write else a,code,flags,write,reads)

def observations():
 for index,row in enumerate(vectors()):
  config,pair=divmod(index,24)
  if not config&64 or (config>>2&3)==1:continue
  yield f'FSCALE-infinity-control{config}-pair{pair}',(row>>117).to_bytes(94,'little')
