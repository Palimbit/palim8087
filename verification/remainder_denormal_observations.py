# SPDX-License-Identifier: GPL-3.0-or-later
"""Paired raw denormal/unnormal FPREM observations, no expected chip answers."""
from scale_nan_remainder_c2_reference import image

def observations():
 index=0
 for sig in [1,2,3,0xff,0x100,0xffff,0x10000,0x7fffffff,0x80000000,0xffffffff,1<<52,(1<<53)-1,1<<53,1<<61,1<<62,(1<<63)-1]:
  for sign in range(2):
   for masks in [63,61,47,45]:
    for pc in [0,2,3]:
     for rc in range(4):
      for representation in range(2):
       a=(sign<<79)|(representation<<64)|sig
       b=([0x00018000000000000000,0x0001ffffffffffffffff,0x3fff8000000000000000,0x7ffeffffffffffffffff][index//2%4])|((index//8%2)<<79)
       cw=0xc0|masks|(pc<<8)|(rc<<10)|((index//24%2)<<12)
       yield f'FPREM-D-pair-sig{sig:X}-sign{sign}-m{masks}-pc{pc}-rc{rc}-repr{representation}',image(a,b,2 if representation==0 else 0,0,index%8,cw,index%16,0)
       index+=1
 assert index==3072
