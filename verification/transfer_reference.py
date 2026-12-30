# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent architectural state model for normal register transfers."""
from load_reference import convert
from extract_reference import extract
from constant_reference import constant

INDEFINITE=0xffffc000000000000000
VALUES=[7,-3,5,11,-13,17,-19,23]
INITIAL=[convert(2,n&((1<<64)-1))[0] for n in VALUES]
GROUPS=[(0xd9c0,1),(0xddd0,2),(0xddd8,3),(0xd9d8,3),(0xdfd0,3),(0xdfd8,3),
        (0xd9c8,4),(0xddc8,4),(0xdfc8,4),(0xdfc0,9)]
SINGLE=[(0xd9e0,5),(0xd9e1,6),(0xd9ee,7),(0xd9e8,8),(0xd9f4,10)]+[(code,code-0xd9e9+11) for code in range(0xd9e9,0xd9ee)]


def encodings():
    return [(base+i,op,i) for base,op in GROUPS for i in range(8)]+[(code,op,code&7) for code,op in SINGLE]


def execute(op,index,top,empty,im):
    payload=INITIAL.copy()
    tags=[3 if empty&(1<<slot) else 0 for slot in range(8)]
    source=(top+index)%8
    if op==9:
        tags[source]=3;tags[top]=3
        return (top+1)%8,tags,payload,0,0
    is_constant=op in [7,8] or op>=11
    push=op in [1,10] or is_constant
    destination=(top-1)%8 if push else source if op in [2,3,4] else top
    invalid=(push and tags[destination]!=3) or (not is_constant and tags[source if op==1 else top]==3) or (op==4 and tags[source]==3)
    if invalid and not im:
        return top,tags,payload,1,2
    if invalid and op==10:
        if tags[destination]!=3:
            # Original occupied-push exit writes one indefinite only;
            # old ST0 and its tag remain intact, even if logically empty.
            payload[destination],tags[destination]=INDEFINITE,2
            return destination,tags,payload,1,0
        return top,tags,payload,0,1
    if op==10:
        sig,exp,st,et,unsupported=extract(payload[top])
        assert not unsupported
        payload[top],tags[top]=exp,et
        payload[destination],tags[destination]=sig,st
        return destination,tags,payload,0,0
    flags=int(invalid)
    if op==4:
        for slot in {top,source}:
            if tags[slot]==3:
                payload[slot],tags[slot]=INDEFINITE,2
        payload[top],payload[source]=payload[source],payload[top]
        tags[top],tags[source]=tags[source],tags[top]
    else:
        if invalid:
            value,tag=INDEFINITE,2
        elif is_constant:
            low=0xee if op==7 else 0xe8 if op==8 else 0xe9+op-11
            value=constant(low);tag=1 if value==0 else 0
        else:
            slot=source if op==1 else top
            value,tag=payload[slot],tags[slot]
            if op==5:
                value^=1<<79
            elif op==6:
                value&=(1<<79)-1
        payload[destination],tags[destination]=value,tag
        if push:
            top=destination
        elif op==3:
            tags[top]=3
            top=(top+1)%8
    return top,tags,payload,flags,0


def packed_vectors():
    for opcode,op,index in encodings():
        for top in range(8):
            empties={0,1<<top,1<<((top+index)%8),1<<((top-1)%8)}
            if op in [7,8] or op>=11:empties|={255,(1<<top)|(1<<((top-1)%8))}
            for empty in sorted(empties):
                # Constants keep full payload for every PC/RC, including the
                # reserved arithmetic PC encoding: these are exact transfers.
                modes=[(pc,rc) for pc in range(4) for rc in range(4)] if op in [7,8] or op>=11 else [(3,0)]
                for pc,rc in modes:
                    for im in range(2):
                        new_top,tags,payload,flags,code=execute(op,index,top,empty,im)
                        tag_word=sum(tag<<(2*slot) for slot,tag in enumerate(tags))
                        all_payload=sum(value<<(80*slot) for slot,value in enumerate(payload))
                        packed=0
                        for value,width in [(opcode,16),(top,3),(empty,8),(0xfe|im|(pc<<8)|(rc<<10),16),
                                            (new_top,3),(tag_word,16),(flags,6),(code,2),(all_payload,640)]:
                            packed=(packed<<width)|value
                        yield packed
