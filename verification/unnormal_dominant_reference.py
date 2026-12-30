# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact rational-grid dominant-unnormal add/sub, no inexact or tiny inference."""
import json
from itertools import product
from pathlib import Path
from arithmetic_reference import evaluate
from load_reference import decode_extended,power_two,convert
from unnormal_add_reference import pack
from memory_reference import evaluate as memory,FORMATS
LEADING=[1,2,23,24,52,53,62,63]

def selected(op,a,b,pc):
 reject=(0,3,0,1,0)
 if op>=2 or pc==1:return reject
 finite=lambda v:0<(v>>64&32767)<32767 and v&((1<<64)-1)!=0
 if not all(finite(v) for v in [a,b]):return reject
 av,bv=decode_extended(a),decode_extended(b)
 if abs(av)==abs(bv):return reject
 source=a if abs(av)>abs(bv) else b
 if source>>63&1:return reject
 value=av+(-bv if op==1 else bv);exp=source>>64&32767
 grid=abs(value)/power_two(exp-16383-{0:24,2:53,3:64}[pc]+1)
 raw=abs(value)/power_two(exp-16383-63)
 if abs(value)<power_two(-16382) or grid.denominator!=1 or not 0<raw<1<<63:return reject
 assert raw.denominator==1
 data=(int(value<0)<<79)|(exp<<64)|int(raw);assert decode_extended(data)==value
 return data,0,0,0,0

def pair(leading,both,neighbor,base=16383):
 a=((base+leading)<<64)|(1<<(63-leading))
 b=(((base+leading-1)<<64)|(1<<(63-leading))) if both else (((base-3)<<64)|(1<<63))
 return a,b+neighbor

def primitive_vectors():
 for leading,pc,both,neighbor,signs,reverse,op,rc in product(range(1,64),[0,2,3],range(2),range(2),range(4),range(2),range(2),range(4)):
  a,b=pair(leading,both,neighbor);a|=(signs&1)<<79;b|=(signs>>1)<<79
  if reverse:a,b=b,a
  result=selected(op,a,b,pc);assert evaluate(op,a,b,pc,rc)==result
  yield pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(63,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])
 # Equal magnitudes, normalized carry, true tiny and raw noncanonical boundaries.
 for leading,base,pc,op,rc in product(LEADING,[1,2,32702],[0,2,3],range(2),range(4)):
  a=((base+leading)<<64)|(1<<(63-leading));b=((base+leading-1)<<64)|(1<<(63-leading))
  result=selected(op,a,b,pc);assert evaluate(op,a,b,pc,rc)==result
  yield pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(0,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])

 # Exactly representable on the normalized PC grid, half a raw-PC quantum.
 for pc in [0,2]:
  precision={0:24,2:53}[pc]
  for leading,signs,op,rc in product(range(1,precision),range(4),range(2),range(4)):
   a=((16383+leading)<<64)|(1<<(63-leading))|((signs&1)<<79)
   b=((16383+leading-precision)<<64)|(1<<63)|((signs>>1)<<79)
   result=selected(op,a,b,pc);assert evaluate(op,a,b,pc,rc)==result and result[3]
   yield pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(63,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])
 for op,pc,rc in product(range(2),[0,2,3],range(4)):
  a=(16383<<64)|(3<<61);b=(16382<<64)|(1<<63);result=selected(op,a,b,pc)
  assert evaluate(op,a,b,pc,rc)==result
  yield pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(63,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])

def slice_vectors():
 rows=[r for r in json.loads((Path(__file__).parent/'arithmetic-encodings.json').read_bytes())['rows'] if r['operation']<2]
 for leading,pc,both,neighbor,signs,row,rc in product(LEADING,[0,2,3],range(2),range(2),range(4),rows,[0,3]):
  a,b=pair(leading,both,neighbor);a|=(signs&1)<<79;b|=(signs>>1)<<79
  left,right=(b,a) if row['reverse'] else (a,b);result=selected(row['operation'],left,right,pc)
  assert evaluate(row['operation'],left,right,pc,rc)==result
  opcode=int(row['opcode'],16)<<8|0xc0|row['reg']<<3|1;cw=0xff|(pc<<8)|(rc<<10)
  yield pack([(a,80),(b,80),(opcode,16),(cw,16),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(row['destination_indexed'],1),(row['pop'],1)])

def memory_vectors():
 for leading,pc,signs,rc,masks,opcode,group in product(LEADING,[0,2,3],range(4),range(4),[0,63],FORMATS,[0,4,5]):
  a=((signs&1)<<79)|((16386+leading)<<64)|(1<<(63-leading));fmt,bits=FORMATS[opcode]
  source=((1 if signs>>1==0 else (1<<(bits*8))-1) if fmt<3 else (0x3e000000 if opcode==0xd8 else 0x3fc0000000000000)|((signs>>1)<<((bits*8)-1)))
  instruction=opcode<<8|group<<3;cw=0xc0|masks|(pc<<8)|(rc<<10);result=memory(instruction,a,source,cw,False)
  b,*_=convert(fmt,source);left,right=(b,a) if group==5 else (a,b);direct=selected(0 if group==0 else 1,left,right,pc)
  assert result[2]==(1 if direct[3] else 0)
  yield pack([(a,80),(instruction,16),(source,80),(cw,16),(0,1),(result[0],80),(result[1],2),(result[2],2),(result[3],6),(int(result[4]),1),(result[5],4),(result[6],4)])
 for opcode,bits,expo in [(0xd8,32,-149),(0xdc,64,-1074)]:
  for leading,pc,signs,rc,dm,group in product(LEADING,[0,2,3],range(4),range(4),range(2),[0,4,5]):
   a=((signs&1)<<79)|((16383+expo+3+leading)<<64)|(1<<(63-leading));source=1|((signs>>1)<<(bits-1));instruction=opcode<<8|group<<3;cw=0xfd|(dm<<1)|(pc<<8)|(rc<<10);result=memory(instruction,a,source,cw,False)
   assert dm or result[2:4]==(2,2)
   yield pack([(a,80),(instruction,16),(source,80),(cw,16),(0,1),(result[0],80),(result[1],2),(result[2],2),(result[3],6),(int(result[4]),1),(result[5],4),(result[6],4)])


def contexts():
 from unnormal_dominant_observations import observations
 from scale_nan_remainder_c2_reference import pack as context_pack
 for group,name,im,opcode in observations():
  if group!='UAD':continue
  a=int.from_bytes(im[14:24],'little');b=int.from_bytes(im[24:34],'little');cw=int.from_bytes(im[:2],'little')
  result=selected(int(opcode=='d8 e1'),a,b,cw>>8&3)
  data,tag,flags,unsupported,increased=result
  yield context_pack(im,int(opcode.replace(' ',''),16),a if unsupported else data,int(bool(unsupported)),0,int(not unsupported),10,0,0)
