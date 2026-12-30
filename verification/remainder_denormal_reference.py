# SPDX-License-Identifier: GPL-3.0-or-later
"""Independently predict the finite FPREM denormal operand exits."""
from load_reference import decode_extended,encode_normal,power_two
from remainder_reference import pack
from scale_nan_remainder_c2_reference import image,pack as pack_context,ONE
SIGN=1<<79

def selected(a,b,um,dm,*,precision=3,rounding=0):
 assert (a&((1<<79)-1))>0 and (a>>63&65535)==0
 exponent=b>>64&32767
 assert 0<exponent<32767 and b>>63&1
 value=decode_extended(a)
 assert abs(value)<abs(decode_extended(b))
 if not dm:return 0,3,2,0,0,0,0
 if exponent>1:return a|1<<64,0,2,0,0,4,0
 if not um:return encode_normal(value*power_two(24576)),0,18,0,0,4,0
 quantum=1<<{0:40,2:11,3:0}[precision]
 units,remainder=divmod(a&((1<<64)-1),quantum)
 if rounding==0:
  increment=2*remainder>quantum or (2*remainder==quantum and units&1)
 else:
  increment=bool(remainder) and ((rounding==1 and value<0) or (rounding==2 and value>0))
 magnitude=(units+increment)*quantum
 flags=2+(16 if rounding in (0,3) else 0)+(32 if remainder else 0)
 return (a&SIGN)|magnitude,2 if magnitude else 1,flags,0,0,4,0

def inputs():
 values=sorted({v for bit in range(63) for v in [1<<bit,(1<<bit)|1,max(1,(1<<bit)-1),min((1<<63)-1,(1<<bit)+1)]}|{(1<<63)-1})
 for i,sig in enumerate(values):
  for b in [0x00018000000000000000,0x0001ffffffffffffffff,ONE,0x7ffeffffffffffffffff]:
   for signs in range(4):
    for masks in range(4):yield sig|((signs&1)<<79),b|((signs>>1)<<79),2,0,(i+signs)%16,(i//4)%16,masks>>1,masks&1,1
 for sig in [1,(1<<63)-1]:
  for previous in range(16):
   for valid in range(16):
    for masks in range(4):yield sig,ONE,2,0,previous,valid,masks>>1,masks&1,1
 # Coherent J1/exp0 stays excluded with D masked; true zero remains complete.
 for a,ta in [(1<<63,2),((1<<63)|1,2),(0,1),(SIGN,1)]:
  for masks in range(4):yield a,ONE,ta,0,13,15,masks>>1,masks&1,1

def vectors():
 for args in inputs():yield pack(args)

def contexts():
 for i,args in enumerate(inputs()):
  a,b,ta,tb,previous,valid,um,dm,im=args
  # Context restoration defines all initial CC; arbitrary masks are unit-tested.
  from remainder_reference import evaluate
  precision,rounding=[0,2,3][i%3],i//3%4
  cw=0x6d|(dm<<1)|(um<<4)|(precision<<8)|(rounding<<10)|((i//12%2)<<7)|((i//24%2)<<12)
  data,tag,flags,unsupported,cc,cm,cycles=evaluate(a,b,ta,tb,previous,15,um,dm,im,precision=precision,rounding=rounding)
  if ta==2 and a>>63&1==0:
   assert (data,tag,flags,unsupported,cc,cm,cycles)==selected(a,b,um,dm,precision=precision,rounding=rounding)
  code=1 if unsupported else 2 if flags&~cw&63 else 0
  write=int(not unsupported and not (flags&~cw&3))
  yield pack_context(image(a,b,ta,tb,i%8,cw,previous,32),0xd9f8,data if write else a,code,flags,write,10,cc,cm)
