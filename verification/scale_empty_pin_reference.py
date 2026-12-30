# SPDX-License-Identifier: GPL-3.0-or-later
"""Own literal stack-policy cases transported as full original context images."""
from context_reference import pack_environment
from scale_empty_reference import PAIRS,DISPOSITION

def vectors():
 for top in range(8):
  for pair,((ta,tb),kind) in enumerate(zip(PAIRS,DISPOSITION)):
   config=(top*197+pair*257)&4095
   cw=0x40|(config&63)|((config>>6&3)<<8)|((config>>8&3)<<10)|((config>>10&1)<<7)|((config>>11&1)<<12)
   tags=0
   for slot in range(8):tags|=(ta if slot==top else tb if slot==(top+1)%8 else 0)<<(2*slot)
   image=pack_environment(cw,(top<<11)|0x4500,tags,0x12345,0x155,0x23456)
   image+=b''.join(((0x3fff<<64)|(1<<63)|(slot*0x123456789)).to_bytes(10,'little') for slot in range(8))
   flags=int(kind=='invalid');write=bool(flags and cw&1)
   code=1 if kind=='unsupported' else 2 if flags and not cw&1 else 0
   yield (int.from_bytes(image,'little')<<9)|(code<<7)|(flags<<1)|write
