# SPDX-License-Identifier: GPL-3.0-or-later
"""Bounded original OMF16 linker for an isolated reference-software harness.

Intel 121748-001 pp. 14-21,63,70-73. No arithmetic implementation imported.
Objects and derived images stay local/RAM; returned reports contain metadata.
"""
from copy import deepcopy
from inspect_omf16 import Reader,FormatError,inspect,records


def expanded(r,origin=0,depth=1):
    if depth>17:raise FormatError('LIDATA depth')
    repeat,count=r.word(),r.word()
    if not repeat:raise FormatError('zero repeat')
    data=bytearray();mapping={}
    if count:
        for _ in range(count):
            child,childmap=expanded(r,origin,depth+1);base=len(data);data.extend(child)
            for k,positions in childmap.items():mapping.setdefault(k,[]).extend(base+p for p in positions)
    else:
        n=r.byte();start=r.pos-origin;data.extend(r.take(n))
        mapping={start+i:[i] for i in range(n)}
    if len(data)*repeat>65536:raise FormatError('LIDATA size')
    return data*repeat,{k:[p+i*len(data) for i in range(repeat) for p in positions] for k,positions in mapping.items()}


def datum(r,method,frame=False):
    if method<=2:return r.index()
    if method==3:return r.word()
    if frame and method in [4,5]:return None
    raise FormatError('unsupported fixup method')


def fixups(body,threads):
    r=Reader(body);result=[]
    while r.remaining():
        first=r.byte()
        if not first&128:
            frame=bool(first&64);method=(first>>2)&7;slot=first&3
            if first&32:raise FormatError('reserved thread bit')
            threads[frame,slot]=(method,datum(r,method,frame));continue
        if first&32:raise FormatError('24-bit displacement unsupported')
        location=(first>>2)&7;offset=((first&3)<<8)|r.byte();spec=r.byte()
        if location>4:raise FormatError('unsupported fixup location')
        if spec&128:
            frame=threads.get((True,(spec>>4)&7))
            if frame is None:raise FormatError('undefined frame thread')
        else:
            method=(spec>>4)&7;frame=(method,datum(r,method,True))
        if spec&8:
            target=threads.get((False,spec&3))
            if target is None:raise FormatError('undefined target thread')
        else:
            method=spec&3;target=(method,datum(r,method))
        displacement=0 if spec&4 else r.word()
        result.append(dict(location=location,offset=offset,segment_relative=bool(first&64),
            frame=frame,target=target,displacement=displacement,secondary=bool(spec&4)))
    return result


def modules(data,label):
    metadata=inspect(data);result=[];active=None;index=0;threads={};last=None
    for _,kind,body in records(data):
        r=Reader(body)
        if kind in [0x80,0x82] and active is None:
            active=deepcopy(metadata['modules'][index]);active.update(uid=f'{label}:{index}',data=[],groups=[])
            index+=1;threads={};last=None;continue
        if active is None:continue
        if kind in [0xA0,0xA2]:
            segment,offset=r.index(),r.word();origin=r.pos
            if kind==0xA0:
                payload=bytearray(r.take(r.remaining()));mapping={i:[i] for i in range(len(payload))}
            else:
                payload=bytearray();mapping={}
                while r.remaining():
                    child,childmap=expanded(r,origin);base=len(payload);payload.extend(child)
                    for k,positions in childmap.items():mapping.setdefault(k,[]).extend(base+p for p in positions)
            last=dict(segment=segment,offset=offset,payload=payload,mapping=mapping,fixups=[])
            active['data'].append(last)
        elif kind==0x9C:
            decoded=fixups(body,threads)
            if decoded and last is None:raise FormatError('fixup without data')
            if last is not None:last['fixups'].extend(decoded)
        elif kind==0x9A:
            r.index();components=[]
            while r.remaining():
                if r.byte()!=255:raise FormatError('group component')
                components.append(r.index())
            active['groups'].append(components)
        elif kind==0x8A:
            result.append(active);active=None
    return result


def link(selected,start=0x40000,segment_gap=0):
    """Locate disjoint paragraph-aligned segments; reject undefined frames/targets."""
    if start<0x40000 or start%16 or not 0<=segment_gap<=256 or segment_gap%16:
        raise FormatError('invalid harness layout')
    bases={};cursor=start;symbols={}
    for m in selected:
        for segment in m['segments']:
            if segment['absolute_address'] is not None:raise FormatError('absolute segments not in harness profile')
            alignment=256 if segment['alignment_code']==4 else 16
            cursor=(cursor+alignment-1)//alignment*alignment
            bases[m['uid'],segment['index']]=cursor if segment['length'] else 0
            if segment['page_resident'] and segment['length']>256:raise FormatError('page-resident range')
            if segment['length']:cursor+=segment['length']+segment_gap
    if cursor>=0xF0000:raise FormatError('located image outside harness range')
    def seg(m,index):
        try:return bases[m['uid'],index]
        except KeyError as exc:raise FormatError('undefined segment fixup') from exc
    def group(m,index):
        if not 1<=index<=len(m['groups']):raise FormatError('undefined group')
        return min(seg(m,i) for i in m['groups'][index-1])
    for m in selected:
        for public in m['publics']:
            if public['name'] in symbols:raise FormatError('duplicate provider')
            base=seg(m,public['segment']) if public['segment'] else 16*public['absolute_frame']
            frame=group(m,public['group']) if public['group'] else base
            symbols[public['name']]=dict(address=base+public['offset'],frame=frame,provider=m['uid'])
    def external(m,index):
        if not 1<=index<=len(m['externals']):raise FormatError('undefined external index')
        name=m['externals'][index-1]['name']
        if name not in symbols:raise FormatError('unresolved external '+name)
        return symbols[name]
    def referent(m,pair):
        method,value=pair
        if method==0:
            base=seg(m,value);return base,base
        if method==1:
            base=group(m,value);return base,base
        if method==2:
            p=external(m,value);return p['address'],p['frame']
        if method==3:return 16*value,16*value
        raise FormatError('target method')
    image=bytearray(0x100000);coverage=bytearray(0x100000);patches=[];overlaps=dict(identical=0,different=0)
    for m in selected:
        for e in m['externals']:
            if e['name'] not in symbols:raise FormatError('unresolved external '+e['name'])
        for block in m['data']:
            payload=bytearray(block['payload']);address=seg(m,block['segment'])+block['offset']
            for f in block['fixups']:
                target,target_frame=referent(m,f['target']);target+=f['displacement']
                fm,value=f['frame']
                if fm<=3:frame=referent(m,(fm,value))[1]
                elif fm==4:frame=seg(m,block['segment'])
                elif fm==5:frame=target_frame
                else:raise FormatError('frame method')
                if frame%16:raise FormatError('frame not paragraph aligned')
                loc=f['location'];width={0:1,1:2,2:2,3:4,4:1}[loc]
                positions=block['mapping'].get(f['offset'])
                if not positions:raise FormatError('fixup points to iterated-data metadata')
                for pos in positions:
                    if any(pos+i not in block['mapping'].get(f['offset']+i,[]) for i in range(width)):
                        raise FormatError('fixup spans discontinuous data')
                    if f['segment_relative']:
                        delta=target-frame
                        if not 0<=delta<=65535:raise FormatError('target outside frame')
                    else:
                        if loc not in [0,1]:raise FormatError('self-relative location kind')
                        delta=target-(address+pos+width)
                        if loc==0 and not -128<=delta<=127:raise FormatError('short relative range')
                        if loc==1 and not -32768<=delta<=32767:raise FormatError('relative range')
                    def add(offset,n,value):
                        old=int.from_bytes(payload[offset:offset+n],'little');mask=(1<<(n*8))-1
                        payload[offset:offset+n]=((old+value)&mask).to_bytes(n,'little')
                    if loc==0:add(pos,1,delta)
                    elif loc==1:add(pos,2,delta)
                    elif loc==2:add(pos,2,frame//16)
                    elif loc==3:add(pos,2,delta);add(pos+2,2,frame//16)
                    elif loc==4:add(pos,1,delta>>8)
                    patches.append(dict(module=m['uid'],address=address+pos,kind=loc,segment_relative=f['segment_relative']))
            for i,value in enumerate(payload):
                where=address+i
                if coverage[where]:overlaps['identical' if image[where]==value else 'different']+=1
                image[where]=value;coverage[where]=1
    report=dict(segment_bases=[dict(module=uid,index=index,address=value) for (uid,index),value in bases.items()],
        symbols=symbols,patch_count=len(patches),patch_kinds={str(k):sum(p['kind']==k for p in patches) for k in range(5)},
        overlap_events=overlaps,layout_start=start,layout_end=cursor,segment_gap=segment_gap,
        policy='Disjoint paragraph segments; additive fixups per record, then ordered record initialization writes. No complete vendor-linker equivalence claim.')
    return image,report
