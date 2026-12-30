# SPDX-License-Identifier: GPL-3.0-or-later
"""Raw original-chip questions: exact/inexact dominant sum and unnormal product."""
from scale_nan_remainder_c2_reference import image

def observations():
 index=0
 for leading in [1,2,23,24,52,53,62,63]:
  for both in range(2):
   for neighbor in range(2):
    for signs in range(4):
     for pc in [0,2,3]:
      for rc in [0,3]:
       for sub in range(2):
        a=((16383+leading)<<64)|(1<<(63-leading))|((signs&1)<<79)
        b=(((16382+leading)<<64)|(1<<(63-leading))) if both else ((16380<<64)|(1<<63))
        b=(b+neighbor)|((signs>>1)<<79);cw=0xff|(pc<<8)|(rc<<10)|((index//12%2)<<12)
        yield 'UAD',f'dominant-unnormal-lz{leading}-both{both}-neighbor{neighbor}-sign{signs}-pc{pc}-rc{rc}-sub{sub}',image(a,b,0,0,index%8,cw,index%16,0),'d8 e1' if sub else 'd8 c1'
        index+=1
 assert index==1536
 for pair,(sa,sb) in enumerate([(1<<62,1<<63),((1<<63)-1,(1<<64)-1),(1<<40,1<<63),(1<<62,1<<62),(1<<32,1<<32),(1<<31,1<<32),(1<<31,1<<31),(1,1)]):
  for signs in range(4):
   for pc in [0,2,3]:
    for rc in range(4):
     a=(16383<<64)|sa|((signs&1)<<79);b=(16383<<64)|sb|((signs>>1)<<79);cw=0xff|(pc<<8)|(rc<<10)
     yield 'UMQ',f'unnormal-product-pair{pair}-sign{signs}-pc{pc}-rc{rc}',image(a,b,0,0,index%8,cw,index%16,0),'d8 c9'
     index+=1
 assert index==1920
