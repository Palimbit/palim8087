# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal documented stack-policy table for bounded FSCALE EMPTY inputs."""
PAIRS=[(3,0),(0,3),(3,3),(3,2),(2,3),(3,1),(1,3)]
# Each row: I-class admitted, indeterminate D/I excluded, or ZERO no-op.
DISPOSITION=['invalid','invalid','invalid','unsupported','unsupported','zero','zero']
def vectors():
 for config in range(4096):
  cw=0x40|(config&63)|((config>>6&3)<<8)|((config>>8&3)<<10)|((config>>10&1)<<7)|((config>>11&1)<<12)
  for number,((ta,tb),kind) in enumerate(zip(PAIRS,DISPOSITION)):
   top=(config+number)%8
   flags=int(kind=='invalid');write=bool(flags and cw&1)
   code=1 if kind=='unsupported' else 2 if flags and not cw&1 else 0
   yield (cw<<16)|(top<<13)|(ta<<11)|(tb<<9)|(code<<7)|(flags<<1)|write
