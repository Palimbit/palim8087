# SPDX-License-Identifier: GPL-3.0-or-later
"""Own synthetic OMF16 checks; contains no original Intel object payload."""
import argparse,hashlib,json
from pathlib import Path
from inspect_omf16 import inspect,Reader,FormatError

ROOT=Path(__file__).resolve().parents[1]


def record(kind,body):
    n=len(body)+1
    prefix=bytes([kind])+n.to_bytes(2,'little')+body
    return prefix+bytes([-sum(prefix)&255])


def name(text):
    data=text.encode('ascii');return bytes([len(data)])+data


def module(data=None,segment=None,public=None):
    return b''.join([
        record(0x82,name('SYNTHETIC')),record(0x96,name('TEST')+name('CODE')+name('')),
        record(0x98,segment if segment is not None else b'\x60\x10\x00\x01\x02\x03'),
        record(0xA0,b'\x01\x00\x00ABCD'),
        record(0xA2,data if data is not None else b'\x01\x04\x00\x02\x00\x00\x00\x02xy'),
        record(0xA0,b'\x01\x02\x00ZZ'),record(0x9C,b'\x00'),
        record(0x90,public if public is not None else b'\x00\x01'+name('ENTRY')+b'\x01\x00\x00'),
        record(0x8C,name('DEPENDENCY')+b'\x00'),record(0x8A,b'\x00')])


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build'):p.error('output must be below build')
    checks=[]
    def require(label,value):assert value,label;checks.append(label)
    def reject(label,data):
        try:inspect(data)
        except FormatError:checks.append(label)
        else:raise AssertionError(label+' accepted')
    data=module();r=inspect(data);m=r['modules'][0]
    require('metadata-and-checksum',r['metadata_profile_valid'] and r['framing_and_checksums_valid'])
    require('initialized-union-and-overlaps',m['initialized_bytes']==8 and m['overlap_byte_events']==2 and m['overlapping_data_records']==1)
    require('publics-and-external-identity',m['publics'][0]['name']=='ENTRY' and m['externals'][0]['name']=='DEPENDENCY')
    require('not-a-loader-or-security-test',not r['ready_to_execute'] and not r['security_scan_performed'] and not r['relocation_semantics_checked'] and not r['data_overlap_semantics_checked'])
    for i in range(len(data)):
        reject('truncated-prefix-'+str(i),data[:i])
        changed=bytearray(data);changed[i]^=1;reject('single-byte-corruption-'+str(i),bytes(changed))
    for value,encoded in [(0,b'\x00'),(127,b'\x7f'),(128,b'\x80\x80'),(32767,b'\xff\xff')]:
        reader=Reader(encoded);require('index-'+str(value),reader.index()==value);reader.end()
    reject('zero-record-length',b'\x82\x00\x00')
    reject('trailing-byte',data+b'\x00')
    reject('undefined-data-segment',module(data=b'\x02\x00\x00\x01\x00\x00\x00\x01A'))
    reject('out-of-segment-data',module(data=b'\x01\x10\x00\x01\x00\x00\x00\x01A'))
    reject('zero-repeat',module(data=b'\x01\x04\x00\x00\x00\x00\x00\x01A'))
    reject('unbounded-expansion',module(data=b'\x01\x00\x00\xff\xff\x00\x00\x02AA'))
    reject('undefined-segment-name',module(segment=b'\x60\x10\x00\x04\x02\x03'))
    reject('big-flag-nonzero-length',module(segment=b'\x62\x10\x00\x01\x02\x03'))
    reject('LTL-not-supported',module(segment=b'\xc0\x00\x00'))
    reject('public-out-of-segment',module(public=b'\x00\x01'+name('BAD')+b'\x11\x00\x00'))
    reject('absolute-public-with-group',module(public=b'\x01\x00\x00\x00'+name('BAD')+b'\x00\x00\x00'))
    duplicate=b'\x00\x01'+2*(name('DUP')+b'\x00\x00\x00')
    reject('duplicate-public-name',module(public=duplicate))
    reject('unsupported-record',record(0x82,name('X'))+record(0xFE,b'')+record(0x8A,b'\x00'))
    reject('misplaced-library-index',record(0xA6,b'')+data)
    reject('name-too-long',record(0x82,bytes([41])+b'A'*41)+record(0x8A,b'\x00'))
    block=b'\x01\x00\x00\x00\x01A'
    nested=b'\x02\x00\x01\x00'+block
    nested_result=inspect(module(data=b'\x01\x04\x00'+nested))
    require('nested-LIDATA-bounded',nested_result['modules'][0]['initialized_bytes']==6)
    for _ in range(17):block=b'\x01\x00\x01\x00'+block
    reject('depth-18-rejected',module(data=b'\x01\x04\x00'+block))
    library=record(0xA4,b'')+data+module()+record(0xA6,b'')+record(0xA8,b'')+record(0xAA,b'')
    require('module-boundaries-in-library',len(inspect(library)['modules'])==2)
    # Accept a 64K segment with zero encoded length, bounded to the audit cap.
    big=module(segment=b'\x62\x00\x00\x01\x02\x03')
    require('big-segment-64K',inspect(big)['modules'][0]['segments'][0]['length']==65536)
    reject('memory-cap',record(0xA4,b'')+17*big+record(0xAA,b''))
    result=dict(schema='palim8087-omf16-check-v1',passed=True,check_count=len(checks),checks=checks,
        synthetic_fixtures_only=True,Intel_objects_executed=False,hardware_observations=False,
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in ['tools/inspect_omf16.py','tools/check_omf16.py']})
    with a.output.open('x',encoding='utf-8',newline='\n') as out:out.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,checks=len(checks))))


if __name__=='__main__':main()
