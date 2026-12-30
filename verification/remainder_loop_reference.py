# SPDX-License-Identifier: GPL-3.0-or-later
"""Own whole-operation FPREM chains; exact final remainder, historical per-step CC policy."""
from remainder_reference import evaluate
from remainder_partial_reference import result
from scale_nan_remainder_c2_reference import image,pack
from load_reference import decode_extended,encode_normal

def vectors():
 chains=0
 for gap in [64,65,126,127,128,255,1024,32702]:
  for sa,sb in [(1<<63,1<<63),(0xbadc0ffee0ddf00d,0xa123456789abcdef),((1<<64)-1,(1<<63)+1)]:
   for signs in range(4):
    cw=0xff|([0,2,3][chains%3]<<8)|((chains//3%4)<<10)|((chains//12%2)<<12)
    b=(64<<64)|sb|((signs>>1)<<79);initial=((64+gap)<<64)|sa|((signs&1)<<79)
    aa=initial;cc=chains%16;cm=15;step=0;flags=32
    while True:
     v=evaluate(aa,b,1 if aa&((1<<79)-1)==0 else 0,0,cc,cm,1)
     data,tag,exc,unsupported,newcc,newcm,cycles=v
     assert not unsupported,(gap,step,'pre-existing excluded quotient')
     if cc&4 and step:assert (aa>>64&32767)>=1 or aa&((1<<79)-1)==0
     im=image(aa,b,1 if aa&((1<<79)-1)==0 else 0,0,chains%8,cw,cc,flags)
     row=pack(im,0xd9f8,data,0,exc,1,10,newcc,newcm)
     yield (int(step==0)<<869)|row
     aa=data;cc=newcc;cm=newcm;flags|=exc;step+=1
     assert step<=522,'mathematical progress bound'
     if not cc&4:break
    av,bv=decode_extended(initial),decode_extended(b);q=abs(av/bv)//1;rem=av-(-q if av/bv<0 else q)*bv
    expected=encode_normal(rem) if rem else (initial>>79)<<79
    assert aa==expected,(gap,aa,expected)
    chains+=1
 assert chains==96
