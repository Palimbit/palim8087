# SPDX-License-Identifier: GPL-3.0-or-later
"""Passive bounded Intel OMF16 metadata inspection; no loader or disassembler.

Original implementation from Intel 121748-001 (1981), pp. 12, 24-34,
44-47, 63 and 68. It never emits data-record payloads or executes objects.
FIXUPP, types, MODEND start data and library indexes remain opaque.
"""
from collections import Counter
import hashlib


class FormatError(ValueError):
    pass


class Reader:
    def __init__(self,data):self.data=data;self.pos=0
    def take(self,n):
        if n<0 or self.pos+n>len(self.data):raise FormatError('truncated field')
        result=self.data[self.pos:self.pos+n];self.pos+=n;return result
    def byte(self):return self.take(1)[0]
    def word(self):return int.from_bytes(self.take(2),'little')
    def index(self):
        first=self.byte()
        return ((first&127)<<8)|self.byte() if first&128 else first
    def name(self):
        n=self.byte()
        if n>40:raise FormatError('name exceeds Intel profile')
        try:return self.take(n).decode('ascii')
        except UnicodeDecodeError as exc:raise FormatError('non-ASCII name') from exc
    def end(self):
        if self.pos!=len(self.data):raise FormatError('unexpected trailing fields')
    def remaining(self):return len(self.data)-self.pos


def records(data):
    if not data or len(data)>4*1024*1024:raise FormatError('object size outside profile')
    r=Reader(data)
    while r.remaining():
        offset=r.pos;kind=r.byte();n=r.word()
        if n<1:raise FormatError('zero record length')
        body=r.take(n)
        if (kind+(n&255)+(n>>8)+sum(body))&255:raise FormatError('record checksum mismatch')
        yield offset,kind,body[:-1]


def iterated_size(r,depth=1):
    if depth>17:raise FormatError('iterated-data nesting exceeds Intel limit')
    repeat,children=r.word(),r.word()
    if not repeat:raise FormatError('zero iteration repeat')
    if children:
        size=sum(iterated_size(r,depth+1) for _ in range(children))
    else:
        n=r.byte();r.take(n);size=n
    total=repeat*size
    if total>65536:raise FormatError('expanded data exceeds segment limit')
    return total


def inspect(data):
    tally=Counter();modules=[];current=None;library=False;last_data=False;declared_bytes=0
    for offset,kind,body in records(data):
        tally[f'{kind:02X}']+=1;r=Reader(body)
        if sum(tally.values())>20000:raise FormatError('record inventory exceeds audit limit')
        if kind==0xA4:
            if library or modules or current is not None:raise FormatError('misplaced library header')
            library=True;continue
        if kind in [0xA6,0xA8,0xAA]:
            if not library or current is not None:raise FormatError('misplaced library index')
            continue
        if kind in [0x80,0x82]:
            name=r.name();r.end()
            if current is None:
                if len(modules)>=128:raise FormatError('module inventory exceeds audit limit')
                current=dict(header_name=name,header_kind=f'{kind:02X}',names=[],segments=[],publics=[],externals=[],
                    translator_header_count=0,identity_markers=[],data_records=0,fixup_records=0,group_count=0,
                    overlap_byte_events=0,overlapping_data_records=0,_coverage={})
                last_data=False
            elif kind==0x82:raise FormatError('new linked module before MODEND')
            if kind==0x80:current['translator_header_count']+=1
            if 'VERSION' in name or 'COPYRIGHT' in name:current['identity_markers'].append(name)
            continue
        if current is None:raise FormatError('record outside a module')
        if kind==0x96:
            while r.remaining():current['names'].append(r.name())
        elif kind==0x98:
            attr=r.byte();alignment=attr>>5
            if alignment in [6,7]:raise FormatError('unsupported LTL/undefined segment alignment')
            absolute=None
            if alignment in [0,5]:
                frame,extra=r.word(),r.byte()
                if extra>15:raise FormatError('absolute offset exceeds paragraph')
                absolute=16*frame+extra
            length=r.word()
            if attr&2:
                if length:raise FormatError('big segment has nonzero encoded size')
                length=65536
            declared_bytes+=length
            if declared_bytes>1048576 or len(current['segments'])>=256:raise FormatError('declared memory exceeds audit limit')
            indexes=[r.index(),r.index(),r.index()] if alignment<5 else []
            r.end()
            if any(not 1<=i<=len(current['names']) for i in indexes):raise FormatError('undefined segment name index')
            names=[current['names'][i-1] for i in indexes] if indexes else ['','','']
            current['segments'].append(dict(index=len(current['segments'])+1,name=names[0],class_name=names[1],
                overlay=names[2],length=length,alignment_code=alignment,combine_code=(attr>>2)&7,
                page_resident=bool(attr&1),absolute_address=absolute))
            current['_coverage'][len(current['segments'])]=bytearray(length)
        elif kind==0x90:
            group,segment=r.index(),r.index();frame=r.word() if segment==0 else None
            if segment>len(current['segments']):raise FormatError('undefined public segment')
            if segment==0 and group:raise FormatError('absolute public has nonzero group')
            while r.remaining():
                name=r.name();position=r.word();type_index=r.index()
                if segment and position>current['segments'][segment-1]['length']:raise FormatError('public outside segment')
                if any(p['name']==name for p in current['publics']):raise FormatError('duplicate public symbol')
                current['publics'].append(dict(name=name,segment=segment,group=group,offset=position,type_index=type_index,absolute_frame=frame))
        elif kind==0x8C:
            while r.remaining():current['externals'].append(dict(name=r.name(),type_index=r.index()))
        elif kind==0x9A:
            name=r.index()
            if not 1<=name<=len(current['names']):raise FormatError('undefined group name')
            while r.remaining():
                if r.byte()!=255:raise FormatError('unsupported group component')
                segment=r.index()
                if not 1<=segment<=len(current['segments']):raise FormatError('undefined group segment')
            current['group_count']+=1
        elif kind in [0xA0,0xA2]:
            segment=r.index();position=r.word()
            if not 1<=segment<=len(current['segments']):raise FormatError('undefined data segment')
            if kind==0xA0:
                size=r.remaining();r.take(size)
            else:
                size=0
                while r.remaining():
                    size+=iterated_size(r)
                    if size>65536:raise FormatError('expanded record exceeds segment limit')
            if position+size>current['segments'][segment-1]['length']:raise FormatError('data outside segment')
            if size:
                coverage=current['_coverage'][segment]
                overlap=sum(coverage[position:position+size])
                current['overlap_byte_events']+=overlap
                current['overlapping_data_records']+=bool(overlap)
                coverage[position:position+size]=b'\x01'*size
            current['data_records']+=1;last_data=True
        elif kind==0x9C:
            if not last_data:raise FormatError('fixup without preceding data')
            current['fixup_records']+=1
        elif kind==0x8E:
            pass  # Type payload is intentionally opaque, never imported.
        elif kind==0x8A:
            if not body:raise FormatError('empty MODEND')
            current['modend_has_start_address']=bool(body[0]&64)
            for public in current['publics']:
                if public['group']>current['group_count']:raise FormatError('undefined public group')
            coverage=current.pop('_coverage')
            for seg in current['segments']:
                seg['initialized_bytes']=sum(coverage[seg['index']])
            current['initialized_bytes']=sum(s['initialized_bytes'] for s in current['segments'])
            modules.append(current);current=None;last_data=False
        else:raise FormatError(f'unsupported record type {kind:02X} at {offset}')
    if current is not None or not modules:raise FormatError('missing module end or module')
    return dict(schema='palim8087-omf16-metadata-v1',bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
        record_count=sum(tally.values()),record_types=dict(tally),library_container=library,modules=modules,
        framing_and_checksums_valid=True,metadata_profile_valid=True,
        relocation_semantics_checked=False,library_index_semantics_checked=False,data_overlap_semantics_checked=False,
        authenticity_verified=False,security_scan_performed=False,object_executed=False,
        data_record_payload_emitted=False,ready_to_execute=False,
        limits=['Bounded 16-bit metadata profile, not a complete OMF validator/linker.',
            'Fixups, types, library indexes, overlapping payload values and MODEND start-address semantics remain opaque.',
            'Checksums/identifiers do not certify authenticity, safety or equivalence to an 8087.'])
