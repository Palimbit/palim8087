# SPDX-License-Identifier: GPL-3.0-or-later
"""Independent synthetic linker checks and separately labelled E8087 observations."""
import argparse,os
from copy import deepcopy
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'verification'))
from check_omf16 import record,name
from inspect_omf16 import FormatError
from link_omf16 import modules,link,fixups
from run_e8087_reference import load_reference,evaluate,Machine
from tangent_frontend_reference import inputs
from tangent_field_frontend_reference import evaluate as frontend
from tangent_seed_reference import encode
from tangent_reference import tangent_interval,LIMIT
from load_reference import decode_extended


def synthetic_linker_checks():
    checks=[]
    def require(label,value):
        if not value:raise AssertionError(label)
        checks.append(label)
    def reject(label,operation):
        try:operation()
        except FormatError:checks.append(label)
        else:raise AssertionError(label+' accepted')
    def fixture(payload,fix,iterated=False,group=False):
        return b''.join([record(0x82,name('OWN-FIXTURE')),
            record(0x96,name('OWN-CODE')+name('OWN-DATA')+name('CODE')+name('DATA')+name('')),
            record(0x98,b'\x60\x00\x08\x01\x03\x05'),
            record(0x98,b'\x60\x00\x02\x02\x04\x05'),
            record(0x9A,b'\x02\xff\x01\xff\x02') if group else b'',
            record(0x90,bytes([int(group),2])+name('FOO')+b'\x05\x00\x00'),
            record(0x8C,name('FOO')+b'\x00'),
            record(0xA2 if iterated else 0xA0,b'\x01\x00\x00'+payload),
            *[record(0x9C,part) for part in fix],record(0x8A,b'\x00')])
    def located(payload,fix,**kw):return link(modules(fixture(payload,fix,**kw),'own'))
    def instruction(loc,mode=1,offset=0,spec=0x50,datum=b'\x02',displacement=0):
        return bytes([0x80|(mode<<6)|(loc<<2)|(offset>>8),offset&255,spec])+datum+(b'' if spec&4 else displacement.to_bytes(2,'little'))
    # Fixed independently calculated addresses: OWN-CODE=40000h, OWN-DATA=40800h.
    tests=[('offset-addend',1,0x50,b'\x02',7,b'\x10\x00',b'\x17\x00'),
        ('frame-number',2,0x50,b'\x02',7,b'\x02\x00',b'\x82\x40'),
        ('far-pointer-halves',3,0x50,b'\x02',5,b'\x10\x00\x20\x00',b'\x15\x00\xa0\x40'),
        ('low-byte-modular-add',0,0x40,b'\x02',0x163,b'\xaa',b'\x0d'),
        ('high-byte-discard-before-add',4,0x40,b'\x02',0x163,b'\x10',b'\x19'),
        ('explicit-frame-word',1,0x53,b'\x02\x40',7,b'\x10\x00',b'\x17\x00'),
        ('external-target-frame',1,0x52,b'\x01',0,b'\x10\x00',b'\x15\x00'),
        ('explicit-frame-index',1,0x00,b'\x01\x02',3,b'\x00\x00',b'\x03\x08'),
        ('external-frame-index',1,0x20,b'\x01\x02',3,b'\x00\x00',b'\x03\x00'),
        ('absolute-frame-index',1,0x30,b'\x00\x40\x02',3,b'\x00\x00',b'\x03\x08'),
        ('secondary-no-displacement',1,0x54,b'\x02',0,b'\x10\x00',b'\x10\x00')]
    for label,loc,spec,datum,disp,payload,expected in tests:
        image,_=located(payload,[instruction(loc,spec=spec,datum=datum,displacement=disp)])
        require(label,image[0x40000:0x40000+len(expected)]==expected)
    image,_=located(b'\x00\x00',[instruction(1,spec=0x11,datum=b'\x01\x01',displacement=0x123)],group=True)
    require('group-target-frame',image[0x40000:0x40002]==b'\x23\x01')
    image,_=located(b'\x00\x00',[instruction(1,spec=0x22,datum=b'\x01\x01')],group=True)
    require('external-public-group-frame',image[0x40000:0x40002]==b'\x05\x08')
    for loc,width in [(0,1),(1,2)]:
        image,_=located(bytes(width),[instruction(loc,mode=0,spec=0x40,datum=b'\x01',displacement=0x20)])
        require('self-relative-'+str(width),int.from_bytes(image[0x40000:0x40000+width],'little')==0x20-width)
    image,_=located(bytes(1024),[instruction(1,offset=1022,displacement=0x55)])
    require('ten-bit-data-offset',image[0x403FE:0x40400]==b'\x55\x00')
    # A target thread and a frame thread persist across FIXUPP records.
    image,_=located(b'\x00\x00',[b'\x0A\x01\x56',instruction(1,spec=0xAA,datum=b'')])
    require('persistent-frame-and-target-threads',image[0x40000:0x40002]==b'\x05\x00')
    leaf=b'\x03\x00\x00\x00\x02\x00\x00'
    image,report=located(leaf,[instruction(1,offset=5,spec=0x52,datum=b'\x01')],iterated=True)
    require('repeat-fixups-applied-to-each-literal-instance',image[0x40000:0x40006]==b'\x05\x00'*3 and report['patch_count']==3)
    nested=b'\x02\x00\x01\x00'+leaf
    image,report=located(nested,[instruction(1,offset=9,spec=0x52,datum=b'\x01')],iterated=True)
    require('nested-repeat-fixups',image[0x40000:0x4000C]==b'\x05\x00'*6 and report['patch_count']==6)
    reject('iterated-metadata-is-not-a-fixup-location',lambda:located(leaf,[instruction(1,offset=0)],iterated=True))
    reject('fixup-cannot-cross-literal-boundary',lambda:located(leaf,[instruction(1,offset=6)],iterated=True))
    for loc in [2,3,4]:reject('undefined-self-relative-kind-'+str(loc),lambda loc=loc:located(bytes(4),[instruction(loc,mode=0)]))
    reject('undefined-frame-thread',lambda:located(bytes(2),[instruction(1,spec=0x84,datum=b'\x02')]))
    reject('undefined-target-thread',lambda:located(bytes(2),[instruction(1,spec=0x5C,datum=b'')]))
    reject('reserved-thread-bit',lambda:fixups(b'\x20',{}))
    reject('unsupported-24-bit-displacement',lambda:fixups(b'\xe4',{}))
    reject('undefined-segment-target',lambda:located(bytes(2),[instruction(1,datum=b'\x03')]))
    reject('undefined-external-target',lambda:located(bytes(2),[instruction(1,spec=0x52,datum=b'\x02')]))
    reject('target-before-frame',lambda:located(bytes(2),[instruction(1,spec=0x00,datum=b'\x02\x01')]))
    reject('invalid-layout',lambda:link([],start=0x40001))
    return dict(passed=True,count=len(checks),checks=checks,fixtures='Original synthetic bytes only; no Intel payloads')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if not a.output.resolve().is_relative_to(ROOT/'build') or a.output.exists():p.error('output must be a new build file')
    synthetic=synthetic_linker_checks();reference=load_reference();alternate=load_reference(start=0x60010,segment_gap=64)
    checks=0;rows=[];rounding=[];guard_checks=[]
    def require(value,label):
        nonlocal checks
        if not value:raise AssertionError(label)
        checks+=1
    def observe(angle,cw=0x03FF,operation='fptan',operand=None,ref=reference):
        row=evaluate(ref,angle,cw,operation,operand)
        require(row['cw_after_init']=='03FF','INIT87 CW')
        require(row['cw_observed']==f'{cw:04X}','FLDCW/readback')
        return row
    for angle,expected in [('00000000000000000000','00000000000000000000'),
            ('80000000000000000000','80000000000000000000'),
            ('3FFF8000000000000000','3FFF8000000000000000'),
            ('BFFFC000000000000000','BFFFC000000000000000'),
            ('3FE18000000000000000','3FE18000000000000000')]:
        row=observe(angle,operation='load-store');require(row['x']==expected and int(row['sw'],16)&63==0,'exact FLDT/FSTPT');rounding.append(row)
    for operation,angle,expected in [('double','3FFFC000000000000000','4000C000000000000000'),
            ('square','3FFFC000000000000000','40009000000000000000'),
            ('square','BFFFC000000000000000','40009000000000000000')]:
        row=observe(angle,operation=operation);require(row['x']==expected and int(row['sw'],16)&63==0,'exact arithmetic');rounding.append(row)
    for power in [25,54,65]:
        operand=f'{((16383-power)<<64)|(1<<63):020X}';value=1+Fraction(1,1<<power)
        for pc in [0,2,3]:
            for rc in range(4):
                row=observe('3FFF8000000000000000',0xFF|(pc<<8)|(rc<<10),'add',operand)
                require(row['x']==f'{encode(value,pc,rc):020X}','independent rational FADD rounding')
                row['operand']=operand;rounding.append(row)
    for label,code,message in [('native-x87',b'\xD9\xE8','native x87'),('WAIT',b'\x9B','native x87'),
            ('guest-IO',b'\xE4\x00','guest IO'),('unqualified-shift',b'\xB9\x20\x00\xD3\xE0','wide-count'),
            ('PUSH-SP',b'\x54','PUSH SP'),('unexpected-interrupt',b'\xCD\x10','unexpected guest interrupt'),
            ('watchdog',b'\xEB\xFE','watchdog')]:
        try:Machine(reference,budget=10000).run(code)
        except RuntimeError as exc:
            require(message in str(exc),label+' guard reason');guard_checks.append(label)
        else:raise AssertionError(label+' escaped guard')
    frontend_angles=[raw for raw in inputs() if not frontend(raw,0,0,0,0)[6]]
    require(len(frontend_angles)==1952,'retained frontend inputs')
    small={((16383-k)<<64)|sig for k in range(17,83) for sig in [1<<63,(1<<63)+1,(1<<64)-1,0xC000000000000000]}
    angles=sorted(set(frontend_angles)|small|{0})
    grid=sorted({0,0x3FEFFFFFFFFEAAAAAAAE,0x3FF0FFFFFFFAAAAAAADE,LIMIT,
        *[((16383-k)<<64)|(1<<63) for k in [82,64,33,32,31,30,17,16,1]]})
    jobs={(raw,0x03FF) for raw in angles}
    jobs|={(raw,0xFF|(pc<<8)|(rc<<10)) for raw in grid for pc in [0,2,3] for rc in range(4)}
    worst=Fraction(0);worst_angle=None;endpoint_counts={'upper':0,'lower':0,'unit-X':0,'other':0};endpoint_rows=[]
    grouped={}
    for raw,cw in sorted(jobs):
        row=observe(f'{raw:020X}',cw);rows.append(row);grouped.setdefault(raw,[]).append(row)
        require((int(row['sw'],16)>>11)&7==6,'FPTAN TOP')
        require(row['tag'] in ['0FFF','4FFF'],'FPTAN result tags')
        if raw:
            x,y=decode_extended(int(row['x'],16)),decode_extended(int(row['y'],16))
            require(x>0 and y>0 and int(row['sw'],16)&0x1F==0,'normal FPTAN domain')
            lo,hi=tangent_interval(decode_extended(raw));ratio=y/x
            error=max(abs(ratio-lo),abs(ratio-hi))/lo
            require(error<Fraction(1,10**12),'independent coarse numeric sanity check')
            if error>worst:worst=error;worst_angle=row['angle']
            if raw in small and cw==0x03FF:
                k=16383-(raw>>64);sig=raw&((1<<64)-1);upper=0xC000000000000000-(sig*sig>>(64+2*k))
                upper_raw=(16383<<64)|upper;lower_raw=upper_raw-1;actual=int(row['x'],16)
                classification='upper' if actual==upper_raw else 'lower' if actual==lower_raw else 'unit-X' if actual==0x3FFF8000000000000000 else 'other'
                endpoint_counts[classification]+=1
                endpoint_rows.append(dict(angle=row['angle'],upper=f'{upper_raw:020X}',lower=f'{lower_raw:020X}',observed=row['x'],classification=classification))
        else:require(row['x']=='3FFF8000000000000000' and row['y']=='00000000000000000000','zero angle')
    def signature(row):return row['x'],row['y'],int(row['sw'],16)&0x383F,row['tag']
    grid_summary=[];relocated=0
    for raw in grid:
        group=grouped[raw];require(len(group)==12,'complete PC/RC grid')
        grid_summary.append(dict(angle=f'{raw:020X}',profiles=len(group),distinct_signatures=len({signature(row) for row in group})))
        for baseline in group:
            moved=observe(baseline['angle'],int(baseline['cw_requested'],16),ref=alternate)
            require(signature(moved)==signature(baseline),'nonuniform relocated execution')
            relocated+=1
    native_case=grouped[0x3FE18000000000000000]
    require(all(r['x']=='3FFFBFFFFFFFFFFFFFFB' and r['y']=='3FE1C000000000000000' for r in native_case),'2^-30 software-only regression')
    delivery=json.loads((ROOT/'evidence/dos-campaign-tangent-product.json').read_text())['delivery_sha256']
    for filename,digest in delivery.items():
        path=Path(os.environ.get('PALIM8087_PCS86_DELIVERY','palim8087-pruebas-PCS86-20261029'))/filename
        require(hashlib.sha256(path.read_bytes()).hexdigest()==digest,'PCS86 delivery '+filename)
    import unicorn
    sources=['tools/link_omf16.py','tools/run_e8087_reference.py','tools/check_e8087_reference.py',
        'tools/inspect_omf16.py','tools/check_omf16.py','tools/audit_e8087_objects.py',
        'verification/tangent_frontend_reference.py','verification/tangent_field_frontend_reference.py',
        'verification/tangent_seed_reference.py','verification/tangent_reference.py','verification/constant_reference.py',
        'verification/rounding_reference.py','verification/load_reference.py','verification/cordic_reduce_reference.py',
        'verification/square_x_fields_reference.py']
    result=dict(schema='palim8087-e8087-reference-v1',passed=True,synthetic_linker=synthetic,
        software_checks=checks,software_fptan_cases=len(rows),software_rounding_cases=len(rounding),
        relocated_repeat_cases=relocated,guard_checks=guard_checks,
        linker=reference[1],alternate_linker=alternate[1],pc_rc_grids=grid_summary,
        maximum_relative_error=str(worst),maximum_relative_error_units_2minus64=float(worst*(1<<64)),worst_angle=worst_angle,
        accuracy_scope='Independent rational Taylor bounds on retained inputs; coarse sanity threshold 1e-12; measured maximum is not a universal guarantee.',
        small_angle_X_comparison=dict(counts=endpoint_counts,rows=endpoint_rows,
            assumptions='Direct input fraction, exact square, displayed X exponent and no inverse. Classification is consistency of final software outputs only; does not identify internal carry/GRS fields.'),
        results=rows,rounding_control_checks=rounding,delivery_sha256=delivery,
        runtime=dict(python=sys.version,unicorn=unicorn.__version__,unicorn_dll_sha256=hashlib.sha256((ROOT/'build/suite-test-deps/unicorn/lib/unicorn.dll').read_bytes()).hexdigest()),
        source_git_lf_sha256={f:hashlib.sha256((ROOT/f).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for f in sources},
        source_objects_executed=True,software_reference_only=True,native_8087_capture=False,
        original_hardware_controls_qualified=False,architectural_numeric_FPTAN_enabled=False,
        hardware_timing_measured=False,
        limitations=['16-bit Unicorn execution with explicit guards, not an independently qualified 8086 or timing model.',
            'No unmasked exceptions, DOS/BIOS integration, full OMF linker or vendor-LINK86 equivalence claim.',
            'Intel runtime code is neither imported into RTL nor redistributed. Original-source authenticity is not verified.'])
    a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8',newline='\n') as output:output.write(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(passed=True,synthetic_linker_checks=synthetic['count'],software_checks=checks,
        fptan_cases=len(rows),relocated_repeats=relocated,small_X=endpoint_counts,
        measured_maximum_error_units_2minus64=result['maximum_relative_error_units_2minus64'])))


if __name__=='__main__':main()
