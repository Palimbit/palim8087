# SPDX-License-Identifier: GPL-3.0-or-later
"""Own retained-state chains through tiny partial output and masked D continuation."""
from remainder_reference import evaluate,tag
from remainder_denormal_reference import selected
from scale_nan_remainder_c2_reference import image,pack
from load_reference import decode_extended,encode_normal,power_two

def vectors():
 chains=0;denormal_steps=0
 for requested_gap in [64,65,126,127,128,1024,32765]:
  for eb in [1,2,3]:
   gap=min(requested_gap,32766-eb)
   for sa,sb in [(1<<63,1<<63),(0xbadc0ffee0ddf00d,0xa123456789abcdef),((1<<64)-1,(1<<63)+1)]:
    for signs in range(4):
     precision,rounding=[0,2,3][chains%3],chains//3%4
     cw=0xff|(precision<<8)|(rounding<<10)|((chains//12%2)<<12)
     b=(eb<<64)|sb|((signs>>1)<<79);initial=((eb+gap)<<64)|sa|((signs&1)<<79)
     aa=initial;cc=chains%16;cm=15;step=0;flags=0
     continued_denormal=False
     while True:
      ta=tag(aa);v=evaluate(aa,b,ta,0,cc,cm,1,precision=precision,rounding=rounding)
      data,newtag,exc,unsupported,newcc,newcm,cycles=v
      assert not unsupported,(gap,step,'excluded quotient')
      if ta==2:
       continued_denormal=True
       denormal_steps+=1
       assert exc&2 and not newcc&4
      im=image(aa,b,ta,0,chains%8,cw,cc,flags)
      yield (int(step==0)<<869)|pack(im,0xd9f8,data,0,exc,1,10,newcc,newcm)
      aa=data;cc=newcc;cm=newcm;flags|=exc;step+=1
      assert step<=524
      if not cc&4:break
     av,bv=decode_extended(initial),decode_extended(b);q=abs(av/bv)//1;rem=av-(-q if av/bv<0 else q)*bv
     if not rem:expected=(initial>>79)<<79
     elif abs(rem)>=power_two(-16382):expected=encode_normal(rem)
     else:
      units=abs(rem)/power_two(-16445);assert units.denominator==1
      expected=((initial>>79)<<79)|int(units)
      if continued_denormal:
       expected=selected(expected,b,1,1,precision=precision,rounding=rounding)[0]
     assert aa==expected,(gap,aa,expected)
     chains+=1
 assert chains==252 and denormal_steps>0
