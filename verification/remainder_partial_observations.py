# SPDX-License-Identifier: GPL-3.0-or-later
"""Raw original-chip inputs only: fixed bounded FPREM iteration counts, no expected results."""
from scale_nan_remainder_c2_reference import image

def observations():
 index=0
 for gap in [63,64,65,95,126,127,128,191,255,511,1024,32765]:
  eb=16383 if gap<16384 else 1
  for ai,bi in [(1<<63,1<<63),(0xbadc0ffee0ddf00d,0xa123456789abcdef),((1<<64)-1,(1<<63)+1)]:
   for signs in range(4):
    for steps in [1,2,8,max(3,(gap+62)//63+1)]:
     a=((eb+gap)<<64)|ai|((signs&1)<<79);b=(eb<<64)|bi|((signs>>1)<<79)
     cw=0xff|([0,2,3][index%3]<<8)|((index//3%4)<<10)|((index//12%2)<<12)
     yield f'FPREM-partial-gap{gap}-pair{ai:X}-{bi:X}-sign{signs}-iterations{steps}',image(a,b,0,0,index%8,cw,index%16,0),steps
     index+=1
 # Tiny PC/RC questions distinguish exact64 policy from emulator tiny rounding.
 for bit in [0,1,15,16,31,32,52,53,62]:
  for odd in [1,3,5,0x12345,0x123456789]:
   bi=(1<<63)+odd;ai=((1<<bit)*pow(1<<63,-1,bi))%bi
   if ai<1<<63:ai+=bi
   if ai<1<<64:break
  assert ai<1<<64
  for signs in range(4):
   for pc in [0,2,3]:
    for rc in range(4):
     a=(65<<64)|ai|((signs&1)<<79);b=(1<<64)|bi|((signs>>1)<<79);cw=0xff|(pc<<8)|(rc<<10)
     yield f'FPREM-partial-tiny-bit{bit}-sign{signs}-PC{pc}-RC{rc}',image(a,b,0,0,index%8,cw,index%16,0),1
     index+=1
 assert index==1008
