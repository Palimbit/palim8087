# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact reduced-PC unnormal/zero domains; independent rational-grid checks."""
import json
from pathlib import Path
from itertools import product
from arithmetic_reference import evaluate
from load_reference import decode_extended,power_two,convert
from memory_reference import evaluate as memory,FORMATS
from unnormal_add_reference import pack

LEADING=[1,23,24,52,53,63]

def expected(op,a,b,pc):
 source=a if a&((1<<79)-1) else b
 value=decode_extended(a)+(-decode_extended(b) if op==1 else decode_extended(b))
 exponent=source>>64&32767
 grid=abs(value)/power_two(exponent-16383-{0:24,2:53}[pc]+1)
 supported=abs(value)>=power_two(-16382) and grid.denominator==1
 if not supported:return 0,3,0,1,0
 significand=abs(value)/power_two(exponent-16383-63)
 assert significand.denominator==1 and 0<significand<1<<63
 result=(int(value<0)<<79)|(exponent<<64)|int(significand)
 assert decode_extended(result)==value
 return result,0,0,0,0

def signatures(leading,pc):
 p={0:24,2:53}[pc];unit=1<<(64-p);single=1<<(63-leading)
 coarse=(((1<<(64-leading))-1)//unit)*unit
 return sorted({single,coarse or single,single|1,single|(unit//2)})

def primitive_vectors():
 for leading,pc in product(range(1,64),[0,2]):
  for sig in signatures(leading,pc):
   for exponent,signs,reverse,op,rc in product([leading,leading+1,32766],range(4),range(2),range(2),range(4)):
    x=((signs&1)<<79)|(exponent<<64)|sig;z=(signs>>1)<<79;a,b=(z,x) if reverse else (x,z)
    result=expected(op,a,b,pc);assert evaluate(op,a,b,pc,rc)==result
    masks=[0,47,55,63][(leading+signs+reverse+op+rc)%4]
    yield pack([(op,2),(a,80),(b,80),(pc,2),(rc,2),(masks,6),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])

def slice_vectors():
 rows=[r for r in json.loads((Path(__file__).parent/'arithmetic-encodings.json').read_text())['rows'] if r['operation']<2]
 for leading,pc,neighbor,exponent,signs,reverse,row,rc in product(LEADING,[0,2],range(2),[64,16383],range(4),range(2),rows,range(4)):
  unit=1<<(64-{0:24,2:53}[pc]);sig=((((1<<(64-leading))-1)//unit)*unit or (1<<(63-leading)))+neighbor
  x=((signs&1)<<79)|(exponent<<64)|sig;z=(signs>>1)<<79;a,b=(z,x) if reverse else (x,z)
  left,right=(b,a) if row['reverse'] else (a,b);result=expected(row['operation'],left,right,pc)
  masks=[0,47,55,63][(leading+signs+rc)%4];cw=0xc0|masks|(pc<<8)|(rc<<10)
  assert evaluate(row['operation'],left,right,pc,rc,masks)==result
  opcode=int(row['opcode'],16)<<8|0xc0|row['reg']<<3|1
  yield pack([(a,80),(b,80),(opcode,16),(cw,16),(result[0],80),(result[1],2),(result[2],6),(result[3],1),(row['destination_indexed'],1),(row['pop'],1)])

def memory_vectors():
 counter=0
 for leading,pc,neighbor,signs,rc,masks,opcode,group in product(LEADING,[0,2],range(2),range(4),range(4),[0,63],FORMATS,[0,4,5]):
  unit=1<<(64-{0:24,2:53}[pc]);sig=((((1<<(64-leading))-1)//unit)*unit or (1<<(63-leading)))+neighbor
  a=((signs&1)<<79)|(16383<<64)|sig;source=(signs>>1)<<(31 if opcode==0xd8 else 63) if opcode in [0xd8,0xdc] else 0
  instruction=opcode<<8|group<<3;cw=0xc0|masks|(pc<<8)|(rc<<10)
  b,*_=convert(FORMATS[opcode][0],source);left,right=(b,a) if group==5 else (a,b)
  direct=expected(0 if group==0 else 1,left,right,pc);result=memory(instruction,a,source,cw,False)
  assert result[:4]==(direct[0] if not direct[3] else a,direct[1] if not direct[3] else 0,1 if direct[3] else 0,0)
  yield pack([(a,80),(instruction,16),(source,80),(cw,16),(0,1),(result[0],80),(result[1],2),(result[2],2),(result[3],6),(int(result[4]),1),(result[5],4),(result[6],4)]);counter+=1
 # Converted memory denormals are exact on their matching PC grid. D still
 # precedes arithmetic when unmasked, survives successful completion if masked.
 for opcode,bits,pc in [(0xd8,32,0),(0xdc,64,2)]:
  for source_sign,zero_sign,group,rc,masks in product(range(2),range(2),[0,4,5],range(4),[61,63]):
   a=zero_sign<<79;source=1|(source_sign<<(bits-1));instruction=opcode<<8|group<<3;cw=0xc0|masks|(pc<<8)|(rc<<10)
   result=memory(instruction,a,source,cw,False);b,*_=convert(FORMATS[opcode][0],source)
   direct=expected(0 if group==0 else 1,*((b,a) if group==5 else (a,b)),pc)
   assert not direct[3] and result[2:4]==((0,2) if masks&2 else (2,2))
   assert result[0]==(direct[0] if masks&2 else a)
   yield pack([(a,80),(instruction,16),(source,80),(cw,16),(0,1),(result[0],80),(result[1],2),(result[2],2),(result[3],6),(int(result[4]),1),(result[5],4),(result[6],4)])
