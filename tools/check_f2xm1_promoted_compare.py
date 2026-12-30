# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify masked comparison of the F2XM1 carry encoding with both profiles."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_f2xm1_pins import BENCH, EXPERIMENTAL, RTL_DIR, SIGNALS, simulate_profiles
from probe_f2xm1_neighborhood import ROOT, source_hashes
from scale_nan_remainder_c2_reference import image, pack


def options(rows):
    return sorted({
        (row['kind'], int(row['word_a'], 16), int(row['word_b'], 16), *row['tags'], row['c0c3'])
        for row in rows if row['masked']
    })


def fixture(values, active):
    cases = [(a,b,ta,tb,True,cc,active) for _,a,b,ta,tb,cc in values]
    for pseudo, tag, dm in ((1 << 63,0,True), ((1 << 63) | 1,2,True), (1 << 63,2,False)):
        canonical = (1 << 64) | (1 << 63)
        cases += [(pseudo,canonical,tag,0,dm,0,False),
                  (canonical,pseudo,0,tag,dm,0,False)]
    for a,b,ta,tb,dm,cc,accept in cases:
        value = 0
        bits = (8 if cc == 0x4000 else 1 if cc == 0x0100 else 0) if accept else 0
        for part,width in ((a,80),(b,80),(ta,2),(tb,2),(0,1),(0,1),(1,1),(dm,1),
                           (bits,4),(9 if accept else 0,4),(2 if accept else 0,6),(not accept,1),(accept,7)):
            value=(value<<width)|part
        yield value


def write_frames(path, frames, width):
    path.write_text(''.join(f'{value:0{width}x}\n' for value in frames), encoding='ascii', newline='\n')


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    for option in ('capture','output','iverilog-bin'):
        cli.add_argument('--'+option, required=True, type=Path)
    args=cli.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        cli.error('new build directory required')
    observed=json.loads(args.capture.read_bytes())
    assert observed['passed'] and not observed['native_capture']
    assert source_hashes(observed['sources_sha256'])==observed['sources_sha256']
    rtl=[p.relative_to(ROOT).as_posix() for p in sorted(RTL_DIR.glob('*.sv'))]+EXPERIMENTAL
    unit_bench='sim/compare_tb.sv'
    sources=[*rtl, BENCH, unit_bench,'tools/check_f2xm1_promoted_compare.py',
             'tools/check_f2xm1_pins.py','verification/scale_nan_remainder_c2_reference.py']
    hashes=source_hashes(sources)
    for name in sources:
        dest=out/'source'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n', b'\n'))
    comp=args.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    runtime=comp.with_name('vvp'+comp.suffix)
    env=dict(os.environ, PATH=str(comp.parent)+os.pathsep+os.environ.get('PATH',''))
    values=options(observed['results'])
    unit={}
    for mode in (0,1):
        frames=list(fixture(values,mode))
        fixture_path=out/f'unit-{mode}.hex'
        write_frames(fixture_path,frames,48)
        executable=out/f'unit-{mode}.vvp'
        run=subprocess.run([str(comp),'-g2012','-s','compare_tb',f'-Pcompare_tb.ENABLE_F2XM1_PROMOTION={mode}',
                            '-o',str(executable),str(out/'source/rtl/palim8087_compare.sv'),
                            str(out/'source'/unit_bench)],env=env,capture_output=True,timeout=60)
        assert run.returncode==0, run.stderr.decode(errors='replace')
        run=subprocess.run([str(runtime),str(executable),f'+vectors={fixture_path}',f'+count={len(frames)}'],
                           env=env,capture_output=True,timeout=60)
        log=out/f'unit-{mode}.log'
        log.write_bytes(run.stdout+run.stderr)
        match=re.search(rb'PASS compare: (\d+) checks',run.stdout)
        assert run.returncode==0 and match, log.read_text(errors='replace')
        unit[str(mode)]=dict(vectors=len(frames),checks=int(match[1]),fixture_sha256=digest(fixture_path),
                             log_sha256=digest(log))
    pin_frames=[]
    for kind,a,b,ta,tb,cc in values:
        if kind not in ('fcom','ftst'):
            continue
        bits=8 if cc==0x4000 else 1 if cc==0x0100 else 0
        stored=image(a,b,ta,tb,len(pin_frames)%8,0x3ff,15 if len(pin_frames)%2 else 0,48)
        pin_frames.append(pack(stored,0xd8d1 if kind=='fcom' else 0xd9e4,a,0,2,0,
                               10 if kind=='fcom' else 5,bits,9))
    pin_fixture=out/'pins.hex'
    write_frames(pin_fixture,pin_frames,218)
    driver=(out/'source'/BENCH).read_text(encoding='ascii')
    for old,new in (
        ('#(.CPU_8088(MODE_8088))', "#(.CPU_8088(MODE_8088),.EXPERIMENTAL_F2XM1(1'b1))"),
        ('initial begin', 'initial begin\n$dumpfile("waves.vcd");$dumpvars(0,'+', '.join(SIGNALS.split())+');'),
        ("(status_defined_mask&16'h4700)===pair_mask",
         "(status_defined_mask&16'h4700)===16'h4700"),
        ('PASS pin NaN C2:', 'PASS pin promoted comparison:'),
    ):
        assert driver.count(old)==1
        driver=driver.replace(old,new)
    bench=out/'driver.sv'
    bench.write_text(driver,encoding='ascii',newline='\n')
    pins,tools=simulate_profiles(args.iverilog_bin,out,rtl,bench,pin_fixture,len(pin_frames),'promoted comparison')
    assert source_hashes(sources)==hashes
    result=dict(schema='palim8087-f2xm1-promoted-compare-verification-v1',passed=True,
                native_capture=False,source_git_lf_sha256=hashes,tools_sha256=tools,
                software_capture_sha256=digest(args.capture),unit=unit,pins=pins,
                fixture_pin_sha256=digest(pin_fixture),driver_sha256=digest(bench))
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(dict(unit=unit,pin_scenarios=sum(entry['scenarios'] for entry in pins))))


if __name__=='__main__':
    main()
