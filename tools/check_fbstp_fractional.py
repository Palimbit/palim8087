# SPDX-License-Identifier: GPL-3.0-or-later
"""Reproduce FBSTP software observations and verify ten-byte atomic retirement."""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_fyl2x_power_two import pack
from check_lint import write_optional_parameter_config
from probe_f2xm1_neighborhood import ROOT,source_hashes
from fbstp_fractional_reference import BINARY_MODULUS, DECIMAL_MODULUS, packed_bcd
from load_reference import decode_extended

FRACTION_RTL='rtl/experimental/palim8087_fbstp_fractional.sv'
CONVERT='rtl/palim8087_store_convert.sv'
ROUND='rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'
SEQUENCER='rtl/palim8087_numeric_slice.sv'
UNIT_BENCH='sim/store_convert_tb.sv'
SLICE_BENCH='sim/store_slice_tb.sv'
INDEFINITE=0xffff<<64


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def midpoint_cell(raw):
    exponent=((raw>>64)&0x7fff)-16383
    if not 52<=exponent<=59:
        return None
    value=abs(decode_extended(raw))
    biased=value+Fraction(1,2)
    if biased>=DECIMAL_MODULUS or value%1!=Fraction(1,2):
        return None
    quotient,remainder=divmod(int(biased)*BINARY_MODULUS,DECIMAL_MODULUS)
    return (quotient>>(exponent-51))&31, remainder


def excluded(raw):
    cell=midpoint_cell(raw)
    return cell is not None and cell[0]==0 and cell[1]!=0


def expected(raw, observed, invalid_mask):
    model=packed_bcd(raw)
    if excluded(raw):
        # E8087 decides these cells by phase; the PCS 86 chip keeps the
        # truncated quotient (docs/fbstp-serial-20261217.md).
        return model,0,False
    assert (observed is None)==(model is None), f'{raw:020X}'
    if model is None:
        return INDEFINITE if invalid_mask else 0,1,False
    assert model==observed, (f'{raw:020X}',f'{model:020X}',f'{observed:020X}')
    return model,0,False


def software_rows(args):
    capture=json.loads(args.capture.read_bytes())
    assert not capture['native_capture'] and source_hashes(capture['sources_sha256'])==capture['sources_sha256']
    confirm=json.loads(args.midpoints.read_bytes())
    lattice=json.loads(args.lattice.read_bytes())
    targeted=json.loads(args.modular_midpoints.read_bytes())
    assert not targeted['native_capture'] and source_hashes(targeted['sources_sha256'])==targeted['sources_sha256']
    periodic=json.loads(args.periodic_midpoints.read_bytes())
    assert not periodic['native_capture'] and source_hashes(periodic['sources_sha256'])==periodic['sources_sha256']
    rows=[]
    for item in capture['results']+confirm['results']:
        flags=int(item['sw'],16)&63
        assert flags in (0,1)
        word=int(item['angle'],16)
        out=int(item['bcd'],16) if not flags else None
        if not flags:
            assert out>>79 == word>>79
        else:
            assert out is None and int(item['bcd'],16)>>64==0xffff
        rows.append((word,int(item['control'],16),out))
    for point in lattice['groups']:
        for item in point['measurements']:
            raw=int(item['angle'],16)
            rows.append((raw,int(item['control'],16),int(f"{item['magnitude']:018d}",16)))
    for item in targeted['results']+periodic['results']:
        raw=int(item['angle'],16)
        packed=int(item['bcd'],16)
        assert int(item['sw'],16)&63==0
        rows.append((raw,int(item['control'],16),packed))
    assert len(rows)==13997
    return rows


def read_exact_midpoints(path):
    if path is None:
        return []
    report=json.loads(path.read_bytes())
    assert report['schema']=='palim8087-fbstp-exact-midpoints-v1' and report['passed'] and not report['native_capture']
    assert source_hashes(report['sources_sha256'])==report['sources_sha256']
    return report['results']


def make_vectors(args,out):
    rows=software_rows(args)
    exact=read_exact_midpoints(args.exact_midpoints)
    exact_table={}
    for row in exact:
        raw,cw=int(row['angle'],16),int(row['control'],16)
        flags=int(row['sw'],16)&63
        assert flags in (0,1)
        if row['family']=='exact':
            assert not flags and midpoint_cell(raw)==(0,0)
        elif row['family']=='retained':
            assert not flags and excluded(raw)
        out_word=None if flags else int(row['bcd'],16)
        exact_table[raw,cw]=row['family']
        rows.append((raw,cw,out_word))
    by_input={}
    for raw,cw,observed in rows:
        assert by_input.setdefault((raw,cw),observed)==observed
    supplied=0
    guarded=0
    known_mismatch=0
    unit=[]
    slice_frames=[]
    smoke={}
    for (raw,cw),observed in sorted(by_input.items()):
        # Both IM states are required at the true invalid boundary.
        masks=(1,0) if observed is None else (1,)
        for im in masks:
            data,flags,unsupported=expected(raw,observed,im)
            cw=(cw&~1)|im
            rc=(cw>>10)&3
            unit.append(pack(((6,3),(raw,80),(0,2),(rc,2),(1,1),(1,1),(im,1),(data,80),
                              (flags,6),(int(unsupported),1),(0,1))))
            code=1 if unsupported else 2 if flags and not im else 0
            write=int(code==0)
            fields=(raw,0xdb28,cw,0xdf30,data,flags,code,write,write,10)
            slice_frames.append(pack(zip(fields,(80,16,16,16,80,6,2,1,1,4))))
            if exact_table.get((raw,cw))=='exact':
                smoke.setdefault('unit',unit[-1])
                smoke.setdefault('slice',slice_frames[-1])
        if excluded(raw):
            guarded+=1
            known_mismatch+=packed_bcd(raw)!=observed
        else:
            supplied+=1
    assert guarded>0 and known_mismatch>=797
    for file,frames,width in ((out/'unit.hex',unit,48),(out/'slice.hex',slice_frames,64)):
        file.write_text(''.join(f'{word:0{width}x}\n' for word in frames),encoding='ascii',newline='\n')
    for name,value in smoke.items():
        width=48 if name=='unit' else 64
        (out/(name+'-exact.hex')).write_text(f'{value:0{width}x}\n',encoding='ascii',newline='\n')
    return dict(software_rows=len(rows),exact_midpoint_controls=len(exact),
                accepted_distinct_vectors=supplied,diagnostic_distinct_vectors=guarded,
                retained_software_mismatches=known_mismatch,unit_vectors=len(unit),sequencer_vectors=len(slice_frames))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('capture','midpoints','lattice','modular-midpoints','periodic-midpoints','default-regression','iverilog-bin','verilator-bin','runtime-bin','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--exact-midpoints',type=Path)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    verified=json.loads((args.default_regression/'result.json').read_bytes())
    decode=args.default_regression/'store-decode.hex'
    assert verified['passed'] and verified['store_decode_sha256']==digest(decode)
    out.mkdir(parents=True)
    vectors=make_vectors(args,out)
    sources=[p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'rtl').glob('*.sv'))]
    files=[*sources,FRACTION_RTL,UNIT_BENCH,SLICE_BENCH,'tools/check_fbstp_fractional.py',
           'verification/fbstp_fractional_reference.py','verification/store-encodings.json','tools/check_lint.py']
    hashes=source_hashes(files)
    snapshot=out/'source'
    for rel in files:
        path=snapshot/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes((ROOT/rel).read_bytes().replace(b'\r\n',b'\n'))
    assert all(digest(snapshot/name)==sha for name,sha in hashes.items())
    ext='.exe' if os.name=='nt' else ''
    iv=args.iverilog_bin.resolve()/('iverilog'+ext)
    vvp=iv.with_name('vvp'+ext)
    vl=args.verilator_bin.resolve()/('verilator_bin'+ext)
    env=dict(os.environ)
    env['PATH']=os.pathsep.join((str(args.runtime_bin.resolve()),str(iv.parent),env.get('PATH','')))
    env['VERILATOR_ROOT']=str(vl.parent.parent/'share/verilator')
    steps={}

    def run(label,command,expect_failure=False):
        p=subprocess.run(command,env=env,cwd=out,capture_output=True,timeout=300)
        path=out/(label+'.log')
        path.write_bytes(p.stdout+p.stderr)
        steps[label]=dict(command=list(map(str,command)),exit_code=p.returncode,log_sha256=digest(path))
        if expect_failure:
            assert p.returncode!=0 and any(message in p.stdout for message in
                                          (b'exact destination payload',b'coverage boundary',
                                           b'store waits for memory sink',b'cannot retire an unaccepted memory offer')), path
        else:
            assert p.returncode==0,path
        return p.stdout

    unit=[snapshot/name for name in (CONVERT,ROUND,FRACTION_RTL)]
    integrated=[snapshot/name for name in (*sources,FRACTION_RTL)]
    lint_config=write_optional_parameter_config(out)
    run('lint-enabled',[vl,'--lint-only','-Wall','--top-module','palim8087_numeric_slice',
                       "-GEXPERIMENTAL_FBSTP_FRACTIONAL=1'b1",lint_config,*integrated])

    def simulate(kind,top,rtl,bench,mutated=False,focused=False):
        executable=out/(kind+'.vvp')
        run(kind+'-compile',[iv,'-g2012','-s',top,f'-P{top}.FBSTP_FRACTIONAL=1','-o',executable,*rtl,snapshot/bench])
        standalone=top=='store_convert_tb'
        fixture='unit' if standalone else 'slice'
        count=vectors['unit_vectors' if standalone else 'sequencer_vectors']
        if focused:
            count,fixture=1,fixture+'-exact'
        cmd=[vvp,executable,'+vectors='+str(out/(fixture+'.hex')),'+count='+str(count)]
        if not standalone:
            cmd.append('+decode='+str(decode.resolve()))
        log=run(kind+'-simulate',cmd,mutated)
        if not mutated:
            check=re.search(rb'PASS store (?:conversion|slice): (\d+) checks, (\d+) (?:vectors|sequences)',log)
            assert check and int(check[2])==count
            return int(check[1])
        return None

    checks=dict(unit=simulate('unit','store_convert_tb',unit,UNIT_BENCH),
                sequencer=simulate('sequencer','store_slice_tb',integrated,SLICE_BENCH))
    defects={
        'omit-half-bias': ('remainder<=biased_integer;\n                            fraction_bits<={~fraction_bits[63],fraction_bits[62:0]};',
                           'remainder<=remainder;\n                            fraction_bits<=fraction_bits;'),
        'use-exact-times-ten': ('decimal_sum[75:0],3\'b000','decimal_sum[75:0],quotient[1:0],1\'b0'),
        'lose-negative-sign': ("response_data<={sign,7'd0,next_digits};","response_data<={1'b0,7'd0,next_digits};"),
        'drop-integer-bits': ('remainder<={remainder[58:0],fraction_bits[63]};','remainder<=remainder;'),
        'one-integer-bit-short': ('ALIGN: if(integer_bits==0)','ALIGN: if(integer_bits<=6\'d1)'),
    }
    model=unit[-1].read_text(encoding='ascii')
    for defect,(find,repl) in defects.items():
        assert model.count(find)==1,defect
        path=out/(defect+'.sv')
        path.write_text(model.replace(find,repl),encoding='ascii',newline='\n')
        simulate(defect,'store_convert_tb',unit[:-1]+[path],UNIT_BENCH,True)
    if args.exact_midpoints:
        name='pop-before-destination'
        core=snapshot/SEQUENCER
        text=core.read_text(encoding='utf-8')
        old='STORE_DRAIN: if(store_acknowledged)state<=METADATA;'
        assert text.count(old)==1
        path=out/(name+'.sv')
        path.write_text(text.replace(old,'STORE_DRAIN: state<=METADATA;'),encoding='utf-8',newline='\n')
        simulate(name,'store_slice_tb',[path if item==core else item for item in integrated],SLICE_BENCH,True,True)
        defects[name]=None
    assert source_hashes(files)==hashes
    receipt=dict(schema='palim8087-fbstp-fractional-rtl-v1',passed=True,sources_sha256=hashes,
                 tools_sha256={p.name:digest(p) for p in (iv,vvp,vl)},
                 input_sha256={label:digest(path) for label,path in
                               (('capture',args.capture),('midpoints',args.midpoints),('lattice',args.lattice),
                                ('modular-midpoints',args.modular_midpoints),('periodic-midpoints',args.periodic_midpoints),
                                ('decode',decode))},
                 exact_midpoint_capture_sha256=digest(args.exact_midpoints) if args.exact_midpoints else None,
                 fixture_sha256={'unit':digest(out/'unit.hex'),'sequencer':digest(out/'slice.hex')},
                 vectors=vectors,checks=checks,detected_faults=list(defects),steps=steps,
                 native_capture=False,default_enabled=False,original_timing=False)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(vectors,checks,flush=True)


if __name__=='__main__':
    main()
