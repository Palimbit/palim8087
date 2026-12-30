# SPDX-License-Identifier: GPL-3.0-or-later
"""Literal original S-79 cases, context transport independent of numerical RTL."""
from context_reference import pack_environment
INDEFINITE=0xffffc000000000000000
ONE=0x3fff8000000000000000
NAN=0x7fffc000000000000123

def image(a,b,ta,tb,top,cw,cc,sticky):
 tags=sum((ta if s==top else tb if s==(top+1)%8 else 0)<<(2*s) for s in range(8))
 sw=(top<<11)|((cc&8)<<11)|((cc&7)<<8)|sticky
 payload=[a,b]+[ONE+i*0x123456789 for i in range(2,8)]
 return pack_environment(cw,sw,tags,0x12345,0x155,0x23456)+b''.join(v.to_bytes(10,'little') for v in payload)

def pack(im,opcode,result,code,flags,write,reads,cc=0,cm=0):
 out=int.from_bytes(im,'little')
 for v,n in [(opcode,16),(result,80),(code,2),(flags,6),(write,1),(reads,4),(cc,4),(cm,4)]:out=(out<<n)|v
 return out

def remainder_vectors():
 # a,b,tags, I response, documented complete-remainder bit, sourceD
 pairs=[(0x7fff8000000000000000,ONE,2,0,INDEFINITE,1,False),
        (ONE,0x3fff4000000000000000,0,0,INDEFINITE,1,False),
        (ONE,1,0,2,INDEFINITE,1,True),
        (0xffff8000000000000000,0,2,1,INDEFINITE,1,False),
        (ONE,0,0,1,INDEFINITE,0,False),
        (ONE,NAN,0,2,NAN,0,False),
        (ONE,ONE,3,0,INDEFINITE,0,False),
        (NAN,0x3fff4000000000000000,2,0,NAN,0,False),
        (0x7fff8000000000000000,NAN,2,2,NAN,0,False)]
 for config in range(128):
  masks=63^(config&3);cw=0x40|masks|((config>>2&3)<<8)|((config>>4&3)<<10)|((config>>6&1)<<7)
  for prior in range(16):
   for index,(a,b,ta,tb,result,complete,denormal) in enumerate(pairs):
    flags=2 if denormal and not masks&2 else 1
    code=2 if flags&~masks else 0;write=int(code==0);cm=15 if flags==2 else 4 if write and complete else 0
    top=(config+prior+index)%8
    yield pack(image(a,b,ta,tb,top,cw|((prior&1)<<12),prior,32 if prior&2 else 0),0xd9f8,result if write else a,code,flags,write,0 if 3 in [ta,tb] else 10,prior if cm==15 else 0,cm)

def nan_cases():
 # canonical NaNs only. Opposite sign equal-magnitude ties remain excluded.
 nan_values=[0x7fff8000000000000001,NAN,0x7fffffffffffffffffff]
 for sign_a in range(2):
  for sign_b in range(2):
   for n in nan_values:
    for factor in [ONE,0x3fffc000000000000000,0x400dfffe000000000000,0x400e8000000000000000|(1<<79)]:
     yield n|(sign_a<<79),factor|(sign_b<<79),2,0,n|(sign_a<<79),False
    for finite in [0x00018000000000000001,ONE,0x7ffeffffffffffffffff]:
     yield finite|(sign_a<<79),n|(sign_b<<79),0,2,n|(sign_b<<79),False
    for other in nan_values:
     a=n|(sign_a<<79);b=other|(sign_b<<79);tie=n==other and sign_a!=sign_b
     result=max([a,b],key=lambda v:v&((1<<79)-1))
     yield a,b,2,2,result,tie
 # Explicit boundaries remain unsupported or retain ZERO priority.
 for a,b,ta,tb in [(NAN,1,2,2),(1,NAN,2,2),(NAN,ONE,3,0),(NAN,ONE,0,0),
                   (0,NAN,1,2),(NAN,0,2,1)]:
  yield a,b,ta,tb,a,True

def scale_vectors():
 for config in range(64):
  im=config&1;pc=config>>1&3;rc=config>>3&3;iem=config>>5&1;cw=0x7e|im|(pc<<8)|(rc<<10)|(iem<<7)
  for index,(a,b,ta,tb,result,excluded) in enumerate(nan_cases()):
   zero=ta==1 or tb==1;empty=3 in [ta,tb]
   # EMPTY+VALID is already admitted by prior bounded stack path.
   stack=empty and 2 not in [ta,tb]
   dn=(a==1 and b==NAN or a==NAN and b==1) and ta==tb==2
   admitted=not excluded or stack or dn
   if dn:result=NAN
   flags=3 if dn else int(admitted and not zero);code=0 if zero else (2 if not im else 0) if admitted else 1
   write=int(flags and im);reads=0 if zero or empty else 10
   value=INDEFINITE if stack else result
   yield pack(image(a,b,ta,tb,(config+index)%8,cw,index%16,32 if index&1 else 0),0xd9fd,value if write else a,code,flags,write,reads)
