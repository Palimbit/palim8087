# SPDX-License-Identifier: GPL-3.0-or-later
"""Own exact scaled-modulus FPREM profile and input corpus, no imported chip tests."""
from fractions import Fraction
from load_reference import encode_normal,decode_extended,power_two
from remainder_reference import pack
from scale_nan_remainder_c2_reference import image,pack as context_pack
SIGN=1<<79

def result(a,b,um=1):
 av,bv=decode_extended(a),decode_extended(b)
 assert av and bv
 aa=encode_normal(av);gap=(aa>>64&32767)-(b>>64&32767)
 assert gap>=64
 scaled=abs(bv)*power_two(gap-63)
 coefficient=abs(av)//scaled
 rem=abs(av)-coefficient*scaled
 assert 1<<62<=coefficient<1<<64 and 0<=rem<scaled
 cc=((coefficient>>1&1)<<3)|4|((coefficient&1)<<1)|(coefficient>>2&1)
 flags=0;leading=0
 if not rem:data=a&SIGN;tag=1
 else:
  unit=power_two((aa>>64&32767)-16383-126);raw=rem/unit
  assert raw.denominator==1 and 0<raw<1<<64
  leading=64-int(raw).bit_length()
  value=-rem if av<0 else rem
  if rem<power_two(-16382):
   flags=16
   if um:
    units=rem/power_two(-16445);assert units.denominator==1
    data=(a&SIGN)|int(units);tag=2
   else:data=encode_normal(value*power_two(24576));tag=0
  else:data=encode_normal(value);tag=0
 return data,tag,flags,cc,4,65+leading

def inputs():
 pairs=[(1<<63,1<<63),(0xbadc0ffee0ddf00d,0xa123456789abcdef),((1<<64)-1,(1<<63)+1),((1<<63)+1,(1<<64)-1)]
 for gap in range(64,256):
  for ai,bi in pairs:
   for signs in range(4):
    yield ((16383+gap)<<64)|ai|((signs&1)<<79),(16383<<64)|bi|((signs>>1)<<79),1
 # Exact remainder bits control each normalization length and U boundary.
 for bit in range(63):
  wanted=1<<bit
  for odd in [1,3,5,0x12345,0x123456789]:
   bi=(1<<63)+odd;ai=(wanted*pow(1<<63,-1,bi))%bi
   if ai<1<<63:ai+=bi
   if ai<1<<64:break
  assert ai<1<<64 and (ai<<63)%bi==wanted
  for eb in sorted({1,2,62,63,64,16383,32702}):
   for signs in range(4):
    for um in range(2):yield ((eb+64)<<64)|ai|((signs&1)<<79),(eb<<64)|bi|((signs>>1)<<79),um
 for gap in [256,511,512,1023,1024,16383,32764,32765]:
  eb=max(1,16383-gap)
  for ai,bi in pairs:
   for signs in range(4):yield ((eb+gap)<<64)|ai|((signs&1)<<79),(eb<<64)|bi|((signs>>1)<<79),1
 # Normalize valid unnormal dividends before deciding the partial gap.
 for lz in range(1,64):
  for gap in [64,65,127,1024]:
   for sign in range(2):
    yield ((16383+gap+lz)<<64)|((1<<(63-lz))|1)|(sign<<79),(16383<<64)|0xa123456789abcdef,1

def vectors():
 for i,(a,b,um) in enumerate(inputs()):yield pack((a,b,0,0,i%16,(i//16)%16,um))

def contexts():
 for i,(a,b,um) in enumerate(inputs()):
  # A compact orthogonal control matrix plus all normalization/U edges.
  if i<3072 and i%4:continue
  data,tag,flags,cc,cm,cycles=result(a,b,um)
  cw=0x6f|(um<<4)|([0,2,3][i%3]<<8)|((i//3%4)<<10)|((i//12%2)<<7)|((i//24%2)<<12)
  code=2 if flags&~cw&63 else 0
  im=image(a,b,0,0,i%8,cw,(i//7)%16,32)
  yield context_pack(im,0xd9f8,data,code,flags,1,10,cc,cm)
