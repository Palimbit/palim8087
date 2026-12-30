# SPDX-License-Identifier: GPL-3.0-or-later
"""Frozen dense/interleaved challenge; own rational expected results, no chip oracle."""
import random
from load_reference import decode_extended,encode_normal,power_two
from unnormal_dominant_reference import selected
from unnormal_add_reference import pack

def vectors(legacy,stats):
 rng=random.Random(0x8087D06)
 stats.update(groups=8192,requests=0,admitted=0,rejected=0,dense_targets=0,normal_B=0,unnormal_B=0,lower_raw_exponent_B=0,PC={str(k):0 for k in [0,2,3]})
 def emit(op,a,b,pc,rc,masks,result):
  stats['requests']+=1
  return pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(masks,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])
 for i in range(8192):
  leading=1+i%63;pc=[0,2,3][i%3];rc=i//3%4;masks=[0,8,16,63][i//12%4];precision={0:24,2:53,3:64}[pc];grid=1<<(64-precision)
  sig=(1<<(63-leading))|rng.getrandbits(63-leading)
  if i%2==0 and grid<(1<<62):
   sig=max(grid*2,(sig//grid)*grid);sig=min((1<<63)-grid,sig)
  sig=max(sig,3)
  smaller=[1,sig-1,max(1,sig//2),rng.randrange(1,sig)][i%4]
  if i%2==0 and sig>=grid*2:smaller=max(grid,min(sig-grid,(smaller//grid)*grid))
  exponent=[1,leading,leading+1,16383+leading,32766][i%5];bexp=exponent
  if i%5==3:bexp=max(1,exponent-1);stats['lower_raw_exponent_B']+=1
  elif i%5==4:bexp=max(1,exponent-67);stats['lower_raw_exponent_B']+=1
  a=(exponent<<64)|sig;b=(bexp<<64)|smaller
  if i%3==0 and decode_extended(b)>=power_two(-16382):b=encode_normal(decode_extended(b))
  stats['normal_B' if b>>63&1 else 'unnormal_B']+=1
  stats['dense_targets']+=int(sig.bit_count()>2);stats['PC'][str(pc)]+=1
  signs=i//15%4;a|=(signs&1)<<79;b|=(signs>>1)<<79
  if i%7==0:a,b=b,a
  op=i//7%2;expected=selected(op,a,b,pc);stats['rejected' if expected[3] else 'admitted']+=1
  yield emit(op,a,b,pc,rc,masks,expected)
  # Interleave old paths without INIT: normal add, reserved-PC rejection,
  # normal multiply, exact old unnormal/zero, recurring normal division.
  one=0x3fff8000000000000000;tiny=((16383-precision)<<64)|(1<<63)
  yield emit(0,one,tiny,pc,rc,masks,legacy(0,one,tiny,pc,rc,masks))
  yield emit(op,a,b,1,rc,masks,(0,3,0,1,0))
  x=one|rng.getrandbits(63);y=0x3ffe8000000000000000|rng.getrandbits(63)
  yield emit(2,x,y,pc,rc,masks,legacy(2,x,y,pc,rc,masks))
  z=((16383+leading)<<64)|(1<<(63-leading))|((i%2)<<79)
  yield emit(0,z,(i//2%2)<<79,3,rc,masks,legacy(0,z,(i//2%2)<<79,3,rc,masks))
  yield emit(3,one,0x4000c000000000000000,pc,rc,masks,legacy(3,one,0x4000c000000000000000,pc,rc,masks))
 assert stats['requests']==49152 and stats['admitted'] and stats['rejected'] and stats['dense_targets']>1000
