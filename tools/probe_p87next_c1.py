# SPDX-License-Identifier: GPL-3.0-or-later
"""Test the C1 rounding-direction hypothesis raised by physical P87NEXT.

Masked normal finite register operations and integer stores only. Independent
exact-rational outcomes are frozen before executing the scanned E8087 1.3 VM.
No original silicon C1 rule or new RTL is implied.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
from itertools import product
import json
from pathlib import Path
import sys

from build_storage import is_build_output
from run_e8087_reference import ROOT, Machine, load_reference, word, fp
sys.path.insert(0,str(ROOT/'verification'))
from arithmetic_reference import evaluate as arithmetic, number
from load_reference import encode_normal
from round_integer_reference import evaluate as integral
from store_reference import convert_store

J=1<<63
SOURCES=['tools/probe_p87next_c1.py','tools/build_storage.py','tools/run_e8087_reference.py',
         'tools/audit_e8087_objects.py','tools/link_omf16.py','tools/inspect_omf16.py',
         'verification/arithmetic_reference.py','verification/round_integer_reference.py',
         'verification/store_reference.py','verification/load_reference.py',
         'verification/bcd_store_reference.py']


def plan():
    rows=[]
    def add(kind,op,a,b,pc,rc,seed,data,flags,increased,width=0):
        rows.append(dict(kind=kind,opcode=op,a=a,b=b,pc=pc,rc=rc,prior_c1=seed,
                         expected=data,flags=flags,expected_c1=int(increased),memory_width=width))
    for pc,rc,seed,op,sign in product((0,2,3),range(4),range(2),range(4),range(2)):
        for style in range(3):
            a=encode_normal(Fraction(-1 if sign else 1))
            if op<2:
                b=number(0,-{0:24,2:53,3:64}[pc],(J,J+1,2*J-1)[style])
                if style==2:
                    b=a
            elif op==2:
                a=number(sign,0,J+1)
                b=number(0,0,(J,J+1,J+J//2)[style])
            else:
                b=encode_normal([Fraction(3),Fraction(2),Fraction(7)][style])
            data,_,flags,unsupported,increased=arithmetic(op,a,b,pc,rc)
            assert not unsupported
            add('arithmetic',0xd8c1+8*[0,4,1,6][op],a,b,pc,rc,seed,data,flags,increased)
    for rc,seed,sign,i in product(range(4),range(2),range(2),range(8)):
        a=encode_normal(Fraction((-1 if sign else 1)*[1,2,3,5,7,8,9,10][i],4))
        b=encode_normal(Fraction(1))
        data,_,flags,unsupported,increased,_=integral(a,rc,True)
        assert not unsupported
        add('frndint',0xd9fc,a,b,3,rc,seed,data,flags,increased)
        for fmt,op,width in ((0,0xdf16,2),(1,0xdb16,4),(2,0xdf3e,8)):
            data,flags,unsupported,increased=convert_store(fmt,a,0,rc)
            assert not unsupported
            add('integer-store',op,a,b,3,rc,seed,data,flags,increased,width)
    assert len(rows)==1088
    return rows


def observe(ref,r):
    a,b=r['a'],r['b']
    cw=0xff|r['pc']<<8|r['rc']<<10
    tags=0xfff
    image=word(cw)+word(0x3000|r['prior_c1']<<9)+word(tags)+bytes(8)+a.to_bytes(10,'little')+b.to_bytes(10,'little')+bytes(60)
    m=Machine(ref)
    m.put(0x100,image)
    width=r['memory_width']
    op=r['opcode']
    m.run(fp(0xdd,0x26,0x100)+fp(0xdd,0x36,0x300)+fp(0xdd,0x26,0x100)
          +fp(op>>8,op&255,0x400 if width else None)+fp(0xdd,0x36,0x200))
    before,after=m.get(0x300,94),m.get(0x200,94)
    assert before[:6]==image[:6] and before[14:]==image[14:]
    assert after[:2]==image[:2]
    sw=int.from_bytes(after[2:4],'little')
    tw=int.from_bytes(after[4:6],'little')
    observed=int.from_bytes(m.get(0x400,width),'little') if width else int.from_bytes(after[14:24],'little')
    if op==0xdf3e:
        assert sw&0x3800==0x3800 and tw==0x3fff and int.from_bytes(after[14:24],'little')==b
    else:
        assert sw&0x3800==0x3000 and after[24:]==image[24:]
        if width:
            assert tw==tags and int.from_bytes(after[14:24],'little')==a
    return dict(r,observed=observed,sw=f'{sw:04X}',tags=f'{tw:04X}',
                observed_flags=sw&63,observed_c1=sw>>9&1,
                fields_match=observed==r['expected'] and sw&63==r['flags'],
                c1_match=sw>>9&1==r['expected_c1'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new own build output required')
    out.mkdir(parents=True)
    def sha(data):return hashlib.sha256(data).hexdigest()
    hashes={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in SOURCES}
    selection=plan()
    frozen=(json.dumps(selection,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
    (out/'plan.json').write_bytes(frozen)
    ref=load_reference()
    rows=[observe(ref,r) for r in selection]
    assert hashes=={s:sha((ROOT/s).read_bytes().replace(b'\r\n',b'\n')) for s in SOURCES}
    groups={kind:dict(cases=len(group),fields_matched=sum(x['fields_match'] for x in group),
                    c1_matched=sum(x['c1_match'] for x in group),c1_set=sum(x['observed_c1'] for x in group),
                    each_prior_c1=dict(Counter(str(x['prior_c1']) for x in group)))
            for kind in sorted({r['kind'] for r in rows}) if (group:=[r for r in rows if r['kind']==kind])}
    passed=all(x['fields_match'] and x['c1_match'] for x in rows)
    result=dict(schema='palim8087-p87next-c1-software-v1',passed=passed,original_chip_tested=False,
                native_timing=False,runtime_version='1.3',linked_image_sha256=ref[1]['derived_image_sha256'],
                intake_sha256=sha((ROOT/'private/e8087/intake.json').read_bytes()),
                plan_sha256=sha(frozen),sources_sha256=hashes,groups=groups,rows=rows)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')
    print(json.dumps(dict(passed=passed,groups=groups)),flush=True)
    return int(not passed)


if __name__=='__main__':
    raise SystemExit(main())
