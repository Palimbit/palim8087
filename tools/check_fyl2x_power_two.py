# SPDX-License-Identifier: GPL-3.0-or-later
"""Check bounded FYL2X cases against E8087 and a separate exact oracle."""
import argparse
from hashlib import sha256
from itertools import product
import json
import os
from pathlib import Path
from random import Random
import re
import subprocess

from build_storage import is_build_output
from probe_binary_transcendentals import normal, observe
from probe_f2xm1_neighborhood import ROOT, canonical_json, load_reference, source_hashes

from fyl2x_general_overflow_reference import evaluate_with_general_overflow as evaluate

DUT='rtl/experimental/palim8087_fyl2x_power_two.sv'
PRODUCT='rtl/palim8087_transcendental_product.sv'
ROUND='rtl/palim8087_round.sv','rtl/palim8087_round_port.sv'
BENCH='sim/fyl2x_power_two_tb.sv'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pack(fields):
    word=0
    for value,width in fields:
        assert 0<=value<1<<width
        word=(word<<width)|value
    return word


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for item in ('iverilog-bin','verilator-bin','runtime-bin','output','prior'):
        parser.add_argument('--'+item,type=Path,required=True)
    args=parser.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        parser.error('new output below build required')
    prior=json.loads(args.prior.read_bytes())
    assert prior['passed'] and not prior['native_capture']
    assert source_hashes(prior['sources_sha256'])==prior['sources_sha256']
    previous=[r for r in prior['results'] if r['group']=='power-of-two']
    assert len(previous)==936
    paths=sorted({*prior['sources_sha256'], DUT, PRODUCT, ROUND, BENCH,
                  'tools/check_fyl2x_power_two.py','verification/fyl2x_power_two_reference.py',
                  'verification/fyl2x_general_overflow_reference.py'})
    hashes=source_hashes(paths)
    out.mkdir(parents=True)

    rng=Random(0x8087F1)
    controls=list(product((0,2,3),range(4)))
    samples=[]
    for i in range(96):
        x=normal(rng.randrange(-16382,16384),0)
        y=normal(rng.randrange(-2048,2049),rng.getrandbits(63),i%2)
        for pc,rc in sorted({controls[i%len(controls)], (3,0)}):
            value,tag,flags,error=evaluate(x,y,pc,rc)
            assert error==0
            samples.append(dict(operation='fyl2x',x=f'{x:020X}',y=f'{y:020X}',control=f'{0xff|(pc<<8)|(rc<<10):04X}',
                                prediction=f'{value:020X}',tag_prediction=tag,flags_prediction=flags))
    plan=canonical_json(samples)
    (out/'plan.json').write_bytes(plan)
    alternate=load_reference(start=0x60010,segment_gap=64)
    fresh=[dict(row,**observe(alternate,row)) for row in samples]
    assert (out/'plan.json').read_bytes()==plan
    vectors={}
    for row in previous+fresh:
        x,y,cw=int(row['x'],16),int(row['y'],16),int(row['control'],16)
        pc,rc=(cw>>8)&3,(cw>>10)&3
        value,tag,flags,error=evaluate(x,y,pc,rc)
        assert not error and f'{value:020X}'==row['result'],row
        assert int(row['sw'],16)&0x383f==0x3800|flags and int(row['tag'],16)==0x3fff|(tag<<14)
        vectors[x,y,pc,rc]=(value,tag,flags,error)
    software_vectors=len(vectors)

    for x,y,pc,rc in product(
            (0,normal(-15,0),normal(0,0),normal(4,1),normal(16383,0),normal(16383,0,1)),
            (0,normal(-16382,0),normal(16381,(1<<63)-1),normal(16383,0)),
            range(4),range(4)):
        vectors[x,y,pc,rc]=evaluate(x,y,pc,rc)
    first=(normal(-2,0),normal(0,0),3,0)
    vectors[first]=evaluate(*first)
    assert vectors[first][3]==0
    order=[first,*sorted(vectors.keys()-{first})]
    fixture=out/'vectors.hex'
    fixture.write_text(''.join(f'{pack(zip(key+vectors[key],(80,80,2,2,80,2,6,1))):064x}\n'
                               for key in order),encoding='ascii',newline='\n')

    source=out/'source'
    for name in (DUT,PRODUCT,ROUND,BENCH):
        dest=source/name
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        assert digest(dest)==hashes[name]
    ext='.exe' if os.name=='nt' else ''
    iv=args.iverilog_bin.resolve()/('iverilog'+ext)
    runtime=iv.with_name('vvp'+ext)
    lint=args.verilator_bin.resolve()/('verilator_bin'+ext)
    env=dict(os.environ)
    env['PATH']=os.pathsep.join([str(args.runtime_bin.resolve()),str(iv.parent),env.get('PATH','')])
    env['VERILATOR_ROOT']=str(lint.parent.parent/'share/verilator')
    steps={}
    def run(label, command):
        proc=subprocess.run(command,capture_output=True,env=env,timeout=180)
        log=out/(label+'.log')
        log.write_bytes(proc.stdout+proc.stderr)
        steps[label]=dict(exit_code=proc.returncode,log_sha256=digest(log),command=list(map(str,command)))
        assert proc.returncode==0,log
        return proc.stdout

    rtl=[source/file for file in (DUT,PRODUCT,ROUND)]
    run('lint',[lint,'--lint-only','-Wall','--top-module','palim8087_fyl2x_power_two',*rtl])
    image=out/'sim.vvp'
    run('compile',[iv,'-g2012','-s','fyl2x_power_two_tb','-o',image,*rtl,source/BENCH])
    output=run('sim',[runtime,image,'+vectors='+str(fixture),'+count='+str(len(order))])
    match=re.search(rb'PASS FYL2X powers of two: (\d+) checks, (\d+) vectors',output)
    assert match and int(match[2])==len(order)
    assert source_hashes(hashes)==hashes
    (out/'fresh.json').write_bytes(canonical_json(fresh)+b'\n')
    receipt=dict(schema='palim8087-fyl2x-power-two-v1',passed=True,source_git_lf_sha256=hashes,
                 prior_sha256=digest(args.prior),new_software_observations=len(fresh),
                 prior_software_observations=len(previous),software_vectors=software_vectors,
                 RTL_vectors=len(order),RTL_checks=int(match[1]),steps=steps,
                 plan_sha256=digest(out/'plan.json'),fresh_sha256=digest(out/'fresh.json'),
                 fixture_sha256=digest(fixture),linked_image_sha256=alternate[1]['derived_image_sha256'],
                 native_capture=False,native_timing=False,default_enabled=False)
    (out/'result.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='ascii',newline='\n')
    print(output.decode(errors='replace'),end='')


if __name__=='__main__':
    main()
