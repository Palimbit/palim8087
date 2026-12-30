# SPDX-License-Identifier: GPL-3.0-or-later
"""Exact S-70/S-71 PC64 unnormal/true-zero fixtures, not native chip answers."""
import json
from pathlib import Path
from arithmetic_reference import evaluate
from unnormal_add_reference import pack


def pairs():
    for leading in range(1,64):
        for exponent in [leading+1,16383,32766]:
            for sig in [1<<(63-leading),((1<<64)-1)>>leading]:
                yield (exponent<<64)|sig,0
    # Preserve explicit out-of-domain boundaries rather than normalize tiny
    # unnormals, pseudo-zero, denormal or special inputs through the new path.
    for leading in range(1,64):
        for exponent in sorted({1,leading}):yield (exponent<<64)|(1<<(63-leading)),0
    for value in [1,1<<63,16383<<64,0x7fff8000000000000000,0x7fffc000000000000001]:yield value,0


def primitive_vectors():
    for index,(a,b) in enumerate(pairs()):
        for signs in range(4):
            x,y=a|((signs&1)<<79),b|((signs>>1)<<79)
            for reverse in range(2):
                aa,bb=(y,x) if reverse else (x,y)
                for op in range(2):
                    for pc in range(4):
                        for rc in range(4):
                            masks=[63,0,47,55][(index+signs+reverse+op+pc+rc)%4]
                            result=evaluate(op,aa,bb,pc,rc,masks)
                            yield pack([(op,2),(aa,80),(bb,80),(pc,2),(rc,2),(masks,6),
                                (result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])
    # Multiplication/division must not accidentally inherit this add/sub path.
    for leading in [1,10,32,63]:
        a=(16383<<64)|(1<<(63-leading))
        for reverse in range(2):
            for op in [2,3]:
                aa,bb=(0,a) if reverse else (a,0);result=evaluate(op,aa,bb,3,0)
                yield pack([(op,2),(aa,80),(bb,80),(3,2),(0,2),(63,6),
                    (result[0],80),(result[1],2),(result[2],6),(result[3],1),(result[4],1)])


def slice_vectors():
    rows=json.loads((Path(__file__).resolve().parent/'arithmetic-encodings.json').read_text())['rows']
    rows=[r for r in rows if r['operation']<2]
    # All register add/sub/reverse/indexed/pop forms at PC64, signs, RC and TOP.
    for leading in [1,2,10,11,24,31,32,40,62,63]:
        for exponent in [leading+1,16383,32766]:
            a=(exponent<<64)|(((1<<64)-1)>>leading)
            for signs in range(4):
                for reverse in range(2):
                    x=a|((signs&1)<<79);y=(signs>>1)<<79
                    aa,bb=(y,x) if reverse else (x,y)
                    for row in rows:
                        for pc in ([0,1,2,3] if leading==1 and exponent==16383 else [3]):
                            for rc in range(4):
                                masks=[63,0,47,55][(leading+signs+rc)%4];cw=0xc0|masks|(pc<<8)|(rc<<10)
                                left,right=(bb,aa) if row['reverse'] else (aa,bb)
                                result=evaluate(row['operation'],left,right,pc,rc,masks)
                                opcode=(int(row['opcode'],16)<<8)|0xc0|(row['reg']<<3)|1
                                yield pack([(aa,80),(bb,80),(opcode,16),(cw,16),(result[0],80),
                                    (result[1],2),(result[2],6),(result[3],1),(row['destination_indexed'],1),(row['pop'],1)])
