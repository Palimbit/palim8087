# SPDX-License-Identifier: GPL-3.0-or-later
"""Regress the two P87NEXT observations in unit, sequencer and pin simulation.

Expected finite sums use exact rationals with a value-equivalent unnormal.
Expected dyadic FPATAN words come from two independent alternating-series
bounds. E8087 is compared separately; no chip timing is inferred.
"""
import argparse
import hashlib
import itertools
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys

from build_storage import is_build_output

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'verification'))
from arithmetic_reference import evaluate
from context_reference import pack_environment
from load_reference import power_two
from tangent_seed_reference import encode

BASE = 'd57eebe62e6391ac0093a358c88bc97e3727bf8c'
J = 1 << 63
MASK = (1 << 64) - 1
OPS = [r for r in json.loads((ROOT/'verification/arithmetic-encodings.json').read_text())['rows']
       if r['operation'] < 2]


def pack(values, widths):
    packed = 0
    for value, width in zip(values, widths, strict=True):
        assert 0 <= value < 1 << width, (value, width)
        packed = packed << width | value
    return packed


def denormal(bits):
    return (bits >> 63) & 0xffff == 0 and bool(bits & (J-1))


def oracle(op, a, b, pc, rc, masks):
    if (op < 2 and pc != 1 and
            ((denormal(a) and b & J and 70 <= (b >> 64 & 32767) <= 32765) or
             (denormal(b) and a & J and 70 <= (a >> 64 & 32767) <= 32765))):
        aa = a | (1 << 64) if denormal(a) else a
        bb = b | (1 << 64) if denormal(b) else b
        data, tag, flags, unsupported, increased = evaluate(op, aa, bb, pc, rc, masks)
        assert not unsupported
        return data, tag, flags | 2, 0, increased
    return 0, 3, 0, 1, 0


def atan_word(gap):
    z = power_two(-gap)
    lower = z - z**3/3
    upper = lower + z**5/5
    word = encode(lower, 3, 0)
    assert word == encode(upper, 3, 0)
    return word


def nonzero_tag(raw):
    return 2 if not (raw >> 64 & 32767) else 0


def tag_write(tags, slot, tag):
    return (tags & ~(3 << (2 * slot))) | tag << (2 * slot)


def pin_case(a, b, op, cw, top, result, tag, flags, rejected=False, pop=False):
    tags = tag_write(tag_write(0xffff, top, nonzero_tag(a)), (top+1)%8, nonzero_tag(b))
    data = pack_environment(cw, top<<11, tags, 0x63456, 0x7c0, 0x23456)
    data += a.to_bytes(10,'little') + b.to_bytes(10,'little') + bytes(60)
    before = bool(flags & ~cw & 2)
    pending = bool(flags & ~cw & 63)
    if rejected or before:
        new_top, new_tags, st0 = top,tags,a
    elif pop:
        new_top = (top + 1) % 8
        new_tags = tag_write(tag_write(tags, top, 3), new_top, tag)
        st0 = result
    else:
        new_top, new_tags, st0 = top,tag_write(tags, top, tag),result
    sw = new_top<<11 | flags | (0x8080 if pending else 0)
    return pack((int.from_bytes(data,'little'),op,st0,b,new_tags,sw,
                 1 if rejected else 2 if pending else 0,flags),
                (752,16,80,80,16,16,2,6))


def fixtures():
    rng = random.Random(0x80873284)
    unit, register, atan, pins, off = [], [], [], [], []
    # Physical P87NEXT 3284 is first; old RTL must fail the exact witness.
    for pc,rc,op,rev,sign in itertools.product((3,0,2),range(4),range(2),range(2),range(4)):
        a = (16383<<64) | J | ((sign&1)<<79)
        b = 1 | ((sign>>1)<<79)
        if rev:
            a,b = b,a
        data,tag,flags,unsupported,increased = oracle(op,a,b,pc,rc,63)
        unit.append(pack((op,a,b,pc,rc,63,data,tag,flags,unsupported,increased),
                         (2,80,80,2,2,6,80,2,6,1,1)))
    # Identical physical operands, D8 C1 and CW=03FF, at the
    # sequencer and FRSTOR/pin boundary too. Cover both pending masks.
    a=(16383<<64)|J
    b=1
    data,tag,flags,unsupported,_=oracle(0,a,b,3,0,63)
    for cw in (0x3ff,0x3df,0x3fd):
        f=2 if not cw&2 else flags
        register.append(pack((a,b,0xd8c1,cw,data,tag,f,unsupported,0,0),
                             (80,80,16,16,80,2,6,1,1,1)))
        pins.append(pin_case(a,b,0xd8c1,cw,6,data,tag,f))
    for i in range(360):
        pc = (0,2,3)[i%3]
        rc = i//3%4
        e = (70,71,127,16383,32764,32765)[i%6]
        p = {0:24,2:53,3:64}[pc]
        quantum = 1 << (64-p)
        sig = (J,J+1,J+quantum//2,J+quantum//2+1,MASK,J|rng.getrandbits(63))[i//48%6]
        den = (1,J//2,J-1,2,rng.randrange(1,J))[i%5]
        a = (e<<64)|sig|(rng.randrange(2)<<79)
        b = den|(rng.randrange(2)<<79)
        if i&1:
            a,b=b,a
        for row in OPS:
            op = row['operation']
            aa,bb=(b,a) if row['reverse'] else (a,b)
            data,tag,flags,unsupported,increased = oracle(op,aa,bb,pc,rc,63)
            assert not unsupported
            if row['opcode']=='d8':
                unit.append(pack((op,aa,bb,pc,rc,63,data,tag,flags,unsupported,increased),
                                 (2,80,80,2,2,6,80,2,6,1,1)))
            for masks in (63,31,61):
                cw=0xc0|masks|pc<<8|rc<<10
                opcode=int(row['opcode'],16)<<8|0xc1|row['reg']<<3
                f=2 if not masks&2 else flags
                register.append(pack((a,b,opcode,cw,data,tag,f,unsupported,
                                      row['destination_indexed'],row['pop']),
                                     (80,80,16,16,80,2,6,1,1,1)))
                if i<12 and row['opcode']=='d8' and row['reg']==0:
                    pins.append(pin_case(a,b,opcode,cw,i%8,data,tag,f))
    # Explicit boundaries/pseudo-denormals and unsupported products/division.
    for exp,raw,op,pc in itertools.product((1,69,70,32765,32766),(1,J, J+1),(0,1,2,3),(0,2,3)):
        a=exp<<64|J
        b=raw
        results = oracle(op,a,b,pc,0,63)
        unit.append(pack((op,a,b,pc,0,63,*results),(2,80,80,2,2,6,80,2,6,1,1)))
    # Physical P87NEXT 3118 (X=2, Y=2^-30, mathematical ratio 2^-31).
    witness=((16384<<64)|J,(16353<<64)|J,31,0)
    cases=[witness]
    for gap,e,rc in itertools.product(range(26,34),(-16382,0,16000),range(4)):
        sig=J|rng.getrandbits(63)
        x=(e+gap+16383)<<64|sig
        y=(e+16383)<<64|sig
        cases.append((x,y,gap,rc))
    for i,(x,y,gap,rc) in enumerate(cases):
        expect=atan_word(gap)
        for masks in (63,31):
            cw=0xc0|masks|3<<8|rc<<10
            record=pack((0,x,y,cw,expect,0,32,0,i%8),(1,80,80,16,80,2,6,1,3))
            atan.append(record)
            off.append(record)
            if i%4==0:
                pins.append(pin_case(x,y,0xd9f3,cw,i%8,expect,0,32,pop=True))
        if gap<=31:
            # At least one unequal adjacent significand must still be rejected.
            yy=y^1
            cw=0x3ff|rc<<10
            atan.append(pack((0,x,yy,cw,0,0,0,1,i%8),(1,80,80,16,80,2,6,1,3)))
    return dict(unit=unit,register=register,atan=atan,off=off,pins=pins)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--iverilog-bin',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--no-pins',action='store_true')
    args=p.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new build output required')
    out.mkdir(parents=True)
    rows=fixtures()
    # Each row is an independent bounded expectation, not a captured RTL word.
    for name,values in rows.items():
        (out/(name+'.hex')).write_text(''.join(f'{v:0{242 if name=="pins" else 80}x}\n' for v in values),
                                      encoding='ascii',newline='\n')
    rtl=sorted(f.relative_to(ROOT).as_posix() for f in (ROOT/'rtl').rglob('*.sv'))
    benches=['sim/arithmetic_tb.sv','sim/unnormal_add_slice_tb.sv','sim/fyl2x_numeric_slice_tb.sv',
             'sim/pin_nan_c2_tb.sv','sim/pin_transcendental_cases.svh']
    refs=['tools/check_mister_p87next.py','tools/build_storage.py','tools/check_f2xm1_pins.py',
          'tools/check_pin_cadence.py','verification/pin_ratio_reference.py','verification/context_reference.py',
          'verification/arithmetic_reference.py','verification/arithmetic-encodings.json',
          'verification/load_reference.py','verification/tangent_seed_reference.py','verification/rounding_reference.py']
    for name in rtl+benches+refs:
        dest=out/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
    iv=args.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=os.environ.copy()
    env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    steps=[]
    for name,kind,prior in (('unit','unit',False),('register','register',False),
            ('atan','atan',False),('option-off','off',False),
            ('prior-unit','unit',True),('prior-register','register',True),('prior-atan','atan',True)):
        top={'unit':'arithmetic_tb','register':'unnormal_add_slice_tb','atan':'fyl2x_numeric_slice_tb',
             'off':'fyl2x_numeric_slice_tb'}[kind]
        params=['-Punnormal_add_slice_tb.RAW_DENORMAL=1'] if kind=='register' else (
            ['-Pfyl2x_numeric_slice_tb.FPATAN=1',
             '-Pfyl2x_numeric_slice_tb.ENABLED='+('0' if kind=='off' else '1')] if kind in ('atan','off') else [])
        folder=out/name
        folder.mkdir()
        sources=[out/'source'/r for r in rtl]
        if prior:
            target='rtl/palim8087_arithmetic.sv' if kind in ('unit','register') else 'rtl/palim8087_numeric_slice.sv'
            original=folder/Path(target).name
            original.write_bytes(subprocess.check_output(['git','show',BASE+':'+target],cwd=ROOT))
            sources=[original if x==out/'source'/target else x for x in sources]
        binary=folder/'sim.vvp'
        # The unit bench needs only its arithmetic and rounding modules.
        if kind=='unit':
            sources=[s for s in sources if s.name in ('palim8087_arithmetic.sv','palim8087_round.sv','palim8087_round_port.sv')]
        compile=subprocess.run([str(iv),'-g2012','-s',top,*params,'-o',str(binary),*map(str,sources),
                                str(out/'source/sim'/f'{top}.sv')],env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(compile.stdout+compile.stderr)
        assert compile.returncode==0, (name,(folder/'compile.log').read_text(errors='replace'))
        run=subprocess.run([str(vvp),str(binary),'+vectors='+str(out/(kind+'.hex')),
                            '+count='+str(len(rows[kind]))],env=env,capture_output=True,timeout=600)
        log=run.stdout+run.stderr
        (folder/'run.log').write_bytes(log)
        match=re.search(rb'PASS [a-z ]+: (\d+) checks',log)
        if prior:
            expected = {'unit':b'vector 0', 'register':b'vector 0', 'atan':b'case 0'}[kind]
            assert run.returncode and b'FATAL' in log and expected in log and b'timeout' not in log,(name,log)
        else:
            assert run.returncode==0 and match,(name,log)
        step=dict(name=name,cases=len(rows[kind]),passed=not prior,expected_negative=prior,
                  checks=int(match[1]) if match else 0,log_sha256=digest(folder/'run.log'),
                  first_failure=next((l for l in log.decode(errors='replace').splitlines() if 'FATAL' in l),None))
        print(json.dumps(step),flush=True)
        binary.unlink()
        steps.append(step)
    profiles=[]
    if not args.no_pins:
        from check_f2xm1_pins import SIGNALS,simulate_profiles
        prefix,marker,_=(out/'source/sim/pin_nan_c2_tb.sv').read_text().partition('    reg [868:0] empty_vectors')
        assert marker and prefix.count('#(.CPU_8088(MODE_8088))')==1
        prefix=prefix.replace('#(.CPU_8088(MODE_8088))',
                              "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_FPATAN_TINY(1'b1))")
        body=(out/'source/sim/pin_transcendental_cases.svh').read_text()
        body=body.replace('initial begin','initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+
                          ', '.join(SIGNALS.split())+');')
        driver=out/'driver.sv'
        driver.write_text(prefix+body,encoding='ascii',newline='\n')
        # 8086/8088, 48/50 service and 8/10 external, READY stress and T4 checks.
        profiles,_=simulate_profiles(args.iverilog_bin,out,rtl,driver,out/'pins.hex',
                                     len(rows['pins']),'transcendentals')
    result=dict(schema='palim8087-p87next-regression-v1',passed=True,base=BASE,
                cases={n:len(r) for n,r in rows.items()},steps=steps,pin_profiles=profiles,
                sources_sha256={name:digest(out/'source'/name) for name in rtl+benches+refs},
                fixtures_sha256={name:digest(out/(name+'.hex')) for name in rows},
                tools_sha256={x.name:digest(x) for x in (iv,vvp)},
                original_chip_tested=False,updated_mister_rbf_tested=False,native_timing=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main()
