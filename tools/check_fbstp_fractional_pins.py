# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the FBSTP fractional profile through CPU capture and physical memory."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from random import Random

from build_storage import is_build_output
from check_f2xm1_pins import BENCH, RTL_DIR, SIGNALS, digest, simulate_profiles
from check_fbstp_fractional import FRACTION_RTL, read_exact_midpoints
from context_reference import pack_environment
from probe_f2xm1_neighborhood import ROOT, source_hashes
from check_fyl2x_power_two import pack

CASES='sim/pin_fbstp_fractional_cases.svh'


def make_fixture(source,destination,exact_cases):
    groups=defaultdict(list)
    targeted=defaultdict(list)
    families={(int(row['angle'],16),int(row['control'],16)):row['family']
              for row in exact_cases if row['family']!='invalid'}
    widths=(80,16,16,16,80,6,2,1,1,4)
    for line in source.read_text(encoding='ascii').splitlines():
        frame=int(line,16)
        fields=[]
        for width in reversed(widths):
            fields.append(frame & ((1<<width)-1))
            frame>>=width
        raw,load,cw,opcode,expected,flags,code,writes,pops,size=reversed(fields)
        assert (load,opcode,size,writes)==(0xdb28,0xdf30,10,pops)
        kind='masked-invalid' if flags and writes else 'unmasked-invalid' if flags else 'guard' if code else 'valid'
        exp=((raw>>64)&0x7fff)-16383
        family=families.get((raw,cw))
        if family:
            assert writes==(family!='retained')
            targeted[exp,family,raw>>79].append((raw,cw,expected,flags,code,writes))
            continue
        group=(kind, (0 if exp<0 else 1 if exp<30 else 2) if kind=='valid' else 0)
        groups[group].append((raw,cw,expected,flags,code,writes))
    rng=Random(0xB087FB57)
    chosen=[]
    for group,rows in sorted(groups.items()):
        for sign in (0,1):
            operands=[row for row in rows if row[0]>>79==sign]
            chosen.extend(rng.sample(operands,min(4 if exact_cases else 8,len(operands))))
    if exact_cases:
        assert len(targeted)==8*3*2
        chosen.extend(rng.choice(rows) for _,rows in sorted(targeted.items()))
    assert len(groups)==6 and 0<len(chosen)<=128
    rng.shuffle(chosen)
    writes=[0,0]
    coverage=set()
    vectors=[]
    for index,(raw,cw,result,flags,code,write) in enumerate(chosen):
        top=index%8
        if families.get((raw,cw))=='exact':
            coverage.add((index%2,bool(index&2)))
        cw=(cw & ~0x80) | (0x80 if index&2 else 0)
        tags=0xffff & ~(3<<(2*top))
        image=pack_environment(cw,top<<11,tags,0x63456,0x7c0,0x23456)
        image+=raw.to_bytes(10,'little')+bytes(70)
        vectors.append(pack(zip((int.from_bytes(image,'little'),result,flags,code,write),(752,80,6,2,1))))
        writes[index%2]+=write
    assert writes[0] and writes[1]
    assert not exact_cases or len(coverage)==4
    destination.write_text(''.join(f'{v:0211x}\n' for v in vectors),encoding='ascii',newline='\n')
    return len(vectors),tuple(writes),len(targeted)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('rtl-result','iverilog-bin','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--exact-midpoints',type=Path)
    args=parser.parse_args()
    output=args.output.resolve()
    if not is_build_output(output,ROOT) or output.exists():
        parser.error('new output under build required')
    prior=json.loads(args.rtl_result.read_bytes())
    seq=args.rtl_result.with_name('slice.hex')
    assert prior['passed'] and not prior['native_capture'] and digest(seq)==prior['fixture_sha256']['sequencer']
    exact=read_exact_midpoints(args.exact_midpoints)
    if exact:
        assert digest(args.exact_midpoints)==prior['exact_midpoint_capture_sha256']
    output.mkdir(parents=True)
    rtl=[p.relative_to(ROOT).as_posix() for p in sorted(RTL_DIR.glob('*.sv'))]+[FRACTION_RTL]
    files=[*rtl,BENCH,CASES,'tools/check_fbstp_fractional_pins.py','tools/check_f2xm1_pins.py',
           'tools/check_pin_cadence.py','tools/check_fbstp_fractional.py','verification/context_reference.py','verification/pin_ratio_reference.py']
    hashes=source_hashes(files)
    for name in files:
        path=output/'source'/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        assert digest(path)==hashes[name]
    fixture=output/'vectors.hex'
    count,(even,odd),focused=make_fixture(seq,fixture,exact)
    prefix,marker,_=(output/'source'/BENCH).read_text(encoding='ascii').partition('    reg [868:0] empty_vectors')
    assert marker and prefix.count('#(.CPU_8088(MODE_8088))')==1
    prefix=prefix.replace('#(.CPU_8088(MODE_8088))',
                          "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_FBSTP_FRACTIONAL(1'b1))")
    body=(output/'source'/CASES).read_text(encoding='ascii')
    assert body.count('initial begin')==1
    body=body.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+
                                    ', '.join(SIGNALS.split())+');')
    driver=output/'driver.sv'
    driver.write_text(prefix+body,encoding='ascii',newline='\n')

    def expected_bus(mode):
        context=count*92 if mode else count*46+2*(count//2)
        payload=10*(even+odd) if mode else 5*even+6*odd
        return count+even+odd,context+payload

    profiles,tools=simulate_profiles(args.iverilog_bin,output,rtl,driver,fixture,count,'fbstp',expected_bus)
    assert source_hashes(files)==hashes
    receipt=dict(schema='palim8087-fbstp-fractional-pins-v1',passed=True,native_capture=False,
                 default_enabled=False,original_instruction_timing=False,sources_sha256=hashes,
                 rtl_receipt_sha256=digest(args.rtl_result),rtl_fixture_sha256=digest(seq),
                 fixture_sha256=digest(fixture),driver_sha256=digest(driver),tools_sha256=tools,
                 writebacks_by_alignment=dict(even=even,odd=odd),exact_midpoint_scenarios_per_profile=focused,results=profiles)
    (output/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')


if __name__=='__main__':
    main()
