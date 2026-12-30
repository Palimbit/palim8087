# SPDX-License-Identifier: GPL-3.0-or-later
"""Compare all RTL rounding predicates against exact binary grids."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess
import sys

from build_storage import is_build_output

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'verification'))
from f2xm1_reference import PRECISIONS
from f2xm1_nearest_underflow_reference import MATH_SPAN,nearest_units
from f2xm1_nearest_boundary_reference import nearest_choices


def fixtures():
    rng=Random(0x8087_F2D8)
    for pc in (0,2,3):
        precision=PRECISIONS[pc]
        scale=136-precision
        quantum=1<<scale
        half=quantum//2
        eighth=quantum//8
        critical={index*eighth for index in range(9)}
        critical.update(edge-MATH_SPAN for edge in (quantum//4,half,3*quantum//4,quantum))
        residues={r for edge in critical for r in (edge-1,edge,edge+1) if 0<=r<quantum}
        residues.update((left+right)//2 for left,right in zip(sorted(critical),sorted(critical)[1:]))
        largest_base=(1<<(precision-1))-1
        structured={(base << scale) | tail for base in (0,1,2,3,largest_base-1,largest_base)
                    for tail in residues}
        products=structured|{rng.randrange(1<<135) for _ in range(2048 if pc!=3 else 0)}
        for product in sorted(products):
            lower=min(nearest_choices(product,quantum))
            upper=max(nearest_choices(product,quantum))
            # Every intermediate binary width between selected PC and
            # PC64 gives a result within these endpoint bounds.
            for intermediate in (1<<bit for bit in range(71,scale)):
                rounded=nearest_units(product,intermediate)*intermediate
                assert lower<=nearest_units(rounded,quantum)<=upper
            assert lower<=nearest_units(product//eighth*eighth,quantum)<=upper
            limits = [(0, lower, upper)]
            if product in structured:
                floor = product // quantum
                ceiling = (product + quantum - 1) // quantum
                for intermediate in (1 << bit for bit in range(71, scale)):
                    assert (product // intermediate * intermediate) // quantum == floor
                    rounded_up = (product + intermediate - 1) // intermediate * intermediate
                    assert (rounded_up + quantum - 1) // quantum == ceiling
                limits += [(1, floor, floor), (2, ceiling, ceiling), (3, floor, floor)]
            for rc, first, last in limits:
                for upper_bound, expected in enumerate((first,last)):
                    assert expected <= 1 << (precision - 1)
                    control = (rc << 3) | (pc << 1) | upper_bound
                    yield ((control << 136 | product) << 64) | expected


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--iverilog-bin',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new build directory required')
    out.mkdir(parents=True)
    frames=list(fixtures())
    image=out/'vectors.hex'
    image.write_text(''.join(f'{value:052x}\n' for value in frames),encoding='ascii',newline='\n')
    files=('rtl/experimental/palim8087_f2xm1_tiny_precision_envelope.sv',
           'rtl/palim8087_round.sv','rtl/palim8087_round_port.sv','rtl/palim8087_transcendental_product.sv',
           'sim/f2xm1_nearest_fields_tb.sv','verification/f2xm1_nearest_underflow_reference.py',
           'verification/f2xm1_nearest_boundary_reference.py','tools/check_f2xm1_nearest_fields.py')
    copies=[]
    hashes={}
    for path in files:
        source=(ROOT/path).read_bytes().replace(b'\r\n',b'\n')
        hashes[path]=sha256(source).hexdigest()
        target=out/Path(path).name
        target.write_bytes(source)
        if target.suffix=='.sv':
            copies.append(target)
    suffix='.exe' if os.name=='nt' else ''
    compiler=args.iverilog_bin.resolve()/('iverilog'+suffix)
    runtime=compiler.with_name('vvp'+suffix)
    env=dict(os.environ,PATH=str(compiler.parent)+os.pathsep+os.environ.get('PATH',''))
    executable=out/'fields.vvp'
    compiled=subprocess.run([str(compiler),'-g2012','-s','f2xm1_nearest_fields_tb','-o',str(executable),
                             *(str(p) for p in copies)],env=env,capture_output=True,timeout=60)
    (out/'compile.log').write_bytes(compiled.stdout+compiled.stderr)
    assert compiled.returncode==0, compiled.stderr.decode(errors='replace')
    run=subprocess.run([str(runtime),str(executable),'+file='+str(image),'+count='+str(len(frames))],
                       env=env,capture_output=True,timeout=60)
    log=run.stdout+run.stderr
    (out/'simulate.log').write_bytes(log)
    match=re.search(rb'PASS nearest fields: (\d+) vectors',run.stdout)
    assert run.returncode==0 and match and int(match[1])==len(frames),log.decode(errors='replace')
    data=dict(schema='palim8087-f2xm1-nearest-fields-v1',passed=True,vectors=len(frames),sources_sha256=hashes,
              fixture_sha256=sha256(image.read_bytes()).hexdigest(),log_sha256=sha256(log).hexdigest(),
              scope='Synthetic exact residues, three widths, all rounding controls and intermediate binary grids')
    (out/'result.json').write_text(json.dumps(data,indent=2)+'\n',encoding='ascii',newline='\n')
    print(json.dumps(data))


if __name__=='__main__':
    main()
