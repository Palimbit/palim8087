# SPDX-License-Identifier: GPL-3.0-or-later
"""Replay the 139 P87NEXT R2 recipes admitted by C1 in the RTL sequencer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
from build_storage import is_build_output
from check_round_c1 import ROOT,make_record,pack,sha
from arithmetic_reference import evaluate as arithmetic
from round_integer_reference import evaluate as frndint
from store_reference import convert_store
from probe_log_round_c1 import predict as log_predict

KEYS=('image','opcode','result','result_tag','flags','code','dest','pop','store_size','qualified','c1')
WIDTHS=(752,16,80,2,6,2,3,1,4,1,1)


def fixture(case,row,projected):
    op,modrm=bytes.fromhex(case['compiled_code_le'])[:2]
    opcode=op<<8|modrm;g=modrm>>3&7
    cw=int(case['cw'],16);pc=cw>>8&3;rc=cw>>10&3;masks=cw&63
    stack=[int(v,16) for v in case['stack80']]
    a=stack[0];b=stack[1] if len(stack)>1 else 0
    width=0;dest=False;pop=False
    if op in (0xd8,0xdc,0xde) and modrm>=0xc0:
        aa,bb=a,stack[modrm%8]
        assert modrm%8==1
        if g in (5,7):aa,bb=bb,aa
        data,tag,flags,u,inc=arithmetic({0:0,1:2,4:1,5:1,6:3,7:3}[g],aa,bb,pc,rc,masks)
        assert not u
        dest=op!=0xd8;pop=op==0xde
    elif opcode==0xd9fc:
        data,tag,flags,u,inc,_=frndint(a,rc,bool(masks&2))
        assert not u
    elif opcode in (0xd9f1,0xd9f9):
        data,inc=log_predict(a,b,opcode==0xd9f9,cw)
        flags=32;dest=True;pop=True
    else:
        fmt={(0xdf,2):0,(0xdf,3):0,(0xdb,2):1,(0xdb,3):1,(0xdf,7):2}[op,g]
        width=(2,4,8)[fmt]
        data,flags,u,inc=convert_store(fmt,a,0,rc)
        assert not u
        pop=g in (3,7)
    assert inc==projected['projected']==projected['reference']
    assert flags==row['actual']['flags']
    # R2 has no C1 publication in these selected cases, so raw C1 after
    # the single operation is the observation of its unchanged seed.
    seed=projected['r2']
    top=(row['actual']['top']-int(pop))%8
    src=dict(kind='physical-recipe',opcode=opcode,a=a,b=b,pc=pc,rc=rc,cw=cw,
             prior_c1=seed,expected=data,flags=flags,expected_c1=inc,memory_width=width)
    record=make_record(top,src,dest,pop)
    image=record['image']
    if len(stack)==1:
        # The original single-input recipe has ST1 empty, not zero.
        image |= 3<<(32+2*((top+1)%8))
    else:
        assert len(stack)==2
    image=(image&~(0x4500<<16))|((int(row['actual']['sw'],16)&0x4500)<<16)
    record['image']=image
    return record


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('manifest','physical-comparison','projection','output','iverilog-bin'):
        p.add_argument('--'+n,required=True,type=Path)
    a=p.parse_args();out=a.output.resolve()
    if not is_build_output(out,ROOT) or out.exists():p.error('new build output required')
    project=json.loads(a.projection.read_bytes())
    assert sha(a.manifest)==project['manifest_sha256'] and sha(a.physical_comparison)==project['physical_comparison_sha256']
    physical=json.loads(a.physical_comparison.read_bytes());assert physical['summary']=={'match':304,'documented-constant-profile':4}
    cases={c['id']:c for c in json.loads(a.manifest.read_bytes())['modules'][0]['cases']}
    rows={r['id']:r for r in physical['results']}
    selected=[r for r in project['rows'] if r['qualified']]
    # The directed increment witness is first because round_c1_tb also
    # uses its first row for cancellation before retirement.
    selected.sort(key=lambda r:r['id']!='0A10')
    assert len(selected)==139 and selected[0]['id']=='0A10'
    vectors=[fixture(cases[r['id']],rows[r['id']],r) for r in selected]
    out.mkdir(parents=True)
    vec=out/'vectors.hex'
    vec.write_text(''.join(f'{pack(tuple(r[k] for k in KEYS),WIDTHS):0217x}\n' for r in vectors),encoding='ascii',newline='\n')
    (out/'ids.json').write_text(json.dumps([r['id'] for r in selected],indent=2)+'\n')
    rtl=sorted((ROOT/'rtl').glob('*.sv'))+[ROOT/'rtl/experimental/palim8087_log_pc53.sv',
                                        ROOT/'rtl/experimental/palim8087_fyl2x_power_two.sv']
    bench=ROOT/'sim/round_c1_tb.sv'
    sources=rtl+[bench,Path(__file__).resolve(),ROOT/'tools/check_round_c1.py',ROOT/'tools/probe_log_round_c1.py']
    hashes={f.relative_to(ROOT).as_posix():sha(f) for f in sources}
    iv=a.iverilog_bin.resolve()/('iverilog.exe' if os.name=='nt' else 'iverilog')
    vvp=iv.with_name('vvp.exe' if os.name=='nt' else 'vvp')
    env=dict(os.environ);env['PATH']=str(iv.parent)+os.pathsep+env.get('PATH','')
    checks={}
    for enabled in (0,1):
        exe=out/f'c1-{enabled}.vvp'
        run=subprocess.run([str(iv),'-g2012','-s','round_c1_tb',f'-Pround_c1_tb.ENABLED={enabled}',
                            '-o',str(exe),*map(str,rtl),str(bench)],env=env,capture_output=True,timeout=120)
        (out/f'compile-{enabled}.log').write_bytes(run.stdout+run.stderr)
        assert not run.returncode
        run=subprocess.run([str(vvp),str(exe),'+vectors='+str(vec),'+count='+str(len(vectors))],
                           env=env,capture_output=True,timeout=180)
        raw=run.stdout+run.stderr;(out/f'run-{enabled}.log').write_bytes(raw)
        m=re.search(rb'PASS rounding C1: (\d+) checks, (\d+) vectors',raw)
        assert not run.returncode and m and int(m[2])==len(vectors),raw.decode(errors='replace')
        checks[str(enabled)]=int(m[1])
        exe.unlink()
    result=dict(schema='palim8087-p87next-c1-rtl-replay-v1',passed=True,physical_r3_tested=False,
                cases=len(vectors),projected_prior_differences=sum(r['r2']!=r['reference'] for r in selected),
                profile_checks=checks,manifest_sha256=sha(a.manifest),comparison_sha256=sha(a.physical_comparison),
                projection_sha256=sha(a.projection),fixture_sha256=sha(vec),source_sha256=hashes)
    assert result['projected_prior_differences']==30
    (out/'result.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result|{'source_sha256':'recorded'}),flush=True)


if __name__=='__main__':
    main()
