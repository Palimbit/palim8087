# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the C1 retirement profile against frozen software/rational witnesses.

The old core's raw value remains the expected result with the option off or
outside the qualified profile. No original-chip C1 guarantee is invented.
"""
import argparse
from itertools import product
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from build_storage import is_build_output
from check_mister_p87next import ROOT, pack, J
from arithmetic_reference import evaluate,number
from load_reference import encode_normal
from context_reference import pack_environment

BASE='b9795234700df48ea29ec92328945e9d4e694277'
MASK=(1<<64)-1


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tag(raw):
    magnitude=raw&((1<<79)-1)
    if not magnitude:return 1
    return 2 if (raw>>64&32767) in (0,32767) else 0


def normal(raw):
    return bool(raw&J and 0<(raw>>64&32767)<32767)


def make_record(index,r,dest_indexed=False,pop=None):
    a,b=r['a'],r['b']
    result,flags=r['expected'],r['flags']
    op=r['opcode'];width=r['memory_width']
    cw=r.get('cw',0xff|r['pc']<<8|r['rc']<<10)
    top=index%8
    tags=0xffff
    for slot,val in ((top,a),((top+1)%8,b)):
        tags=(tags&~(3<<(2*slot)))|tag(val)<<(2*slot)
    seed=r['prior_c1']
    sw=top<<11|seed<<9|0x4500
    image=pack_environment(cw,sw,tags,0x63456,0x7c0,0x23456)
    image+=a.to_bytes(10,'little')+b.to_bytes(10,'little')+bytes(60)
    code=2 if flags&~cw&63 else 0
    if pop is None:pop=op==0xdf3e
    dest=(top+1)%8 if dest_indexed else top
    return dict(image=int.from_bytes(image,'little'),a=a,b=b,opcode=op,result=result,
                result_tag=0 if width else tag(result),flags=flags,code=code,dest=dest,
                pop=bool(pop),store_size=width,qualified=bool(r.get('qualified',True)),
                c1=int(r['expected_c1']),group=r.get('group',r['kind']),seed=seed,cw=cw,top=top)


def fixtures(prior,bound,log):
    rows=[]
    def add(r,dest=False,pop=None):rows.append(make_record(len(rows),r,dest,pop))
    a,b=number(0,0,J),number(0,-64,J)
    data,t,flags,u,increased=evaluate(0,a,b,3,2)
    assert increased and not u
    add(dict(kind='arithmetic',group='physical-increment-witness',opcode=0xd8c1,a=a,b=b,pc=3,rc=2,
             prior_c1=0,expected=data,flags=flags,expected_c1=increased,memory_width=0))
    for r in prior['rows']:
        assert r['fields_match'] and r['c1_match']
        add(r)
    for r in bound['rows']:
        if r['qualified']:
            assert r['fields_match'] and r['c1_match']
        add(r)
    # All arithmetic register encodings, indexed destination, circular TOP
    # and pop, both signs/RC/PC, unmasked P and a held result.
    ops=json.loads((ROOT/'verification/arithmetic-encodings.json').read_bytes())['rows']
    for row,pc,rc,seed,mask in product(ops,(0,2,3),range(4),range(2),(63,31)):
        a=encode_normal(Fraction(-7 if seed else 7))
        b=encode_normal(Fraction(3 if rc&1 else -3))
        aa,bb=(b,a) if row['reverse'] else (a,b)
        data,t,flags,u,inc=evaluate(row['operation'],aa,bb,pc,rc,mask)
        assert not u
        op=int(row['opcode'],16)<<8|0xc1|row['reg']<<3
        add(dict(kind='arithmetic',group='all-register-forms',opcode=op,a=a,b=b,pc=pc,rc=rc,
                 cw=0xc0|mask|pc<<8|rc<<10,prior_c1=seed,expected=data,flags=flags,
                 expected_c1=inc,memory_width=0),row['destination_indexed'],row['pop'])
    for r in log['rows']:
        assert r['match']
        add(r,True,True)
    # True canonical denormal + normal from R2 must retain its raw C1
    # seed until the original D-related rounding direction is qualified.
    for seed,rc in product(range(2),range(4)):
        a=number(0,0,J);b=1
        data,t,flags,u,inc=evaluate(0,a,b,3,rc,63)
        assert not u
        add(dict(kind='arithmetic',group='raw-denormal-control',opcode=0xd8c1,a=a,b=b,pc=3,rc=rc,
                 prior_c1=seed,expected=data,flags=flags,expected_c1=inc,memory_width=0,qualified=False))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for item in ('prior','boundary','log','iverilog-bin','output'):
        p.add_argument('--'+item,required=True,type=Path)
    args=p.parse_args()
    out=args.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():
        p.error('new build output required')
    old_receipt=json.loads((ROOT/'evidence/p87next-c1-software-20261203.json').read_bytes())
    assert sha(args.prior)==old_receipt['evidence_sha256']
    prior=json.loads(args.prior.read_bytes());bound=json.loads(args.boundary.read_bytes())
    log=json.loads(args.log.read_bytes())
    assert prior['passed'] and bound['passed'] and log['passed']
    rows=fixtures(prior,bound,log)
    out.mkdir(parents=True)
    (out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8',newline='\n')
    fixture=out/'vectors.hex'
    widths=(752,16,80,2,6,2,3,1,4,1,1)
    def encode(r):
        keys=('image','opcode','result','result_tag','flags','code','dest','pop','store_size','qualified','c1')
        return pack(tuple(r[k] for k in keys),widths)
    fixture.write_text(''.join(f'{encode(r):0217x}\n' for r in rows),encoding='ascii',newline='\n')
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',
                                       ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']
    bench=ROOT/'sim/round_c1_tb.sv'
    tools=[Path(__file__).resolve(),ROOT/'tools/check_mister_p87next.py']
    sources=rtl+[bench,*tools,ROOT/'verification/arithmetic_reference.py',ROOT/'verification/context_reference.py']
    hashes={f.relative_to(ROOT).as_posix():sha(f) for f in sources}
    iv=args.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=os.environ.copy();env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    steps=[]
    for name,enable,mutation in (('enabled',1,None),('disabled',0,None),
             ('mutant-early',1,('rounding_c1_valid &&\n        final_metadata && commit_payload','rounding_c1_valid &&\n        state==METADATA && commit_payload')),
             ('mutant-no-c1',1,('rounding_c1<=arithmetic_increased','rounding_c1<=0'))):
        folder=out/name;folder.mkdir()
        files=list(rtl)
        if mutation:
            target=ROOT/'rtl/palim8087_numeric_slice.sv'
            old,new=mutation;s=target.read_text(encoding='utf-8');assert s.count(old)==1
            changed=folder/target.name;changed.write_text(s.replace(old,new),encoding='utf-8',newline='\n')
            files=[changed if f==target else f for f in files]
        binary=folder/'sim.vvp'
        cmd=[str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={enable}',
             '-o',str(binary),*map(str,files),str(bench)]
        run=subprocess.run(cmd,env=env,capture_output=True,timeout=120)
        (folder/'compile.log').write_bytes(run.stdout+run.stderr)
        assert not run.returncode,(name,(folder/'compile.log').read_text(errors='replace'))
        run=subprocess.run([str(vvp),str(binary),'+vectors='+str(fixture),'+count='+str(len(rows))],
                           env=env,capture_output=True,timeout=1200)
        raw=run.stdout+run.stderr
        log=folder/'run.log';log.write_bytes(raw)
        found=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors, (\d+) final commits',raw)
        if mutation:
            assert run.returncode and b'FATAL' in raw and b'C1 changes only on final metadata' in raw,(name,raw)
        else:
            assert not run.returncode and found and int(found[2])==len(rows), (name,raw)
        steps.append(dict(name=name,expected_negative=bool(mutation),checks=int(found[1]) if found else 0,
                          commits=int(found[3]) if found else 0,exit=run.returncode,sha256=sha(log)))
        print(steps[-1],flush=True)
        binary.unlink()
    assert hashes=={f.relative_to(ROOT).as_posix():sha(f) for f in sources}
    result=dict(schema='palim8087-round-c1-retirement-v1',passed=True,base=BASE,cases=len(rows),
                qualified=sum(r['qualified'] for r in rows),steps=steps,source_sha256=hashes,
                rows_sha256=sha(out/'rows.json'),fixture_sha256=sha(fixture),
                prior_capture_sha256=sha(args.prior),boundary_capture_sha256=sha(args.boundary),log_capture_sha256=sha(args.log),
                original_chip_tested=False,native_timing=False,default_enabled=False)
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8',newline='\n')


if __name__=='__main__':
    main()
